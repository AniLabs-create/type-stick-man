"""
background.py
Builds a stylised dusk mountain-range backdrop entirely out of Pygame
drawing primitives (no external image assets / downloads required).
Rendered once to an off-screen Surface and cached, since it never changes.
"""

import random
import math
import pygame


def _lerp_color(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def build_mountain_background(width, height):
    surf = pygame.Surface((width, height))

    # --- Sky gradient (dusk: deep indigo -> warm orange near horizon) ---
    top_color = (18, 14, 40)
    mid_color = (54, 30, 66)
    horizon_color = (130, 60, 60)
    horizon_y = int(height * 0.62)

    for y in range(horizon_y):
        t = y / max(1, horizon_y)
        if t < 0.6:
            c = _lerp_color(top_color, mid_color, t / 0.6)
        else:
            c = _lerp_color(mid_color, horizon_color, (t - 0.6) / 0.4)
        pygame.draw.line(surf, c, (0, y), (width, y))

    # ground below horizon line, blended from horizon color to dark
    ground_top = horizon_color
    ground_bottom = (24, 16, 22)
    for y in range(horizon_y, height):
        t = (y - horizon_y) / max(1, height - horizon_y)
        c = _lerp_color(ground_top, ground_bottom, t)
        pygame.draw.line(surf, c, (0, y), (width, y))

    # --- Sun / moon glow near horizon ---
    sun_x, sun_y = int(width * 0.5), int(horizon_y * 0.72)
    for r, alpha in [(120, 18), (90, 26), (60, 40), (34, 70)]:
        glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 170, 90, alpha), (r, r), r)
        surf.blit(glow, (sun_x - r, sun_y - r), special_flags=pygame.BLEND_RGBA_ADD)
    pygame.draw.circle(surf, (255, 214, 160), (sun_x, sun_y), 26)

    # --- Distant stars (upper sky only) ---
    rng = random.Random(1337)
    for _ in range(90):
        x = rng.randint(0, width)
        y = rng.randint(0, int(horizon_y * 0.55))
        b = rng.randint(90, 200)
        size = rng.choice([1, 1, 1, 2])
        pygame.draw.circle(surf, (b, b, min(255, b + 30)), (x, y), size)

    # --- Layered mountain silhouettes (parallax, back to front) ---
    layers = [
        {"color": (46, 34, 66), "peak_h": 0.34, "base_y": 0.50, "roughness": 6, "seed": 11},
        {"color": (34, 24, 52), "peak_h": 0.44, "base_y": 0.58, "roughness": 5, "seed": 22},
        {"color": (22, 16, 34), "peak_h": 0.56, "base_y": 0.66, "roughness": 4, "seed": 33},
    ]

    for layer in layers:
        rng = random.Random(layer["seed"])
        points = [(0, height)]
        segments = layer["roughness"]
        seg_w = width / segments
        base_y = height * layer["base_y"]
        peak_range = height * layer["peak_h"]
        for i in range(segments + 1):
            x = i * seg_w
            y = base_y - rng.uniform(0.15, 1.0) * peak_range
            points.append((x, y))
        points.append((width, height))
        pygame.draw.polygon(surf, layer["color"], points)

        # thin ridge highlight
        ridge = [p for p in points[1:-1]]
        if len(ridge) >= 2:
            highlight = _lerp_color(layer["color"], (255, 200, 170), 0.18)
            pygame.draw.lines(surf, highlight, False, ridge, 2)

    # --- Faint mist band near the arena floor ---
    mist = pygame.Surface((width, 120), pygame.SRCALPHA)
    for y in range(120):
        alpha = int(60 * (1 - y / 120))
        pygame.draw.line(mist, (200, 190, 210, alpha), (0, y), (width, y))
    surf.blit(mist, (0, horizon_y - 20))

    # --- Ground / arena floor with subtle horizontal plank lines ---
    floor_rect = pygame.Rect(0, height - 90, width, 90)
    pygame.draw.rect(surf, (20, 14, 20), floor_rect)
    for i in range(6):
        yy = height - 90 + i * 15
        shade = 30 + i * 4
        pygame.draw.line(surf, (shade, shade - 6, shade), (0, yy), (width, yy), 1)

    return surf
