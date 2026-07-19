"""
particles.py
Lightweight particle system: impact sparks and floating combat text
(damage numbers, PERFECT/GREAT/GOOD/SLOW callouts).
"""

import random
import pygame

from game.settings import FONT_MED, FONT_SMALL, WHITE


class Spark:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "radius")

    def __init__(self, x, y, color):
        angle = random.uniform(0, 6.283)
        speed = random.uniform(80, 260)
        self.x = x
        self.y = y
        self.vx = speed * pygame.math.Vector2(1, 0).rotate_rad(angle).x
        self.vy = speed * pygame.math.Vector2(1, 0).rotate_rad(angle).y
        self.max_life = random.uniform(0.25, 0.5)
        self.life = self.max_life
        self.color = color
        self.radius = random.uniform(2, 4)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 500 * dt  # gravity
        self.vx *= 0.90
        self.life -= dt
        return self.life > 0

    def draw(self, surface):
        if self.life <= 0:
            return
        alpha = max(0, min(255, int(255 * (self.life / self.max_life))))
        s = pygame.Surface((self.radius * 2 + 2, self.radius * 2 + 2), pygame.SRCALPHA)
        color = (*self.color, alpha)
        pygame.draw.circle(s, color, (self.radius + 1, self.radius + 1), self.radius)
        surface.blit(s, (self.x - self.radius - 1, self.y - self.radius - 1))


class FloatingText:
    def __init__(self, x, y, text, color, size=FONT_MED, rise=70, life=0.9):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.size = size
        self.rise = rise
        self.max_life = life
        self.life = life

    def update(self, dt):
        self.life -= dt
        self.y -= (self.rise * dt) / max(0.001, self.max_life) * dt * 60
        return self.life > 0

    def draw(self, surface, font_cache):
        if self.life <= 0:
            return
        alpha = max(0, min(255, int(255 * (self.life / self.max_life))))
        font = font_cache.get(self.size)
        rendered = font.render(self.text, True, self.color)
        rendered.set_alpha(alpha)
        rect = rendered.get_rect(center=(self.x, self.y))
        surface.blit(rendered, rect)


class ParticleSystem:
    def __init__(self):
        self.sparks = []
        self.texts = []
        self.shake_time = 0.0
        self.shake_strength = 0.0

    def spawn_impact(self, x, y, color, count=14):
        for _ in range(count):
            self.sparks.append(Spark(x, y, color))

    def spawn_damage_number(self, x, y, amount, critical=False):
        color = (255, 214, 64) if critical else WHITE
        size = FONT_MED if critical else FONT_SMALL
        text = f"-{amount}" + ("!" if critical else "")
        self.texts.append(FloatingText(x, y, text, color, size=size))

    def spawn_label(self, x, y, text, color, size=FONT_MED):
        self.texts.append(FloatingText(x, y, text, color, size=size, rise=50, life=0.7))

    def trigger_shake(self, strength=10, duration=0.25):
        self.shake_strength = strength
        self.shake_time = duration

    def get_shake_offset(self):
        if self.shake_time <= 0:
            return 0, 0
        s = self.shake_strength * (self.shake_time / 0.25)
        return random.uniform(-s, s), random.uniform(-s, s)

    def update(self, dt):
        self.sparks = [s for s in self.sparks if s.update(dt)]
        self.texts = [t for t in self.texts if t.update(dt)]
        if self.shake_time > 0:
            self.shake_time = max(0.0, self.shake_time - dt)

    def draw(self, surface, font_cache):
        for s in self.sparks:
            s.draw(surface)
        for t in self.texts:
            t.draw(surface, font_cache)
