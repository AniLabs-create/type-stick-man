"""
settings.py
Global constants, color palette and a persistent Settings object
(sound/music/fullscreen etc.) saved to a small JSON file next to main.py.
"""

import json
import os

# ---------------------------------------------------------------------------
# Window
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1200, 700
FPS = 60
TITLE = "TYPE STICK MAN FIGHT"

# ---------------------------------------------------------------------------
# Colors (dark neon arcade palette)
# ---------------------------------------------------------------------------
BLACK = (8, 9, 14)
NEAR_BLACK = (14, 16, 24)
PANEL = (20, 22, 32)
WHITE = (238, 241, 247)
GREY = (140, 146, 160)
DARK_GREY = (60, 64, 78)

CYAN = (0, 224, 255)
CYAN_DIM = (0, 120, 140)
ORANGE = (255, 99, 32)
RED = (255, 64, 64)
YELLOW = (255, 214, 64)
GREEN = (86, 224, 130)
PURPLE = (168, 92, 255)

PLAYER_COLOR = CYAN
COMPUTER_COLOR = (255, 90, 90)

HEALTH_HIGH = (86, 224, 130)
HEALTH_MID = (255, 214, 64)
HEALTH_LOW = (255, 64, 64)

# ---------------------------------------------------------------------------
# Fonts (paths resolved at runtime via pygame default font; sizes only here)
# ---------------------------------------------------------------------------
FONT_HUGE = 72
FONT_TITLE = 46
FONT_LARGE = 34
FONT_MED = 26
FONT_SMALL = 20
FONT_TINY = 16

# ---------------------------------------------------------------------------
# Gameplay tuning
# ---------------------------------------------------------------------------
DEFAULT_HP = 100

REACTION_PERFECT = 0.20
REACTION_GREAT = 0.40
REACTION_GOOD = 0.75
# anything slower than REACTION_GOOD is "SLOW"

DAMAGE_PERFECT = (12, 20)
DAMAGE_GREAT = (8, 12)
DAMAGE_GOOD = (5, 8)
DAMAGE_SLOW = (2, 5)

COMBO_DAMAGE_BONUS_PER_STACK = 0.03   # +3% damage per combo stack
COMBO_DAMAGE_BONUS_CAP = 0.45         # max +45%

MISS_LOCKOUT = 0.12  # small penalty delay after a wrong key press

WPM_OPTIONS = [20, 30, 40, 50, 60, 80, 100, 120]

WPM_DESCRIPTIONS = {
    20: "Training opponent",
    30: "Slow opponent",
    40: "Fast opponent",
    50: "Average opponent",
    60: "Expert opponent",
    80: "Very fast opponent",
    100: "Typing machine",
    120: "Insane opponent",
}

HEALTH_OPTIONS = [50, 100, 150, 200]

# ---------------------------------------------------------------------------
# Persistent settings
# ---------------------------------------------------------------------------
_SETTINGS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "settings_save.json")

_DEFAULTS = {
    "sound_on": True,
    "music_on": True,
    "fullscreen": False,
    "keyboard_layout": "QWERTY",
}


class Settings:
    """Small persistent settings wrapper, saved as JSON."""

    def __init__(self):
        self.data = dict(_DEFAULTS)
        self.load()

    def load(self):
        try:
            if os.path.exists(_SETTINGS_PATH):
                with open(_SETTINGS_PATH, "r") as f:
                    saved = json.load(f)
                self.data.update(saved)
        except (json.JSONDecodeError, OSError):
            self.data = dict(_DEFAULTS)

    def save(self):
        try:
            with open(_SETTINGS_PATH, "w") as f:
                json.dump(self.data, f, indent=2)
        except OSError:
            pass

    def __getitem__(self, key):
        return self.data.get(key, _DEFAULTS.get(key))

    def __setitem__(self, key, value):
        self.data[key] = value
        self.save()

    def toggle(self, key):
        self.data[key] = not self.data.get(key, False)
        self.save()
        return self.data[key]
