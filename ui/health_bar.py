"""
health_bar.py
Animated health bar: the visible fill eases toward the true HP value so
damage feels punchy (a bright "trailing" chunk shows recent damage).
"""

import pygame

from game.settings import HEALTH_HIGH, HEALTH_MID, HEALTH_LOW, DARK_GREY, WHITE


class HealthBar:
    def __init__(self, x, y, width, height, max_hp):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.max_hp = max_hp
        self.hp = max_hp
        self.display_hp = float(max_hp)  # eased value
        self.trail_hp = float(max_hp)    # slower trailing value for damage flash

    def set_hp(self, hp):
        self.hp = max(0, min(self.max_hp, hp))

    def update(self, dt):
        # ease display value toward true hp
        diff = self.hp - self.display_hp
        self.display_hp += diff * min(1.0, dt * 10)
        if abs(diff) < 0.5:
            self.display_hp = self.hp

        # trail eases slower, creating a "damage ghost" effect
        diff2 = self.hp - self.trail_hp
        self.trail_hp += diff2 * min(1.0, dt * 3)
        if abs(diff2) < 0.5:
            self.trail_hp = self.hp

    def _color_for(self, ratio):
        if ratio > 0.5:
            return HEALTH_HIGH
        elif ratio > 0.2:
            return HEALTH_MID
        return HEALTH_LOW

    def draw(self, surface, flip=False):
        pct = max(0.0, self.display_hp / self.max_hp)
        trail_pct = max(0.0, self.trail_hp / self.max_hp)

        # background
        bg_rect = pygame.Rect(self.x, self.y, self.width, self.height)
        pygame.draw.rect(surface, DARK_GREY, bg_rect, border_radius=6)

        def bar_rect(p):
            w = int(self.width * p)
            if flip:
                return pygame.Rect(self.x + self.width - w, self.y, w, self.height)
            return pygame.Rect(self.x, self.y, w, self.height)

        # trailing "damage ghost" (drawn first, brighter/red)
        if trail_pct > pct:
            pygame.draw.rect(surface, (255, 120, 120), bar_rect(trail_pct), border_radius=6)

        color = self._color_for(pct)
        pygame.draw.rect(surface, color, bar_rect(pct), border_radius=6)
        pygame.draw.rect(surface, WHITE, bg_rect, width=2, border_radius=6)
