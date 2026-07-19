"""
text.py
Small font cache + draw helpers so we don't reload/recreate fonts every frame.
"""

import pygame


class FontCache:
    def __init__(self, font_name=None):
        self.font_name = font_name
        self._cache = {}

    def get(self, size, bold=False):
        key = (size, bold)
        if key not in self._cache:
            font = pygame.font.SysFont(self.font_name or "arial", size, bold=bold)
            self._cache[key] = font
        return self._cache[key]


def draw_text(surface, font_cache, text, size, color, center=None, topleft=None,
              bold=False, shadow=False):
    font = font_cache.get(size, bold=bold)
    rendered = font.render(text, True, color)
    if shadow:
        shadow_surf = font.render(text, True, (0, 0, 0))
        rect = shadow_surf.get_rect()
        if center:
            rect.center = (center[0] + 2, center[1] + 2)
        else:
            rect.topleft = (topleft[0] + 2, topleft[1] + 2)
        surface.blit(shadow_surf, rect)
    rect = rendered.get_rect()
    if center:
        rect.center = center
    elif topleft:
        rect.topleft = topleft
    surface.blit(rendered, rect)
    return rect
