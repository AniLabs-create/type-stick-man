"""
states.py
Enumeration of all top-level game states used by the state machine in game.py
"""

from enum import Enum, auto


class GameState(Enum):
    MAIN_MENU = auto()
    FIGHT_SETUP = auto()
    COUNTDOWN = auto()
    BATTLE = auto()
    PAUSED = auto()
    VICTORY = auto()
    DEFEAT = auto()
    HOW_TO_PLAY = auto()
    SETTINGS = auto()
    CAREER_PLACEHOLDER = auto()
    QUIT = auto()
