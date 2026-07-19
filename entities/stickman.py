"""
stickman.py
A physics-driven stickman fighter.

Instead of pure keyframe animation, the arms/head/torso react to real
forces:
  - Punches give the fist a velocity impulse and let a spring-damper pull
    it back to the shoulder, so swings have real acceleration, overshoot
    and follow-through instead of just interpolating to a pose.
  - Taking a hit applies a knockback impulse to the whole upper body
    (a damped spring "flinch" driven by velocity, not a canned curve).
  - Getting knocked out drops the whole skeleton into a small ragdoll
    simulation: Verlet-integrated joints connected by rigid distance
    constraints, affected by gravity and ground collision, so every
    knockout collapse plays out a little differently.

Drawn with pure Pygame primitives (circle head, line body/arms/legs) --
no image assets.
"""

import math
import random
import pygame
from pygame.math import Vector2


# ---------------------------------------------------------------------------
# Small Verlet-physics helpers (used only for the ragdoll knockout state)
# ---------------------------------------------------------------------------
class _Point:
    __slots__ = ("pos", "prev", "pinned")

    def __init__(self, pos):
        self.pos = Vector2(pos)
        self.prev = Vector2(pos)
        self.pinned = False

    def integrate(self, dt, gravity, damping):
        if self.pinned:
            return
        vel = (self.pos - self.prev) * damping
        self.prev = Vector2(self.pos)
        self.pos += vel
        self.pos.y += gravity * dt * dt

    def apply_impulse(self, impulse):
        # Verlet velocity is (pos - prev); nudging `prev` the opposite
        # way instantly adds velocity without touching current position.
        self.prev -= impulse


def _satisfy_distance(p1, p2, rest_len, stiffness=1.0):
    delta = p2.pos - p1.pos
    dist = delta.length()
    if dist < 1e-5:
        return
    diff = (dist - rest_len) / dist * stiffness
    if p1.pinned and p2.pinned:
        return
    elif p1.pinned:
        p2.pos -= delta * diff
    elif p2.pinned:
        p1.pos += delta * diff
    else:
        p1.pos += delta * diff * 0.5
        p2.pos -= delta * diff * 0.5


def _ground_collide(p, floor_y, friction=0.6):
    if p.pos.y > floor_y:
        p.pos.y = floor_y
        vx = (p.pos.x - p.prev.x) * friction
        p.prev.x = p.pos.x - vx
        p.prev.y = p.pos.y + abs(p.pos.y - p.prev.y) * 0.3  # kill vertical bounce a bit


class Stickman:
    IDLE = "idle"
    PUNCH = "punch"
    CRIT_PUNCH = "crit_punch"
    HIT = "hit"
    DEFEAT = "defeat"

    def __init__(self, x, y, color, facing_right=True, scale=1.0):
        self.base_x = x
        self.base_y = y  # y = ground contact point (feet) -- stays fixed as "home" anchor
        self.color = color
        self.facing_right = facing_right
        self.scale = scale

        self.anim_state = Stickman.IDLE
        self.anim_time = 0.0
        self.anim_duration = 0.0

        self.idle_time = 0.0
        self.defeated = False

        # Proportions
        s = scale
        self.head_r = 16 * s
        self.torso_len = 46 * s
        self.leg_len = 44 * s
        self.arm_len = 34 * s

        d = self._dir()
        shoulder0 = Vector2(x + d * 0, y - self.leg_len - self.torso_len)

        # Spring-driven fists (active during normal gameplay, before ragdoll)
        self.hand_f = Vector2(shoulder0.x + d * self.arm_len * 0.6, shoulder0.y + self.arm_len * 0.5)
        self.hand_f_vel = Vector2(0, 0)
        self.hand_b = Vector2(shoulder0.x + d * self.arm_len * 0.5, shoulder0.y + self.arm_len * 0.85)
        self.hand_b_vel = Vector2(0, 0)

        # Whole-body "flinch" offset -- a damped spring, not a fixed curve
        self.knock_offset = Vector2(0, 0)
        self.knock_vel = Vector2(0, 0)

        self._last_hit_impulse = Vector2(0, 0)

        # Ragdoll (built lazily once the fighter is knocked out)
        self.ragdoll_active = False
        self.ragdoll_points = None
        self.ragdoll_constraints = None
        self.ragdoll_settle_timer = 0.0

    # ------------------------------------------------------------------
    def play(self, state, duration, power=1.0):
        if self.defeated and state != Stickman.DEFEAT:
            return
        self.anim_state = state
        self.anim_time = 0.0
        self.anim_duration = duration

        d = self._dir()
        if state == Stickman.HIT:
            # Real impulse applied to a damped spring -- push the upper
            # body away from the attacker and slightly up.
            impulse = Vector2(-d * 220 * power, -70 * power)
            self.knock_vel += impulse
            self._last_hit_impulse = impulse
        elif state in (Stickman.PUNCH, Stickman.CRIT_PUNCH):
            # Give the fist an actual velocity kick toward the target so
            # the swing accelerates like a real punch instead of just
            # easing toward a pose.
            punch_power = (260 if state == Stickman.PUNCH else 420) * power
            self.hand_f_vel += Vector2(d * punch_power, -punch_power * 0.15)

    def trigger_defeat(self):
        if self.defeated:
            return
        self.defeated = True
        self.anim_state = Stickman.DEFEAT
        self._build_ragdoll()

    # ------------------------------------------------------------------
    def _dir(self):
        return 1 if self.facing_right else -1

    def _kinematic_pose(self):
        """Compute head/neck/hip/feet for the *non-ragdoll* skeleton."""
        d = self._dir()
        s = self.scale
        bob = math.sin(self.idle_time * 3.0) * 3 * s

        lean = 0.0
        if self.anim_state in (Stickman.PUNCH, Stickman.CRIT_PUNCH):
            p = min(1.0, self.anim_time / max(0.001, self.anim_duration))
            curve = math.sin(p * math.pi)
            power = 1.0 if self.anim_state == Stickman.PUNCH else 1.6
            lean = curve * 6 * d * power

        feet_x = self.base_x + self.knock_offset.x
        feet_y = self.base_y

        hip = Vector2(feet_x + lean * 0.3, feet_y - self.leg_len) + Vector2(0, self.knock_offset.y * 0.3)
        neck = Vector2(feet_x + lean, feet_y - self.leg_len - self.torso_len + bob) + self.knock_offset
        head = Vector2(feet_x + lean * 1.2,
                        feet_y - self.leg_len - self.torso_len - self.head_r - 2 + bob) + self.knock_offset

        leg_sway = math.sin(self.idle_time * 3.0) * 3 * s
        foot_f = Vector2(feet_x - 10 * s * d + leg_sway, feet_y)
        foot_b = Vector2(feet_x + 10 * s * d - leg_sway, feet_y)

        return head, neck, hip, foot_f, foot_b

    # ------------------------------------------------------------------
    def _update_spring_hands(self, dt, neck):
        """Fists chase their pose target with a real mass-spring-damper,
        then get soft-constrained back to arm's reach of the shoulder --
        this is what gives punches momentum, overshoot and recoil."""
        d = self._dir()

        if self.anim_state in (Stickman.PUNCH, Stickman.CRIT_PUNCH):
            p = min(1.0, self.anim_time / max(0.001, self.anim_duration))
            curve = math.sin(p * math.pi)
            power = 1.0 if self.anim_state == Stickman.PUNCH else 1.6
            target_f = neck + Vector2(d * self.arm_len * (0.55 + 0.75 * curve * power),
                                       self.arm_len * 0.45 - curve * 10)
        else:
            target_f = neck + Vector2(d * self.arm_len * 0.6, self.arm_len * 0.5)
        target_b = neck + Vector2(d * self.arm_len * 0.5, self.arm_len * 0.85)

        SPRING_K = 190.0
        DAMPING = 11.0

        for hand_attr, vel_attr, target in (("hand_f", "hand_f_vel", target_f),
                                             ("hand_b", "hand_b_vel", target_b)):
            pos = getattr(self, hand_attr)
            vel = getattr(self, vel_attr)
            accel = (target - pos) * SPRING_K - vel * DAMPING
            vel += accel * dt
            pos += vel * dt

            # Soft reach constraint so the arm can't stretch unnaturally.
            offset = pos - neck
            dist = offset.length()
            if dist > self.arm_len * 1.15:
                pos = neck + offset.normalize() * self.arm_len * 1.15
                vel *= 0.5

            setattr(self, hand_attr, pos)
            setattr(self, vel_attr, vel)

    def _update_knock_offset(self, dt):
        """Damped spring pulling the flinch offset back to zero -- real
        harmonic-oscillator physics instead of a fixed sine curve."""
        SPRING_K = 260.0
        DAMPING = 16.0
        accel = -self.knock_offset * SPRING_K - self.knock_vel * DAMPING
        self.knock_vel += accel * dt
        self.knock_offset += self.knock_vel * dt

    # ------------------------------------------------------------------
    def _build_ragdoll(self):
        head, neck, hip, foot_f, foot_b = self._kinematic_pose()
        pts = {
            "head": _Point(head),
            "neck": _Point(neck),
            "hip": _Point(hip),
            "foot_f": _Point(foot_f),
            "foot_b": _Point(foot_b),
            "hand_f": _Point(self.hand_f),
            "hand_b": _Point(self.hand_b),
        }
        # Seed initial velocity from the finishing blow + current arm motion.
        for key in pts:
            pts[key].prev -= self._last_hit_impulse * 0.02
        pts["hand_f"].apply_impulse(self.hand_f_vel * 0.02)
        pts["hand_b"].apply_impulse(self.hand_b_vel * 0.02)
        # small random torque so every knockout falls a little differently
        pts["foot_b"].prev.x += random.uniform(-6, 6)
        pts["hip"].prev.x += random.uniform(-4, 4)

        self.ragdoll_points = pts
        self.ragdoll_constraints = [
            ("head", "neck", self.head_r + 4, 1.0),
            ("neck", "hip", self.torso_len, 1.0),
            ("hip", "foot_f", self.leg_len, 0.9),
            ("hip", "foot_b", self.leg_len, 0.9),
            ("neck", "hand_f", self.arm_len, 0.6),
            ("neck", "hand_b", self.arm_len, 0.6),
            ("head", "hip", self.head_r + self.torso_len, 0.3),  # loose stabilizer
        ]
        self.ragdoll_active = True
        self.ragdoll_settle_timer = 0.0

    def _update_ragdoll(self, dt):
        pts = self.ragdoll_points
        floor_y = self.base_y + 4
        gravity = 900.0
        damping = 0.985

        substeps = 2
        sub_dt = dt / substeps
        for _ in range(substeps):
            for p in pts.values():
                p.integrate(sub_dt, gravity, damping)
            for _ in range(3):
                for a, b, rest, stiff in self.ragdoll_constraints:
                    _satisfy_distance(pts[a], pts[b], rest, stiff)
                for p in pts.values():
                    _ground_collide(p, floor_y)

        self.ragdoll_settle_timer += dt

    # ------------------------------------------------------------------
    def update(self, dt):
        self.idle_time += dt

        if self.ragdoll_active:
            self._update_ragdoll(dt)
            return

        if self.anim_state != Stickman.IDLE:
            self.anim_time += dt
            if self.anim_time >= self.anim_duration:
                self.anim_state = Stickman.IDLE
                self.anim_time = 0.0

        self._update_knock_offset(dt)
        _, neck, _, _, _ = self._kinematic_pose()
        self._update_spring_hands(dt, neck)

    # ------------------------------------------------------------------
    def draw(self, surface):
        color = self.color
        width = max(3, int(4 * self.scale))

        if self.ragdoll_active:
            pts = self.ragdoll_points
            head, neck, hip = pts["head"].pos, pts["neck"].pos, pts["hip"].pos
            foot_f, foot_b = pts["foot_f"].pos, pts["foot_b"].pos
            hand_f, hand_b = pts["hand_f"].pos, pts["hand_b"].pos
        else:
            head, neck, hip, foot_f, foot_b = self._kinematic_pose()
            hand_f, hand_b = self.hand_f, self.hand_b

        pygame.draw.line(surface, color, hip, foot_b, width)
        pygame.draw.line(surface, color, neck, hand_b, width)
        pygame.draw.line(surface, color, hip, neck, width + 1)
        pygame.draw.line(surface, color, hip, foot_f, width)
        pygame.draw.circle(surface, color, (int(head.x), int(head.y)), int(self.head_r), width)
        pygame.draw.line(surface, color, neck, hand_f, width)

        # Critical hit impact flash at the fist
        if self.anim_state == Stickman.CRIT_PUNCH and not self.ragdoll_active:
            p = min(1.0, self.anim_time / max(0.001, self.anim_duration))
            if 0.1 < p < 0.5:
                flash_r = int(10 + 14 * math.sin((p - 0.1) / 0.4 * math.pi))
                flash_surf = pygame.Surface((flash_r * 2, flash_r * 2), pygame.SRCALPHA)
                pygame.draw.circle(flash_surf, (255, 214, 64, 180), (flash_r, flash_r), flash_r)
                surface.blit(flash_surf, (hand_f.x - flash_r, hand_f.y - flash_r))

        return hand_f  # useful for spawning particles at the fist
