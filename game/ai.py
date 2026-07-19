"""
ai.py
Simulates a "virtual typist" opponent. Instead of instantly reacting, the
AI waits an amount of time derived from its configured WPM (plus random
human-like jitter) before it "presses" the correct key and attacks.
"""

import random


class TypistAI:
    """
    Converts a target WPM into a per-letter reaction time model.

    Standard typing-speed convention: 1 "word" = 5 characters.
    So at W words per minute, average time per character =
        60 / (W * 5) seconds.

    We treat that as the AI's average single-keystroke reaction time,
    then add gaussian jitter so it doesn't feel like a metronome, and
    clamp to a sane minimum so nothing above 120 WPM becomes literally
    instant / unbeatable.
    """

    def __init__(self, wpm):
        self.wpm = wpm
        self.base_reaction = 60.0 / max(1, wpm * 5)
        # jitter scales a bit with speed so fast opponents still feel snappy
        self.jitter = max(0.03, self.base_reaction * 0.35)
        self.min_reaction = max(0.05, self.base_reaction * 0.35)
        self.next_reaction_time = self._roll_reaction_time()

    def _roll_reaction_time(self):
        t = random.gauss(self.base_reaction, self.jitter)
        return max(self.min_reaction, t)

    def roll_new_target(self):
        """Call this whenever the AI gets a fresh letter to react to."""
        self.next_reaction_time = self._roll_reaction_time()

    def has_reacted(self, time_since_spawn):
        return time_since_spawn >= self.next_reaction_time
