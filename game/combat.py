"""
combat.py
Pure combat-resolution logic: turns a reaction time into a hit "tier",
a damage roll, and applies combo scaling. Also defines the Fighter
wrapper that ties a Stickman + HealthBar + TypingChallenge + TypingStats
together into one convenient object used by the battle state.
"""

import random

from game.settings import (
    REACTION_PERFECT, REACTION_GREAT, REACTION_GOOD,
    DAMAGE_PERFECT, DAMAGE_GREAT, DAMAGE_GOOD, DAMAGE_SLOW,
    COMBO_DAMAGE_BONUS_PER_STACK, COMBO_DAMAGE_BONUS_CAP,
)


def resolve_tier(reaction_time):
    """Return the hit tier name for a given reaction time in seconds."""
    if reaction_time <= REACTION_PERFECT:
        return "PERFECT"
    elif reaction_time <= REACTION_GREAT:
        return "GREAT"
    elif reaction_time <= REACTION_GOOD:
        return "GOOD"
    else:
        return "SLOW"


def roll_damage(tier):
    ranges = {
        "PERFECT": DAMAGE_PERFECT,
        "GREAT": DAMAGE_GREAT,
        "GOOD": DAMAGE_GOOD,
        "SLOW": DAMAGE_SLOW,
    }
    lo, hi = ranges[tier]
    return random.randint(lo, hi)


def apply_combo_bonus(base_damage, combo_count):
    """Combo stacks (post-increment) add a small % damage bonus, capped."""
    bonus = min(COMBO_DAMAGE_BONUS_CAP, combo_count * COMBO_DAMAGE_BONUS_PER_STACK)
    return int(round(base_damage * (1.0 + bonus)))


def resolve_attack(reaction_time, combo_count_after_hit):
    """
    Full resolution pipeline for a successful keypress.
    Returns (tier, final_damage, is_critical)
    """
    tier = resolve_tier(reaction_time)
    base = roll_damage(tier)
    final = apply_combo_bonus(base, combo_count_after_hit)
    is_critical = tier == "PERFECT"
    return tier, final, is_critical


def combo_label(combo_count):
    """Small text label shown for combo milestones, or None."""
    if combo_count >= 10:
        return "FIRESTREAK!"
    elif combo_count >= 5:
        return "3x COMBO"
    elif combo_count >= 3:
        return "2x COMBO"
    return None


class Fighter:
    """
    Bundles everything one combatant needs during a battle:
    stickman visuals, health bar, typing challenge/state and stats.
    Works for both the human player and the AI (ai_controller is None
    for the human player).
    """

    def __init__(self, x, feet_y, color, facing_right, max_hp, health_bar,
                 ai_controller=None):
        from entities.stickman import Stickman
        from game.typing_system import TypingChallenge, TypingStats

        self.stickman = Stickman(x, feet_y, color, facing_right=facing_right)
        self.health_bar = health_bar
        self.max_hp = max_hp
        self.hp = max_hp
        self.challenge = TypingChallenge()
        self.stats = TypingStats()
        self.ai = ai_controller  # TypistAI or None for human player
        self.is_defeated = False

    def apply_damage(self, amount):
        self.hp = max(0, self.hp - amount)
        self.health_bar.set_hp(self.hp)
        if self.hp <= 0 and not self.is_defeated:
            self.is_defeated = True
            self.stickman.trigger_defeat()

    def new_target(self):
        self.challenge.new_letter()
        if self.ai:
            self.ai.roll_new_target()

    def update(self, dt, accepting_input):
        self.stickman.update(dt)
        self.health_bar.update(dt)
        if accepting_input and not self.is_defeated:
            self.challenge.update(dt)
