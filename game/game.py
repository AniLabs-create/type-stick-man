"""
game.py
The Game class owns the window, the state machine, and dispatches
update/draw calls to whichever screen is currently active. Each screen
is implemented as a method pair (handle_events / update / draw) rather
than one giant function, to keep things modular.
"""

import sys
import random
import pygame

from game.settings import (
    WIDTH, HEIGHT, FPS, TITLE, Settings,
    BLACK, NEAR_BLACK, PANEL, WHITE, GREY, DARK_GREY,
    CYAN, CYAN_DIM, ORANGE, RED, YELLOW, GREEN, PURPLE,
    PLAYER_COLOR, COMPUTER_COLOR,
    DEFAULT_HP, WPM_OPTIONS, WPM_DESCRIPTIONS, HEALTH_OPTIONS,
    MISS_LOCKOUT,
    FONT_HUGE, FONT_TITLE, FONT_LARGE, FONT_MED, FONT_SMALL, FONT_TINY,
)
from game.states import GameState
from game.background import build_mountain_background
from game.combat import Fighter, resolve_attack, combo_label
from game.ai import TypistAI
from game.particles import ParticleSystem
from entities.stickman import Stickman
from ui.text import FontCache, draw_text
from ui.buttons import Button
from ui.health_bar import HealthBar


class Game:
    def __init__(self):
        pygame.init()
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=256)

        self.settings = Settings()
        flags = pygame.RESIZABLE
        if self.settings["fullscreen"]:
            flags |= pygame.FULLSCREEN
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        self.font_cache = FontCache()
        self.canvas = pygame.Surface((WIDTH, HEIGHT))  # fixed-res render target
        self.background = build_mountain_background(WIDTH, HEIGHT)

        self.state = GameState.MAIN_MENU
        self.previous_state = None
        self.running = True

        # match configuration chosen in FIGHT_SETUP
        self.selected_wpm = 50
        self.selected_hp = DEFAULT_HP

        self.countdown_value = 3
        self.countdown_timer = 0.0

        self.result = None  # "VICTORY" / "DEFEAT"
        self.battle_time = 0.0

        self.particles = ParticleSystem()
        self.sounds = self._build_sounds()

        self.buttons = {}
        self._build_all_buttons()

        self.player = None
        self.computer = None

    # ------------------------------------------------------------------
    # Simple procedurally-generated sound effects (no external assets)
    # ------------------------------------------------------------------
    def _build_sounds(self):
        sounds = {}
        try:
            import numpy as np

            def tone(freq, duration, volume=0.4, decay=6.0):
                sr = 44100
                n = int(sr * duration)
                t = np.linspace(0, duration, n, False)
                wave = np.sin(freq * t * 2 * np.pi) * np.exp(-decay * t)
                wave = (wave * volume * 32767).astype(np.int16)
                stereo = np.repeat(wave.reshape(-1, 1), 2, axis=1)
                return pygame.sndarray.make_sound(np.ascontiguousarray(stereo))

            sounds["hit"] = tone(220, 0.12, 0.5, 18)
            sounds["crit"] = tone(140, 0.22, 0.6, 8)
            sounds["miss"] = tone(90, 0.08, 0.3, 20)
            sounds["click"] = tone(600, 0.06, 0.3, 25)
            sounds["countdown"] = tone(440, 0.15, 0.35, 10)
            sounds["fight"] = tone(660, 0.25, 0.5, 6)
        except Exception:
            sounds = {}
        return sounds

    def play_sound(self, name):
        if self.settings["sound_on"] and name in self.sounds:
            try:
                self.sounds[name].play()
            except Exception:
                pass

    # ------------------------------------------------------------------
    def _build_all_buttons(self):
        cx = WIDTH // 2
        w, h, gap = 320, 56, 16
        start_y = 320
        labels = ["QUICK FIGHT", "CAREER MODE", "HOW TO PLAY", "SETTINGS", "QUIT"]
        self.buttons["menu"] = []
        for i, label in enumerate(labels):
            rect = (cx - w // 2, start_y + i * (h + gap), w, h)
            self.buttons["menu"].append(Button(rect, label, size=24))

        self.buttons["back"] = Button((30, 30, 140, 44), "< BACK", size=18)
        self.buttons["pause_resume"] = Button((cx - 150, 300, 300, 56), "RESUME", size=24)
        self.buttons["pause_restart"] = Button((cx - 150, 370, 300, 56), "RESTART", size=24)
        self.buttons["pause_menu"] = Button((cx - 150, 440, 300, 56), "MAIN MENU", size=24)

        self.buttons["result_again"] = Button((cx - 220, 560, 200, 54), "PLAY AGAIN", size=22)
        self.buttons["result_menu"] = Button((cx + 20, 560, 200, 54), "MAIN MENU", size=22)

        self.buttons["setup_start"] = Button((cx - 130, 610, 260, 56), "START FIGHT", size=24)

        # settings toggles
        self.buttons["set_sound"] = Button((cx - 220, 260, 440, 50), "SOUND: ON", size=22)
        self.buttons["set_music"] = Button((cx - 220, 330, 440, 50), "MUSIC: ON", size=22)
        self.buttons["set_fullscreen"] = Button((cx - 220, 400, 440, 50), "FULLSCREEN: OFF", size=22)
        self.buttons["set_layout"] = Button((cx - 220, 470, 440, 50), "LAYOUT: QWERTY", size=22)

        # WPM selection grid (built once; positions computed at draw time)
        self.buttons["wpm"] = []
        cols = 4
        bw, bh = 220, 92
        gx, gy = 30, 24
        grid_w = cols * bw + (cols - 1) * gx
        start_x = cx - grid_w // 2
        start_y2 = 230
        for i, wpm in enumerate(WPM_OPTIONS):
            col = i % cols
            row = i // cols
            x = start_x + col * (bw + gx)
            y = start_y2 + row * (bh + gy)
            btn = Button((x, y, bw, bh), f"{wpm} WPM", size=24)
            btn.wpm_value = wpm
            self.buttons["wpm"].append(btn)

    # ------------------------------------------------------------------
    def run(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)  # clamp huge spikes (e.g. window drag)
            self._handle_events()
            self._update(dt)
            self._draw()
        pygame.quit()
        sys.exit(0)

    # ------------------------------------------------------------------
    def _to_canvas_coords(self, pos):
        """Translate real window mouse coords to our fixed-resolution canvas."""
        win_w, win_h = self.screen.get_size()
        sx = WIDTH / win_w
        sy = HEIGHT / win_h
        return pos[0] * sx, pos[1] * sy

    def _handle_events(self):
        mouse_down = False
        mouse_pos = self._to_canvas_coords(pygame.mouse.get_pos())
        events = pygame.event.get()

        for event in events:
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.VIDEORESIZE:
                if not self.settings["fullscreen"]:
                    self.screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_down = True
            if event.type == pygame.KEYDOWN:
                self._handle_keydown(event)

        for btn_list_name, btn_list in self.buttons.items():
            targets = btn_list if isinstance(btn_list, list) else [btn_list]
            for btn in targets:
                btn.update(mouse_pos)

        if mouse_down:
            self._handle_mouse_click(mouse_pos)

    # ------------------------------------------------------------------
    def _handle_keydown(self, event):
        if event.key == pygame.K_ESCAPE:
            if self.state == GameState.BATTLE:
                self.state = GameState.PAUSED
                self.play_sound("click")
                return
            elif self.state == GameState.PAUSED:
                self.state = GameState.BATTLE
                self.play_sound("click")
                return
            elif self.state in (GameState.HOW_TO_PLAY, GameState.SETTINGS,
                                 GameState.CAREER_PLACEHOLDER, GameState.FIGHT_SETUP):
                self.state = GameState.MAIN_MENU
                return

        if self.state == GameState.BATTLE:
            self._handle_battle_key(event)

        if self.state == GameState.FIGHT_SETUP:
            if event.key in (pygame.K_RIGHT, pygame.K_LEFT):
                idx = HEALTH_OPTIONS.index(self.selected_hp) if self.selected_hp in HEALTH_OPTIONS else 1
                idx += 1 if event.key == pygame.K_RIGHT else -1
                idx = max(0, min(len(HEALTH_OPTIONS) - 1, idx))
                self.selected_hp = HEALTH_OPTIONS[idx]
                self.play_sound("click")
            elif event.key == pygame.K_RETURN:
                self._start_battle()

    def _handle_battle_key(self, event):
        if self.player.is_defeated or self.computer.is_defeated:
            return
        key_name = pygame.key.name(event.key).upper()
        if len(key_name) != 1 or not key_name.isalpha():
            return

        challenge = self.player.challenge
        if challenge.locked_out > 0:
            return

        if key_name == challenge.current_letter:
            self._resolve_player_hit()
        else:
            self.player.stats.register_miss()
            challenge.register_wrong_key(MISS_LOCKOUT)
            self.play_sound("miss")
            fx, fy = self._player_letter_anchor()
            self.particles.spawn_label(fx, fy, "MISS", RED, size=FONT_SMALL)

    # ------------------------------------------------------------------
    def _handle_mouse_click(self, mouse_pos):
        if self.state == GameState.MAIN_MENU:
            for btn in self.buttons["menu"]:
                if btn.clicked(mouse_pos, True):
                    self.play_sound("click")
                    self._on_menu_click(btn.label)
                    return

        elif self.state == GameState.FIGHT_SETUP:
            for btn in self.buttons["wpm"]:
                if btn.clicked(mouse_pos, True):
                    self.play_sound("click")
                    self.selected_wpm = btn.wpm_value
                    return
            if self.buttons["setup_start"].clicked(mouse_pos, True):
                self.play_sound("click")
                self._start_battle()
                return
            if self.buttons["back"].clicked(mouse_pos, True):
                self.state = GameState.MAIN_MENU
                return

        elif self.state == GameState.PAUSED:
            if self.buttons["pause_resume"].clicked(mouse_pos, True):
                self.play_sound("click")
                self.state = GameState.BATTLE
            elif self.buttons["pause_restart"].clicked(mouse_pos, True):
                self.play_sound("click")
                self._start_battle()
            elif self.buttons["pause_menu"].clicked(mouse_pos, True):
                self.play_sound("click")
                self.state = GameState.MAIN_MENU

        elif self.state in (GameState.VICTORY, GameState.DEFEAT):
            if self.buttons["result_again"].clicked(mouse_pos, True):
                self.play_sound("click")
                self.state = GameState.FIGHT_SETUP
            elif self.buttons["result_menu"].clicked(mouse_pos, True):
                self.play_sound("click")
                self.state = GameState.MAIN_MENU

        elif self.state in (GameState.HOW_TO_PLAY, GameState.SETTINGS, GameState.CAREER_PLACEHOLDER):
            if self.buttons["back"].clicked(mouse_pos, True):
                self.play_sound("click")
                self.state = GameState.MAIN_MENU
                return
            if self.state == GameState.SETTINGS:
                self._handle_settings_click(mouse_pos)

    def _handle_settings_click(self, mouse_pos):
        if self.buttons["set_sound"].clicked(mouse_pos, True):
            self.play_sound("click")
            self.settings.toggle("sound_on")
        elif self.buttons["set_music"].clicked(mouse_pos, True):
            self.settings.toggle("music_on")
            self.play_sound("click")
        elif self.buttons["set_fullscreen"].clicked(mouse_pos, True):
            self.settings.toggle("fullscreen")
            self.play_sound("click")
            flags = pygame.RESIZABLE | (pygame.FULLSCREEN if self.settings["fullscreen"] else 0)
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
        elif self.buttons["set_layout"].clicked(mouse_pos, True):
            self.play_sound("click")
            layouts = ["QWERTY", "AZERTY", "QWERTZ"]
            cur = self.settings["keyboard_layout"]
            nxt = layouts[(layouts.index(cur) + 1) % len(layouts)] if cur in layouts else "QWERTY"
            self.settings["keyboard_layout"] = nxt

    def _on_menu_click(self, label):
        if label == "QUICK FIGHT":
            self.state = GameState.FIGHT_SETUP
        elif label == "CAREER MODE":
            self.state = GameState.CAREER_PLACEHOLDER
        elif label == "HOW TO PLAY":
            self.state = GameState.HOW_TO_PLAY
        elif label == "SETTINGS":
            self.state = GameState.SETTINGS
        elif label == "QUIT":
            self.running = False

    # ------------------------------------------------------------------
    def _start_battle(self):
        max_hp = self.selected_hp
        player_bar = HealthBar(80, 40, 420, 26, max_hp)
        computer_bar = HealthBar(WIDTH - 500, 40, 420, 26, max_hp)

        ground_y = HEIGHT - 130
        self.player = Fighter(WIDTH * 0.27, ground_y, PLAYER_COLOR, True, max_hp, player_bar)
        self.computer = Fighter(WIDTH * 0.73, ground_y, COMPUTER_COLOR, False, max_hp, computer_bar,
                                 ai_controller=TypistAI(self.selected_wpm))

        self.battle_time = 0.0
        self.countdown_value = 3
        self.countdown_timer = 0.0
        self.particles = ParticleSystem()
        self.state = GameState.COUNTDOWN

    # ------------------------------------------------------------------
    def _player_letter_anchor(self):
        return WIDTH // 2, HEIGHT // 2 - 40

    def _resolve_player_hit(self):
        challenge = self.player.challenge
        reaction = challenge.time_since_spawn
        tier, damage, is_crit = resolve_attack(reaction, self.player.stats.combo + 1)
        self.player.stats.register_hit(reaction, tier)

        self.player.stickman.play(Stickman.CRIT_PUNCH if is_crit else Stickman.PUNCH, 0.28)
        self.computer.stickman.play(Stickman.HIT, 0.22, power=1.6 if is_crit else 1.0)
        self.computer.apply_damage(damage)

        tx, ty = self.computer.stickman.base_x, self.computer.stickman.base_y - 90
        color = YELLOW if is_crit else WHITE
        self.particles.spawn_impact(tx, ty, color, count=18 if is_crit else 10)
        self.particles.spawn_damage_number(tx, ty - 20, damage, critical=is_crit)
        self.particles.spawn_label(tx, ty - 50, tier + "!", color,
                                    size=FONT_LARGE if is_crit else FONT_MED)

        label = combo_label(self.player.stats.combo)
        if label:
            self.particles.spawn_label(self.player.stickman.base_x, self.player.stickman.base_y - 130,
                                        label, ORANGE, size=FONT_MED)

        if is_crit:
            self.particles.trigger_shake(12, 0.25)
            self.play_sound("crit")
        else:
            self.play_sound("hit")

        self.player.new_target()

        if self.computer.hp <= 0:
            self._end_battle(won=True)

    def _resolve_computer_hit(self):
        ai_fighter = self.computer
        reaction = ai_fighter.challenge.time_since_spawn
        tier, damage, is_crit = resolve_attack(reaction, ai_fighter.stats.combo + 1)
        ai_fighter.stats.register_hit(reaction, tier)

        ai_fighter.stickman.play(Stickman.CRIT_PUNCH if is_crit else Stickman.PUNCH, 0.28)
        self.player.stickman.play(Stickman.HIT, 0.22, power=1.6 if is_crit else 1.0)
        self.player.apply_damage(damage)

        tx, ty = self.player.stickman.base_x, self.player.stickman.base_y - 90
        color = YELLOW if is_crit else WHITE
        self.particles.spawn_impact(tx, ty, color, count=18 if is_crit else 10)
        self.particles.spawn_damage_number(tx, ty - 20, damage, critical=is_crit)

        if is_crit:
            self.particles.trigger_shake(12, 0.25)
            self.play_sound("crit")
        else:
            self.play_sound("hit")

        ai_fighter.new_target()

        if self.player.hp <= 0:
            self._end_battle(won=False)

    def _end_battle(self, won):
        self.result = "VICTORY" if won else "DEFEAT"
        self.state = GameState.VICTORY if won else GameState.DEFEAT

    # ------------------------------------------------------------------
    def _update(self, dt):
        self.particles.update(dt)

        if self.state == GameState.COUNTDOWN:
            self._update_countdown(dt)
        elif self.state == GameState.BATTLE:
            self._update_battle(dt)
        elif self.state in (GameState.VICTORY, GameState.DEFEAT):
            if self.player:
                self.player.stickman.update(dt)
                self.player.health_bar.update(dt)
            if self.computer:
                self.computer.stickman.update(dt)
                self.computer.health_bar.update(dt)

    def _update_countdown(self, dt):
        self.countdown_timer += dt
        if self.countdown_timer >= 1.0:
            self.countdown_timer = 0.0
            self.countdown_value -= 1
            if self.countdown_value >= 0:
                self.play_sound("countdown")
            if self.countdown_value < 0:
                self.play_sound("fight")
                self.state = GameState.BATTLE

    def _update_battle(self, dt):
        self.battle_time += dt
        self.player.update(dt, accepting_input=True)
        self.computer.update(dt, accepting_input=True)

        ai = self.computer.ai
        if not self.computer.is_defeated and not self.player.is_defeated:
            if ai.has_reacted(self.computer.challenge.time_since_spawn):
                self._resolve_computer_hit()

    # ------------------------------------------------------------------
    # DRAW
    # ------------------------------------------------------------------
    def _draw(self):
        c = self.canvas
        c.blit(self.background, (0, 0))

        if self.state == GameState.MAIN_MENU:
            self._draw_main_menu(c)
        elif self.state == GameState.FIGHT_SETUP:
            self._draw_fight_setup(c)
        elif self.state == GameState.COUNTDOWN:
            self._draw_battle_scene(c)
            self._draw_countdown(c)
        elif self.state == GameState.BATTLE:
            self._draw_battle_scene(c)
        elif self.state == GameState.PAUSED:
            self._draw_battle_scene(c)
            self._draw_pause_overlay(c)
        elif self.state in (GameState.VICTORY, GameState.DEFEAT):
            self._draw_battle_scene(c, hide_prompt=True)
            self._draw_results(c)
        elif self.state == GameState.HOW_TO_PLAY:
            self._draw_how_to_play(c)
        elif self.state == GameState.SETTINGS:
            self._draw_settings(c)
        elif self.state == GameState.CAREER_PLACEHOLDER:
            self._draw_placeholder(c, "CAREER MODE", "Coming soon! Fight your way up the ranks in a full campaign.")

        # blit fixed canvas onto (possibly resized) real window, scaled
        win_w, win_h = self.screen.get_size()
        if (win_w, win_h) != (WIDTH, HEIGHT):
            scaled = pygame.transform.smoothscale(c, (win_w, win_h))
            self.screen.blit(scaled, (0, 0))
        else:
            self.screen.blit(c, (0, 0))
        pygame.display.flip()

    # ------------------------------------------------------------------
    def _draw_main_menu(self, c):
        draw_text(c, self.font_cache, "TYPE STICK MAN FIGHT", FONT_HUGE, CYAN,
                  center=(WIDTH // 2, 150), bold=True, shadow=True)
        draw_text(c, self.font_cache, "Your fingers are your weapons.", FONT_MED, GREY,
                  center=(WIDTH // 2, 210))

        # decorative idle stickmen either side of the title
        demo_l = Stickman(WIDTH * 0.15, 260, PLAYER_COLOR, True)
        demo_l.idle_time = pygame.time.get_ticks() / 1000.0
        demo_l.draw(c)
        demo_r = Stickman(WIDTH * 0.85, 260, COMPUTER_COLOR, False)
        demo_r.idle_time = pygame.time.get_ticks() / 1000.0 + 1.5
        demo_r.draw(c)

        for btn in self.buttons["menu"]:
            btn.draw(c, self.font_cache)

    def _draw_fight_setup(self, c):
        draw_text(c, self.font_cache, "SELECT OPPONENT DIFFICULTY", FONT_TITLE, WHITE,
                  center=(WIDTH // 2, 100), bold=True, shadow=True)

        for btn in self.buttons["wpm"]:
            selected = btn.wpm_value == self.selected_wpm
            base_color = ORANGE if selected else CYAN
            btn.color = base_color
            if selected:
                pygame.draw.rect(c, ORANGE, btn.rect, width=3, border_radius=10)
            btn.draw(c, self.font_cache)
            desc = WPM_DESCRIPTIONS.get(btn.wpm_value, "")
            draw_text(c, self.font_cache, desc, FONT_TINY, GREY,
                      center=(btn.rect.centerx, btn.rect.bottom - 16))

        # health selector row
        hy = 540
        draw_text(c, self.font_cache, f"MATCH HEALTH: {self.selected_hp} HP", FONT_MED, WHITE,
                  center=(WIDTH // 2, hy), bold=True)
        draw_text(c, self.font_cache, "(default 100 HP  \u2014  use \u2190 / \u2192 to change)", FONT_TINY, GREY,
                  center=(WIDTH // 2, hy + 28))

        self.buttons["setup_start"].draw(c, self.font_cache)
        self.buttons["back"].draw(c, self.font_cache)

    def _draw_pause_overlay(self, c):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        c.blit(overlay, (0, 0))
        draw_text(c, self.font_cache, "PAUSED", FONT_HUGE, WHITE, center=(WIDTH // 2, 200), bold=True)
        self.buttons["pause_resume"].draw(c, self.font_cache)
        self.buttons["pause_restart"].draw(c, self.font_cache)
        self.buttons["pause_menu"].draw(c, self.font_cache)

    def _draw_countdown(self, c):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 90))
        c.blit(overlay, (0, 0))
        display_val = self.countdown_value + 1
        text = str(display_val) if display_val > 0 else "FIGHT!"
        color = ORANGE if text == "FIGHT!" else WHITE
        scale = 1.0 - (self.countdown_timer * 0.15)
        size = int(FONT_HUGE * 1.8 * max(0.7, scale))
        draw_text(c, self.font_cache, text, size, color, center=(WIDTH // 2, HEIGHT // 2), bold=True, shadow=True)

    def _draw_how_to_play(self, c):
        draw_text(c, self.font_cache, "HOW TO PLAY", FONT_TITLE, CYAN, center=(WIDTH // 2, 80), bold=True)
        lines = [
            "A random letter appears in the center of the arena.",
            "Press that letter on your keyboard as fast as you can!",
            "",
            "PERFECT  (< 0.20s)   -  Critical Hit, huge damage",
            "GREAT    (< 0.40s)   -  Strong hit",
            "GOOD     (< 0.75s)   -  Solid hit",
            "SLOW     (> 0.75s)   -  Weak hit",
            "",
            "Wrong keys count as a MISS and briefly lock your input.",
            "Chain hits together to build a COMBO for bonus damage.",
            "The computer opponent reacts automatically based on its WPM.",
            "First fighter to 0 HP loses. Press ESC any time to pause.",
        ]
        y = 150
        for line in lines:
            color = YELLOW if line.startswith(("PERFECT", "GREAT", "GOOD", "SLOW")) else WHITE
            draw_text(c, self.font_cache, line, FONT_SMALL, color, center=(WIDTH // 2, y))
            y += 34
        self.buttons["back"].draw(c, self.font_cache)

    def _draw_settings(self, c):
        draw_text(c, self.font_cache, "SETTINGS", FONT_TITLE, CYAN, center=(WIDTH // 2, 160), bold=True)
        self.buttons["set_sound"].label = f"SOUND: {'ON' if self.settings['sound_on'] else 'OFF'}"
        self.buttons["set_music"].label = f"MUSIC: {'ON' if self.settings['music_on'] else 'OFF'}"
        self.buttons["set_fullscreen"].label = f"FULLSCREEN: {'ON' if self.settings['fullscreen'] else 'OFF'}"
        self.buttons["set_layout"].label = f"KEYBOARD LAYOUT: {self.settings['keyboard_layout']}"
        for key in ("set_sound", "set_music", "set_fullscreen", "set_layout"):
            self.buttons[key].draw(c, self.font_cache)
        draw_text(c, self.font_cache, "Settings are saved automatically.", FONT_TINY, GREY,
                  center=(WIDTH // 2, 550))
        self.buttons["back"].draw(c, self.font_cache)

    def _draw_placeholder(self, c, title, message):
        draw_text(c, self.font_cache, title, FONT_TITLE, CYAN, center=(WIDTH // 2, 260), bold=True)
        draw_text(c, self.font_cache, message, FONT_MED, WHITE, center=(WIDTH // 2, 320))
        draw_text(c, self.font_cache, "Press ESC or BACK to return to the main menu.", FONT_SMALL, GREY,
                  center=(WIDTH // 2, 370))
        self.buttons["back"].draw(c, self.font_cache)

    # ------------------------------------------------------------------
    def _draw_battle_scene(self, c, hide_prompt=False):
        if not self.player or not self.computer:
            return

        shake_x, shake_y = self.particles.get_shake_offset()
        offset = (int(shake_x), int(shake_y))

        scene = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

        # fighters
        self.player.stickman.draw(scene)
        self.computer.stickman.draw(scene)

        self.particles.draw(scene, self.font_cache)

        c.blit(scene, offset)

        # HUD is drawn without shake, on top
        self._draw_hud(c)

        if self.state == GameState.BATTLE and not hide_prompt:
            self._draw_letter_prompt(c)

    def _draw_hud(self, c):
        self.player.health_bar.draw(c, flip=False)
        self.computer.health_bar.draw(c, flip=True)

        draw_text(c, self.font_cache, "PLAYER", FONT_MED, PLAYER_COLOR, topleft=(80, 10), bold=True)
        # right-align COMPUTER label manually so it lines up with its health bar
        comp_label = self.font_cache.get(FONT_MED, bold=True).render("COMPUTER", True, COMPUTER_COLOR)
        c.blit(comp_label, (WIDTH - 80 - comp_label.get_width(), 10))

        draw_text(c, self.font_cache, f"{self.player.hp} HP", FONT_SMALL, WHITE, topleft=(80, 70))
        hp_r_text = self.font_cache.get(FONT_SMALL).render(f"{self.computer.hp} HP", True, WHITE)
        c.blit(hp_r_text, (WIDTH - 80 - hp_r_text.get_width(), 70))

        # WPM + combo readouts
        draw_text(c, self.font_cache, f"{self.player.stats.estimated_wpm} WPM", FONT_SMALL, GREY,
                  topleft=(80, 100))
        wpm_r = self.font_cache.get(FONT_SMALL).render(f"{self.selected_wpm} WPM", True, GREY)
        c.blit(wpm_r, (WIDTH - 80 - wpm_r.get_width(), 100))

        combo = self.player.stats.combo
        if combo >= 2:
            draw_text(c, self.font_cache, f"COMBO x{combo}", FONT_SMALL, ORANGE, topleft=(80, 128), bold=True)

        # battle timer, centered top
        mins = int(self.battle_time) // 60
        secs = int(self.battle_time) % 60
        draw_text(c, self.font_cache, f"{mins:01d}:{secs:02d}", FONT_MED, WHITE,
                  center=(WIDTH // 2, 30), bold=True)

    def _draw_letter_prompt(self, c):
        if self.player.is_defeated or self.computer.is_defeated:
            return
        cx, cy = self._player_letter_anchor()
        challenge = self.player.challenge
        box = pygame.Rect(0, 0, 96, 96)
        box.center = (cx, cy)

        locked = challenge.locked_out > 0
        box_color = RED if locked else CYAN
        bg = pygame.Surface((box.width, box.height), pygame.SRCALPHA)
        pygame.draw.rect(bg, (20, 22, 32, 220), bg.get_rect(), border_radius=14)
        c.blit(bg, box.topleft)
        pygame.draw.rect(c, box_color, box, width=3, border_radius=14)

        draw_text(c, self.font_cache, challenge.current_letter, FONT_HUGE - 10, WHITE,
                  center=box.center, bold=True)

        draw_text(c, self.font_cache, "TYPE THIS LETTER", FONT_TINY, GREY,
                  center=(cx, cy - 80))

    # ------------------------------------------------------------------
    def _draw_results(self, c):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 190))
        c.blit(overlay, (0, 0))

        won = self.result == "VICTORY"
        title_color = GREEN if won else RED
        draw_text(c, self.font_cache, "BATTLE RESULTS", FONT_MED, GREY, center=(WIDTH // 2, 110))
        draw_text(c, self.font_cache, self.result, FONT_HUGE, title_color,
                  center=(WIDTH // 2, 170), bold=True, shadow=True)

        stats = self.player.stats
        lines = [
            f"Average Reaction: {stats.average_reaction}s",
            f"Fastest Reaction: {stats.fastest_reaction}s",
            f"Estimated Speed: {stats.estimated_wpm} WPM",
            f"Accuracy: {stats.accuracy}%",
            f"Perfect Hits: {stats.perfects}",
            f"Misses: {stats.misses}",
            f"Highest Combo: {stats.highest_combo}",
        ]
        y = 250
        for line in lines:
            draw_text(c, self.font_cache, line, FONT_MED, WHITE, center=(WIDTH // 2, y))
            y += 38

        self.buttons["result_again"].draw(c, self.font_cache)
        self.buttons["result_menu"].draw(c, self.font_cache)
