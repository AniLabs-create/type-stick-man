# Type Stick Man Fight

A 1v1 stickman fighting game where **your typing speed and reaction time are your weapons**. Press the letter shown on screen as fast as you can to punch the computer opponent — the faster you react, the harder you hit.

Built with Python + Pygame. No external image assets, no APIs, no internet required after install. The mountain backdrop is drawn entirely in code (parallax silhouettes, gradient dusk sky, procedural stars) rather than a downloaded photo, since this environment can only reach package registries, not general image hosts — it also means the game has a consistent, zero-asset-file footprint.

---

## 1. Install dependencies

```bash
pip install -r requirements.txt
```

This installs `pygame` (rendering/input/audio) and `numpy` (used only to synthesize the punch/UI sound effects on the fly — the game still runs fine without it, just silently).

## 2. Run the game

```bash
python main.py
```

The window is resizable; the game always renders internally at a fixed 1200×700 canvas and scales to fit, so nothing gets stretched oddly.

## 3. Controls

| Action | Key |
|---|---|
| Attack (press the shown letter) | `A`–`Z` |
| Pause / unpause | `Esc` |
| Change match HP in setup screen | `←` / `→` |
| Start fight from setup screen | `Enter` or the **START FIGHT** button |
| Menus / buttons | Mouse click |

---

## 4. Code structure

```text
type_stickman_fight/
├── main.py                 # Entry point — creates Game() and calls run()
├── requirements.txt
├── README.md
│
├── game/
│   ├── game.py              # Game class: state machine, event handling, drawing
│   ├── states.py            # GameState enum (MAIN_MENU, BATTLE, PAUSED, ...)
│   ├── combat.py            # Reaction-time -> tier -> damage math, Fighter wrapper
│   ├── typing_system.py     # Random letter generator + running stats (WPM/accuracy)
│   ├── ai.py                # TypistAI — converts opponent WPM into reaction timing
│   ├── particles.py         # Impact sparks, floating damage numbers, screen shake
│   ├── background.py        # Procedural mountain-scenery background renderer
│   └── settings.py          # Constants, color palette, persistent Settings (JSON)
│
├── entities/
│   └── stickman.py           # Stickman: draws + animates idle/punch/hit/defeat
│
└── ui/
    ├── buttons.py             # Hoverable menu Button widget
    ├── health_bar.py          # Animated health bar (with "damage ghost" trail)
    └── text.py                 # Font cache + draw_text helper
```

The `Game` class in `game/game.py` is the only place that touches `pygame.display` — every screen (`MAIN_MENU`, `FIGHT_SETUP`, `COUNTDOWN`, `BATTLE`, `PAUSED`, `VICTORY`/`DEFEAT`, `HOW_TO_PLAY`, `SETTINGS`) has its own small `_draw_*` method and shares one `_handle_mouse_click` / `_handle_keydown` dispatcher, so no single function does everything.

A `Fighter` (in `combat.py`) bundles together everything one combatant needs: a `Stickman` (visuals), a `HealthBar`, a `TypingChallenge` (current letter + elapsed time), and `TypingStats` (accuracy, reaction times, combo). The human player and the computer both use the same `Fighter` object — the only difference is the computer also has a `TypistAI` attached that decides *when* it "presses" its key.

All animation timers use per-frame `dt` (delta time), not frame counts, so speed is consistent regardless of frame rate, and the pause screen genuinely freezes gameplay (nothing keeps ticking underneath it).

---

## 5. Where to change opponent speeds

- **Available WPM tiers show on the setup screen:** `game/settings.py` → `WPM_OPTIONS` and `WPM_DESCRIPTIONS`.
- **How WPM converts to actual reaction timing:** `game/ai.py` → `TypistAI.__init__`. It uses the standard "1 word = 5 characters" typing convention (`60 / (wpm * 5)` seconds per keystroke), then adds Gaussian jitter (`self.jitter`) so the AI doesn't feel like a metronome. Tweak `jitter` and `min_reaction` there to make opponents feel more/less human or to raise/lower the practical difficulty ceiling.

## 6. Where to change damage / reaction-time balancing

All in `game/settings.py`:

- `REACTION_PERFECT / REACTION_GREAT / REACTION_GOOD` — the reaction-time thresholds (seconds) for each tier.
- `DAMAGE_PERFECT / DAMAGE_GREAT / DAMAGE_GOOD / DAMAGE_SLOW` — `(min, max)` damage rolled for each tier.
- `COMBO_DAMAGE_BONUS_PER_STACK` / `COMBO_DAMAGE_BONUS_CAP` — how much extra damage each combo stack adds, and the cap.
- `MISS_LOCKOUT` — how long (seconds) a wrong keypress locks out further input.

The actual resolution pipeline (`resolve_tier`, `roll_damage`, `apply_combo_bonus`) lives in `game/combat.py` if you want to change the *shape* of the curve rather than just the numbers (e.g. make it scale continuously with reaction time instead of stepped tiers).

## 7. What to add next

- **Career Mode**: a ladder of opponents with increasing WPM/HP, currently a placeholder screen (`GameState.CAREER_PLACEHOLDER`).
- **More opponent "personalities"**: e.g. an AI that occasionally misses on purpose, or speeds up when low on HP, instead of a flat WPM.
- **Combo-based special moves**: a meter that fills with combo and unlocks a bigger finishing attack.
- **Keyboard layout support**: `SETTINGS` currently just stores a `keyboard_layout` preference; wiring it to remap `key_name` in `Game._handle_battle_key` for AZERTY/QWERTZ would make it functional.
- **Music track**: `settings["music_on"]` is tracked but no music is currently loaded/played — hook up `pygame.mixer.music` with a generated or licensed loop.
- **Round/best-of-3 match structure** using the existing `HEALTH_OPTIONS` selector as a "rounds" selector instead.

---

Enjoy the fight — and don't forget: your fingers are your weapons. 🥊
