"""
typing_system.py
Handles random-letter target generation and running statistics
(accuracy, reaction time, estimated WPM, combo tracking) for a fighter.
"""

import random
import string

LETTERS = string.ascii_uppercase


class TypingStats:
    """Tracks running statistics for a fighter across a match."""

    def __init__(self):
        self.reaction_times = []
        self.hits = 0
        self.misses = 0
        self.perfects = 0
        self.greats = 0
        self.goods = 0
        self.slows = 0
        self.combo = 0
        self.highest_combo = 0

    def register_hit(self, reaction_time, tier):
        self.reaction_times.append(reaction_time)
        self.hits += 1
        self.combo += 1
        self.highest_combo = max(self.highest_combo, self.combo)
        if tier == "PERFECT":
            self.perfects += 1
        elif tier == "GREAT":
            self.greats += 1
        elif tier == "GOOD":
            self.goods += 1
        else:
            self.slows += 1

    def register_miss(self):
        self.misses += 1
        self.combo = 0

    @property
    def accuracy(self):
        total = self.hits + self.misses
        if total == 0:
            return 100.0
        return round(100.0 * self.hits / total, 1)

    @property
    def average_reaction(self):
        if not self.reaction_times:
            return 0.0
        return round(sum(self.reaction_times) / len(self.reaction_times), 3)

    @property
    def fastest_reaction(self):
        if not self.reaction_times:
            return 0.0
        return round(min(self.reaction_times), 3)

    @property
    def estimated_wpm(self):
        # Approximate: 1 correct keystroke ~ 1/5th of a "word".
        # WPM = (hits / 5) / minutes_spent_reacting
        if not self.reaction_times:
            return 0
        total_time_minutes = sum(self.reaction_times) / 60.0
        if total_time_minutes <= 0:
            return 0
        return max(0, round((len(self.reaction_times) / 5.0) / total_time_minutes))


class TypingChallenge:
    """
    Holds the current target letter for a fighter and the elapsed time
    since it was spawned. Time is advanced manually via update(dt) so it
    stays perfectly in sync with the game's pause state.
    """

    def __init__(self):
        self.current_letter = random.choice(LETTERS)
        self.time_since_spawn = 0.0
        self.locked_out = 0.0  # small delay after a wrong keypress

    def update(self, dt):
        self.time_since_spawn += dt
        if self.locked_out > 0:
            self.locked_out = max(0.0, self.locked_out - dt)

    def new_letter(self):
        # avoid repeating the same letter twice in a row for variety
        choices = [c for c in LETTERS if c != self.current_letter]
        self.current_letter = random.choice(choices)
        self.time_since_spawn = 0.0

    def register_wrong_key(self, lockout_seconds):
        self.locked_out = lockout_seconds
