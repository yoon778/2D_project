"""Ground combat and zombie behavior, independent of rendering."""
from dataclasses import dataclass, field
import math

if __package__:
    from .core import Player, Wall, move_player, wall_blocks, PLAYER_RADIUS, WALK_SPEED, WORLD_WIDTH, WORLD_HEIGHT
    from .locomotion import is_backstep, select_facing
    from .zombie_navigation import find_route
else:
    from core import Player, Wall, move_player, wall_blocks, PLAYER_RADIUS, WALK_SPEED, WORLD_WIDTH, WORLD_HEIGHT
    from locomotion import is_backstep, select_facing
    from zombie_navigation import find_route


ATTACK_DURATION = 0.6
ATTACK_HIT_TIME = 0.18
ATTACK_RANGE = 70.0
ATTACK_HALF_ANGLE = math.radians(30)
_PUNCH_RANGE = 42.0
_PUNCH_HALF_ANGLE = math.radians(22)
_PUNCH_DURATION = 0.42
_PUNCH_HIT_TIME = 0.16
_PUNCH_STUN_DURATION = 0.24
_STATIONARY_SWING_DURATION = 0.66
_STATIONARY_SWING_HIT_TIME = 0.24
STUN_DURATION = 0.70
SECONDARY_STUN_DURATION = 0.28
BACKSTEP_SPEED = 65.0
SNEAK_SPEED = 55.0
SPRINT_SPEED = 135.0
MAX_STAMINA = 100.0
_SPRINT_DRAIN = 25.0
_STAMINA_RECOVERY = 20.0
_SPRINT_RECOVERY_THRESHOLD = 25.0
_STAMINA_EPSILON = 1e-8
_HIT_RECOIL_DURATION = 0.10
_HIT_RECOIL_DISTANCE = 8.0
ZOMBIE_ATTACK_DURATION = 0.8
ZOMBIE_ATTACK_HIT_TIME = 0.3
PLAYER_MAX_HP = 3
ZOMBIE_MAX_HP = 5
BAT_DAMAGE = 1
ZOMBIE_ATTACK_DAMAGE = 1
ZOMBIE_APPEARANCES = ("classic", "maintenance", "resident")
HEAVY_ZOMBIE_APPEARANCE = "heavy"
HEAVY_ZOMBIE_HP = 18
HEAVY_ZOMBIE_SPEED = 54.0
HEAVY_ZOMBIE_ATTACK_DURATION = 1.15
HEAVY_ZOMBIE_ATTACK_HIT_TIME = 0.6
_EPSILON = 1e-12
_TIME_STEP = 0.001
_MAX_UPDATE_DT = 10.0
_ZOMBIE_SIGHT_RANGE = 230.0
_ZOMBIE_NEAR_DETECTION_RANGE = 32.0
_PATROL_SPEED = 45.0
_SEARCH_DURATION = 3.0
_SEARCH_TURN_SPEED = 1.5
_FOOTSTEP_SPACING = 36.0
_SNEAK_NOISE_RANGE = 45.0
_WALK_NOISE_RANGE = 90.0
_SPRINT_NOISE_RANGE = 290.0
_ATTACK_NOISE_RANGE = 440.0
_PUNCH_NOISE_RANGE = 135.0


def _health_ratio(hp, max_hp):
    return max(0.0, min(1.0, hp / max_hp))


@dataclass
class ZombieAttack:
    angle: float
    facing: str
    elapsed: float = 0.0
    _hit_done: bool = False
    hit_time: float = field(default=ZOMBIE_ATTACK_HIT_TIME, kw_only=True)
    duration: float = field(default=ZOMBIE_ATTACK_DURATION, kw_only=True)


@dataclass
class Zombie(Player):
    hp: int | None = None
    stun_remaining: float = 0.0
    stun_duration: float = field(default=STUN_DURATION, init=False)
    attack: ZombieAttack | None = None
    recoil_angle: float | None = None
    recoil_offset: tuple[float, float] = field(default=(0.0, 0.0), init=False)
    state: str = "idle"
    target: tuple[float, float] | None = None
    search_remaining: float = 0.0
    heard_at: tuple[float, float] | None = None
    investigation_route: list[tuple[float, float]] | None = None
    appearance: str = "classic"
    patrol_points: tuple[tuple[float, float], tuple[float, float]] | None = None
    patrol_index: int = field(default=1, init=False)
    patrol_route: list[tuple[float, float]] | None = field(default=None, init=False)

    def __post_init__(self):
        if self.hp is None:
            self.hp = self.max_hp

    @property
    def max_hp(self):
        return HEAVY_ZOMBIE_HP if self.appearance == HEAVY_ZOMBIE_APPEARANCE else ZOMBIE_MAX_HP

    @property
    def health_percent(self):
        return round(100 * _health_ratio(self.hp, self.max_hp))

    @property
    def alive(self):
        return self.hp > 0

    @property
    def move_speed(self):
        return HEAVY_ZOMBIE_SPEED if self.appearance == HEAVY_ZOMBIE_APPEARANCE else WALK_SPEED


@dataclass
class Attack:
    angle: float
    facing: str
    elapsed: float = 0.0
    _hit_done: bool = False
    landed: bool = False
    stationary_front_right: bool = False
    stationary_swing: bool = field(default=False, kw_only=True)
    unarmed: bool = field(default=False, kw_only=True)
    hit_targets: tuple[Zombie, ...] = field(default=(), init=False)
    primary_target: Zombie | None = field(default=None, init=False)

    @property
    def heavy_impact(self) -> bool:
        return len(self.hit_targets) > 1 or any(
            not zombie.alive or zombie.appearance == HEAVY_ZOMBIE_APPEARANCE for zombie in self.hit_targets)

    @property
    def uses_stationary_swing(self) -> bool:
        return self.stationary_swing or self.stationary_front_right

    @property
    def hit_time(self) -> float:
        if self.unarmed:
            return _PUNCH_HIT_TIME
        return _STATIONARY_SWING_HIT_TIME if self.uses_stationary_swing else ATTACK_HIT_TIME

    @property
    def duration(self) -> float:
        if self.unarmed:
            return _PUNCH_DURATION
        return _STATIONARY_SWING_DURATION if self.uses_stationary_swing else ATTACK_DURATION


class CombatWorld:
    clear_on_zombie_death = True
    player_max_hp = PLAYER_MAX_HP
    bat_max_uses = None
    armed_attack_reach = ATTACK_RANGE
    armed_attack_noise = _ATTACK_NOISE_RANGE
    sprint_speed = SPRINT_SPEED
    zombie_sight_half_angle = math.pi
    world_size = (WORLD_WIDTH, WORLD_HEIGHT)

    def __init__(self):
        self.reset()

    def reset(self):
        self.player = Player()
        self.walls = [Wall(400, 330, 220, 60)]
        self.zombies = [Zombie(600.0, 100.0)]
        self.player_hp = self.player_max_hp
        self.stamina = MAX_STAMINA
        self._sprint_exhausted = False
        self._footstep_distance = 0.0
        self._sneak_step_distance = 0.0
        self.sprint_step = None
        self.sprinting = False
        self.sneaking = False
        self.player_invulnerable_remaining = 0.0
        self.attack = None
        self.bat_uses_left = self.bat_max_uses
        self.fatal_zombie_strike: tuple[Zombie, ZombieAttack] | None = None
        self.result = "playing"

    @property
    def zombie(self):
        """Primary enemy for the single-zombie combat practice."""
        return self.zombies[0]

    @property
    def player_health_ratio(self):
        return _health_ratio(self.player_hp, self.player_max_hp)

    @property
    def player_health_percent(self):
        return round(100 * self.player_health_ratio)

    @property
    def unarmed(self):
        return self.bat_uses_left == 0

    def start_attack(self, facing="front_right", *, stationary_front_right=False, stationary_swing=False):
        self._resolve_result()
        if self.attack is not None or self.result != "playing" or self.player_hp <= 0:
            return False
        unarmed = self.unarmed
        full_swing = not unarmed and bool(stationary_swing)
        self.attack = Attack(
            self.player.aim_angle, facing, stationary_swing=full_swing, unarmed=unarmed,
            stationary_front_right=(not unarmed and facing == "front_right"
                                    and (full_swing or bool(stationary_front_right))),
        )
        self._emit_noise(_PUNCH_NOISE_RANGE if unarmed else self.armed_attack_noise)
        return True

    def _resolve_result(self):
        if self.player_hp <= 0:
            self.result = "defeated"
            self.attack = None
        elif self.clear_on_zombie_death and not any(zombie.alive for zombie in self.zombies):
            self.result = "cleared"
        if self.result != "playing":
            for zombie in self.zombies:
                zombie.attack = None

    def _strike_targets(self, angle, *, reach=ATTACK_RANGE, half_angle=ATTACK_HALF_ANGLE):
        for zombie in self.zombies:
            if not zombie.alive:
                continue
            dx, dy = zombie.x - self.player.x, zombie.y - self.player.y
            distance = math.hypot(dx, dy)
            if distance > reach + _EPSILON:
                continue
            if distance > _EPSILON and abs(math.remainder(
                    math.atan2(dy, dx) - angle, math.tau)) > half_angle + _EPSILON:
                continue
            if self._player_line_clear(zombie):
                yield zombie

    def _primary_strike_target(self, hits, angle):
        primary = None
        closest_angle = closest_distance = math.inf
        for zombie in hits:
            dx, dy = zombie.x - self.player.x, zombie.y - self.player.y
            distance = math.hypot(dx, dy)
            offset = 0.0 if distance <= _EPSILON else abs(math.remainder(math.atan2(dy, dx) - angle, math.tau))
            if (offset < closest_angle - _EPSILON
                    or (abs(offset - closest_angle) <= _EPSILON and distance < closest_distance)):
                primary, closest_angle, closest_distance = zombie, offset, distance
        return primary

    def _player_line_clear(self, zombie):
        player = (self.player.x, self.player.y)
        origin = (zombie.x, zombie.y)
        return not any(wall_blocks(origin, player, wall) for wall in self.walls)

    def _emit_noise(self, radius, position=None):
        if position is None:
            position = (self.player.x, self.player.y)
        for zombie in self.zombies:
            if zombie.alive and math.dist(position, (zombie.x, zombie.y)) <= radius + _EPSILON:
                zombie.heard_at = position

    def _perceive_player(self, zombie):
        position = (self.player.x, self.player.y)
        dx, dy = self.player.x - zombie.x, self.player.y - zombie.y
        distance = math.hypot(dx, dy)
        if (distance <= _ZOMBIE_SIGHT_RANGE + _EPSILON
                and (zombie.state == "chase" or distance <= _ZOMBIE_NEAR_DETECTION_RANGE + _EPSILON
                     or abs(math.remainder(math.atan2(dy, dx) - zombie.aim_angle, math.tau))
                     <= self.zombie_sight_half_angle + _EPSILON)
                and self._player_line_clear(zombie)):
            zombie.state = "chase"
            zombie.target = position
            zombie.search_remaining = 0.0
            zombie.investigation_route = None
        elif zombie.heard_at is not None or zombie.state == "chase":
            target = zombie.heard_at if zombie.heard_at is not None else zombie.target
            if zombie.state != "investigate" or zombie.target != target:
                zombie.investigation_route = None
            zombie.state = "investigate"
            zombie.target = target
            zombie.search_remaining = 0.0
        zombie.heard_at = None

    def _move_zombie_toward(self, zombie, target, dt, *, stop_distance=0.0, speed=WALK_SPEED):
        speed = min(speed, zombie.move_speed)
        dx, dy = target[0] - zombie.x, target[1] - zombie.y
        distance = math.hypot(dx, dy)
        if distance > stop_distance + _EPSILON:
            zombie.aim_angle = math.atan2(dy, dx)
            travel_time = min(dt, (distance - stop_distance) / speed)
            move_player(zombie, dx, dy, travel_time * (speed / WALK_SPEED), self.walls,
                        world_size=self.world_size)
            return travel_time
        return 0.0

    def _follow_zombie_route(self, zombie, route, dt, *, speed=WALK_SPEED):
        while route and dt > _EPSILON:
            waypoint = route[0]
            dt -= self._move_zombie_toward(zombie, waypoint, dt, speed=speed)
            if math.dist((zombie.x, zombie.y), waypoint) > 1e-7:
                break
            route.pop(0)
        return dt

    def _patrol(self, zombie, dt):
        while dt > _EPSILON:
            if zombie.patrol_route is None:
                destination = zombie.patrol_points[zombie.patrol_index]
                zombie.patrol_route = find_route((zombie.x, zombie.y), destination,
                                                 self.walls, self.world_size)
            route = zombie.patrol_route
            if not route:
                return
            dt = self._follow_zombie_route(zombie, route, dt, speed=_PATROL_SPEED)
            if route:
                return
            zombie.patrol_index = 1 - zombie.patrol_index
            zombie.patrol_route = None

    def _investigate_and_search(self, zombie, dt):
        if zombie.state == "investigate":
            if zombie.investigation_route is None:
                zombie.investigation_route = find_route((zombie.x, zombie.y), zombie.target,
                                                         self.walls, self.world_size)
            route = zombie.investigation_route
            dt = self._follow_zombie_route(zombie, route, dt)
            if route:
                return
            zombie.state = "search"
            zombie.search_remaining = _SEARCH_DURATION
        if zombie.state == "search":
            duration = min(dt, zombie.search_remaining)
            zombie.aim_angle = math.remainder(zombie.aim_angle + duration * _SEARCH_TURN_SPEED, math.tau)
            zombie.search_remaining -= duration
            if zombie.search_remaining <= _EPSILON:
                zombie.search_remaining = 0.0
                zombie.target = None
                zombie.state = "patrol" if zombie.patrol_points else "idle"
                zombie.patrol_route = None

    def _zombie_target_in_strike(self, zombie, angle):
        dx, dy = self.player.x - zombie.x, self.player.y - zombie.y
        distance = math.hypot(dx, dy)
        if distance > 2 * PLAYER_RADIUS + _EPSILON:
            return False
        if distance > _EPSILON and abs(math.remainder(
                math.atan2(dy, dx) - angle, math.tau)) > math.radians(50) + _EPSILON:
            return False
        return self._player_line_clear(zombie)

    def _start_zombie_attack(self, zombie):
        angle = math.atan2(self.player.y - zombie.y, self.player.x - zombie.x)
        if not self._zombie_target_in_strike(zombie, angle):
            return False
        zombie.aim_angle = angle
        facing = select_facing(angle)
        if zombie.appearance == HEAVY_ZOMBIE_APPEARANCE:
            zombie.attack = ZombieAttack(angle, facing, hit_time=HEAVY_ZOMBIE_ATTACK_HIT_TIME,
                                         duration=HEAVY_ZOMBIE_ATTACK_DURATION)
        else:
            zombie.attack = ZombieAttack(angle, facing)
        return True

    def _update_zombie(self, zombie, dt):
        if dt <= _EPSILON:
            return
        if zombie.attack is None and zombie.state != "chase":
            if zombie.state == "patrol":
                self._patrol(zombie, dt)
            else:
                self._investigate_and_search(zombie, dt)
            return
        if zombie.attack is None and not self._start_zombie_attack(zombie):
            travel_time = self._move_zombie_toward(zombie, zombie.target, dt, stop_distance=2 * PLAYER_RADIUS)
            if not self._start_zombie_attack(zombie):
                return
            dt -= travel_time
            if dt <= _EPSILON:
                return
        attack = zombie.attack
        hit_time, duration = attack.hit_time, attack.duration
        end = attack.elapsed + dt
        for boundary in (hit_time, duration):
            if abs(end - boundary) <= _EPSILON:
                end = boundary
        if not attack._hit_done and end >= hit_time:
            attack._hit_done = True
            if self.player_invulnerable_remaining == 0 and self._zombie_target_in_strike(zombie, attack.angle):
                self.player_hp = max(0, self.player_hp - ZOMBIE_ATTACK_DAMAGE)
                self.player_invulnerable_remaining = 1.0
                if self.player_hp == 0:
                    self.fatal_zombie_strike = zombie, attack
        attack.elapsed = min(end, duration)
        if attack.elapsed >= duration:
            zombie.attack = None

    def _advance_player_attack(self, dt):
        attack = self.attack
        if attack is None:
            return ()
        hit_time, duration = attack.hit_time, attack.duration
        end = attack.elapsed + dt
        for boundary in (hit_time, duration):
            if abs(end - boundary) <= _EPSILON:
                end = boundary
        hits = ()
        if not attack._hit_done and end >= hit_time:
            attack._hit_done = True
            if attack.unarmed:
                targets = self._strike_targets(attack.angle, reach=_PUNCH_RANGE, half_angle=_PUNCH_HALF_ANGLE)
                primary = self._primary_strike_target(targets, attack.angle)
                hits = (primary,) if primary is not None else ()
            else:
                object_hit = self._on_attack_impact(attack.angle)
                hits = tuple(self._strike_targets(attack.angle, reach=self.armed_attack_reach))
                primary = self._primary_strike_target(hits, attack.angle)
                if self.bat_uses_left and (object_hit or hits):
                    self.bat_uses_left -= 1
            attack.hit_targets = hits
            attack.primary_target = primary
            attack.landed = bool(hits)
            for hit in hits:
                hit.hp = max(0, hit.hp - BAT_DAMAGE)
                if attack.unarmed:
                    hit.stun_duration = _PUNCH_STUN_DURATION
                else:
                    hit.stun_duration = STUN_DURATION if hit is primary else SECONDARY_STUN_DURATION
                hit.stun_remaining = hit.stun_duration
                hit.attack = None
                if hit.alive and not attack.unarmed:
                    dx = hit.x - self.player.x
                    dy = hit.y - self.player.y
                    hit.recoil_angle = math.atan2(dy, dx) if dx or dy else attack.angle
                else:
                    hit.recoil_angle = None
        self._resolve_result()
        attack.elapsed = min(duration, end)
        if attack.elapsed >= duration:
            self.attack = None
        return hits

    def _on_attack_impact(self, angle):
        """Return whether the bat reached a mode-specific object at the contact frame."""
        return False

    def update(self, dt, axis_x=0.0, axis_y=0.0, *, facing_hint=None, sprint=False, sneak=False):
        self.player.moved = False
        for zombie in self.zombies:
            zombie.moved = False
            zombie.recoil_offset = (0.0, 0.0)
        self.sprint_step = None
        self.sprinting = False
        self.sneaking = False
        if not isinstance(dt, (int, float)) or not math.isfinite(dt) or dt <= 0:
            return
        player_origin = (self.player.x, self.player.y)
        zombie_origins = [(zombie.x, zombie.y) for zombie in self.zombies]
        facing = select_facing(self.player.aim_angle, facing_hint)
        backstep = is_backstep(facing, axis_x, axis_y)
        walk_speed = BACKSTEP_SPEED if backstep else WALK_SPEED
        walk_scale = (SNEAK_SPEED if sneak else walk_speed) / WALK_SPEED
        wants_sprint = sprint and not sneak and not backstep and bool(axis_x or axis_y)
        remaining = min(dt, _MAX_UPDATE_DT)
        # 준비 중 추격/접촉도 진행하며 명중 tick에서는 피격을 먼저 처리한다.
        while remaining > _EPSILON:
            tick = min(remaining, _TIME_STEP)
            # End ticks at combat events so partial external frames lose no time.
            player_attack = self.attack
            attacks = (player_attack, *(zombie.attack for zombie in self.zombies if zombie.attack is not None))
            for attack in attacks:
                if attack is not None:
                    for boundary in (attack.hit_time, attack.duration):
                        until = boundary - attack.elapsed
                        if until > _EPSILON:
                            tick = min(tick, until)
            for timer in (self.player_invulnerable_remaining,
                          *(zombie.stun_remaining for zombie in self.zombies if zombie.alive)):
                if timer > _EPSILON:
                    tick = min(tick, timer)
            if self._sprint_exhausted:
                until_recovered = (_SPRINT_RECOVERY_THRESHOLD - self.stamina) / _STAMINA_RECOVERY
                if until_recovered > _EPSILON:
                    tick = min(tick, until_recovered)
            elif wants_sprint and player_attack is None:
                tick = min(tick, self.stamina / _SPRINT_DRAIN)
            self._update_tick(tick, axis_x, axis_y, walk_scale, wants_sprint, sneak)
            remaining -= tick
            if self.result != "playing" and self.attack is None:
                break
        self.player.moved = (self.player.x, self.player.y) != player_origin
        self.sneaking = bool(sneak and self.player.moved)
        for zombie, origin in zip(self.zombies, zombie_origins):
            zombie.moved = (zombie.x, zombie.y) != origin

    def _advance_footsteps(self, distance, sprinting, sneak):
        distance += self._sneak_step_distance if sneak else self._footstep_distance
        stepped = distance >= _FOOTSTEP_SPACING - 1e-8
        if stepped:
            distance = max(0.0, distance - _FOOTSTEP_SPACING)
        if sneak:
            self._sneak_step_distance = distance
        else:
            self._footstep_distance = distance
        if stepped:
            radius = _SPRINT_NOISE_RANGE if sprinting else _WALK_NOISE_RANGE
            self._emit_noise(self._footstep_noise_radius(_SNEAK_NOISE_RANGE if sneak else radius))
            if sprinting:
                self.sprint_step = (self.player.x, self.player.y)

    def _footstep_noise_radius(self, radius):
        return radius

    def _move_player_and_update_stamina(self, dt, axis_x, axis_y, walk_scale, wants_sprint, sneak):
        sprinting = wants_sprint and not self._sprint_exhausted and self.attack is None
        if self.attack is None:
            origin = (self.player.x, self.player.y)
            scale = self.sprint_speed / WALK_SPEED if sprinting else walk_scale
            move_player(self.player, axis_x, axis_y, dt * scale, self.walls, world_size=self.world_size,
                        on_collision=self._on_sprint_collision if sprinting else None)
            if self.player.moved:
                self._advance_footsteps(math.dist(origin, (self.player.x, self.player.y)), sprinting, sneak)
        self.sprinting = sprinting and self.player.moved
        if self.sprinting:
            self.stamina = max(0.0, self.stamina - _SPRINT_DRAIN * dt)
            if self.stamina <= _STAMINA_EPSILON:
                self.stamina = 0.0
                self._sprint_exhausted = True
            return
        self.stamina = min(MAX_STAMINA, self.stamina + _STAMINA_RECOVERY * dt)
        if self._sprint_exhausted and self.stamina >= _SPRINT_RECOVERY_THRESHOLD - _STAMINA_EPSILON:
            self.stamina = max(self.stamina, _SPRINT_RECOVERY_THRESHOLD)
            self._sprint_exhausted = False

    def _on_sprint_collision(self, wall):
        """Handle the obstacle that actually clipped the player's sprint."""

    def _advance_world_objects(self, dt):
        """Advance mode-specific objects before zombies react to their sounds."""

    def _update_tick(self, dt, axis_x, axis_y, walk_scale, wants_sprint, sneak):
        self._resolve_result()
        if self.result != "playing":
            # 처치한 공격의 회복만 끝까지 진행하고 새 입력/이동은 중단한다.
            if self.result == "cleared" and self.attack is not None:
                duration = self.attack.duration
                self.attack.elapsed = min(duration, self.attack.elapsed + dt)
                if self.attack.elapsed >= duration - _EPSILON:
                    self.attack = None
            return
        immunity = self.player_invulnerable_remaining - dt
        self.player_invulnerable_remaining = immunity if immunity > _EPSILON else 0.0
        self._move_player_and_update_stamina(dt, axis_x, axis_y, walk_scale, wants_sprint, sneak)
        self._advance_world_objects(dt)
        for zombie in self.zombies:
            if zombie.alive:
                self._perceive_player(zombie)
        hits = self._advance_player_attack(dt)
        for zombie in self.zombies:
            if self.result != "playing":
                break
            if zombie.alive and (not hits or not any(zombie is hit for hit in hits)):
                self._advance_zombie(zombie, dt)
                if self.player_hp <= 0:
                    self._resolve_result()

    def _advance_zombie(self, zombie, dt):
        previous_stun = zombie.stun_remaining
        if previous_stun > 0:
            zombie.attack = None
        if zombie.recoil_angle is not None:
            recoil_left = previous_stun - (zombie.stun_duration - _HIT_RECOIL_DURATION)
            recoil_dt = min(dt, max(0.0, recoil_left))
            angle = zombie.recoil_angle
            x, y = zombie.x, zombie.y
            recoil_speed = min(zombie.move_speed, _HIT_RECOIL_DISTANCE / _HIT_RECOIL_DURATION)
            move_player(zombie, math.cos(angle), math.sin(angle),
                        recoil_dt * recoil_speed / WALK_SPEED,
                        self.walls, world_size=self.world_size)
            dx, dy = zombie.recoil_offset
            zombie.recoil_offset = (dx + (zombie.x - x), dy + (zombie.y - y))
            if recoil_left - dt <= _EPSILON:
                zombie.recoil_angle = None
        remaining = previous_stun - dt
        zombie.stun_remaining = remaining if remaining > _EPSILON else 0.0
        if zombie.stun_remaining == 0:
            self._update_zombie(zombie, max(0.0, dt - previous_stun))
