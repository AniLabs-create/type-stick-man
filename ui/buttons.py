"""
buttons.py
Simple rectangular menu button with hover glow, used across menu screens.
"""

import pygame

from game.settings import WHITE, CYAN, PANEL, DARK_GREY
from ui.text import draw_text


class Button:
    def __init__(self, rect, label, size=26, color=CYAN, subtitle=None):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.size = size
        self.color = color
        self.subtitle = subtitle
        self.hovered = False

    def update(self, mouse_pos):
        self.hovered = self.rect.collidepoint(mouse_pos)

    def clicked(self, mouse_pos, mouse_down_event):
        return mouse_down_event and self.rect.collidepoint(mouse_pos)

    def draw(self, surface, font_cache):
        bg = (30, 33, 46) if not self.hovered else (40, 46, 64)
        pygame.draw.rect(surface, bg, self.rect, border_radius=10)
        border_color = self.color if self.hovered else DARK_GREY
        pygame.draw.rect(surface, border_color, self.rect, width=2, border_radius=10)

        if self.hovered:
            glow = pygame.Surface((self.rect.width + 12, self.rect.height + 12), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*self.color, 40), glow.get_rect(), border_radius=14)
            surface.blit(glow, (self.rect.x - 6, self.rect.y - 6))

        text_color = self.color if self.hovered else WHITE
        cy = self.rect.centery - (8 if self.subtitle else 0)
        draw_text(surface, font_cache, self.label, self.size, text_color,
                  center=(self.rect.centerx, cy), bold=True)
        if self.subtitle:
            draw_text(surface, font_cache, self.subtitle, self.size - 12,
                      (170, 175, 190), center=(self.rect.centerx, self.rect.centery + 16))
