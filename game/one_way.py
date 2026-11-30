"""Shelter delivery and truck return through the service alleys."""
from dataclasses import replace
import math

if __package__:
    from .combat import HEAVY_ZOMBIE_APPEARANCE, Zombie
    from .core import wall_blocks
    from .delivery import DeliveryWorld, GATE_CLOSE_NOISE_RANGE, INTERACTION_RANGE
    from .one_way_layout import (FORK_PATROLS, HEAVY_PATROL, ONE_WAY_CONTRACT, PRY_GATE, PRY_POSITION,
                                 RETURN_CLOSE_POSITION, RETURN_CONNECTOR, RETURN_CROSSING_PATROL,
                                 RETURN_CROSSING_ZOMBIE_POSITION, RETURN_PATROLS, RETURN_POWER_POSITION,
                                 RETURN_SERVICE_GATE, RETURN_SERVICE_POSITION,
                                 SHELTER_LISTEN_POINT, TIMED_SHUTTER, WAREHOUSE_GENERATOR_POSITION,
                                 WAREHOUSE_SURFACES, WAREHOUSE_WATCH_POSITION, WARNING_START)
else:
    from combat import HEAVY_ZOMBIE_APPEARANCE, Zombie
    from core import wall_blocks
    from delivery import DeliveryWorld, GATE_CLOSE_NOISE_RANGE, INTERACTION_RANGE
    from one_way_layout import (FORK_PATROLS, HEAVY_PATROL, ONE_WAY_CONTRACT, PRY_GATE, PRY_POSITION,
                                RETURN_CLOSE_POSITION, RETURN_CONNECTOR, RETURN_CROSSING_PATROL,
                                RETURN_CROSSING_ZOMBIE_POSITION, RETURN_PATROLS, RETURN_POWER_POSITION,
                                RETURN_SERVICE_GATE, RETURN_SERVICE_POSITION,
                                SHELTER_LISTEN_POINT, TIMED_SHUTTER, WAREHOUSE_GENERATOR_POSITION,
                                WAREHOUSE_SURFACES, WAREHOUSE_WATCH_POSITION, WARNING_START)


SHUTTER_WARNING_SECONDS = 8.0
SHUTTER_TRIGGER_RANGE = 90.0
CROWBAR_REACH = 54.0
CROWBAR_SWING_NOISE = 270.0
SHUTTER_CLOSE_NOISE = 190.0
PRY_GATE_NOISE = 230.0
GENERATOR_OFF_SECONDS = 6.0
GENERATOR_RUNNING_SECONDS = 4.0
GENERATOR_WARNING_SECONDS = 1.2
GENERATOR_BLINK_INTERVAL = 0.2
GENERATOR_MASK_RADIUS = 170.0
GENERATOR_FOOTSTEP_FACTOR = 0.35
_ZOMBIE_HEARING_MULTIPLIER = 1.10
_SURFACE_FOOTSTEP_FACTORS = {"metal": 1.5, "dirt": 0.5}


class OneWayWorld(DeliveryWorld):
    one_way = True
    contract = ONE_WAY_CONTRACT
    pry_position = PRY_POSITION
    return_service_position = RETURN_SERVICE_POSITION
    return_power_position = RETURN_POWER_POSITION
    return_close_position = RETURN_CLOSE_POSITION
    return_route = RETURN_CONNECTOR
    shelter_listen_point = SHELTER_LISTEN_POINT
    generator_position = WAREHOUSE_GENERATOR_POSITION
    warehouse_surfaces = WAREHOUSE_SURFACES

    @property
    def available_contracts(self):
        return (self.contract,)

    def select_contract(self, index):
        return index == 0 and self.select_playable_contract(self.contract.number)

    def select_playable_contract(self, number):
        if number != self.contract.number:
            return False
        self.reset()
        return True

    def reset(self):
        super().reset()
        self._return_crossing_zombie = next(
            zombie for zombie in self.zombies if (zombie.x, zombie.y) == RETURN_CROSSING_ZOMBIE_POSITION
        )
        for zombie in self.zombies:
            if (zombie.x, zombie.y) == WAREHOUSE_WATCH_POSITION:
                zombie.aim_angle = -math.pi / 2
                break
        self.has_crowbar = False
        self.crowbar_equipped = False
        self.pry_gate = replace(PRY_GATE)
        self.return_service_gate = replace(RETURN_SERVICE_GATE)
        self.return_service_powered = False
        self.walls.extend((self.pry_gate, self.return_service_gate))
        self.timed_shutter = replace(TIMED_SHUTTER)
        self.timed_shutter_position = (
            self.timed_shutter.x + self.timed_shutter.width / 2,
            self.timed_shutter.y + self.timed_shutter.depth / 2,
        )
        self.shutter_status = "waiting"
        self.shutter_seconds_remaining = 0.0
        self.route_sound = ()
        self._fork_patrols = []
        for initial_route, _ in FORK_PATROLS:
            (x, y), (next_x, next_y) = initial_route
            zombie = Zombie(x, y, aim_angle=math.atan2(next_y - y, next_x - x),
                            state="patrol", patrol_points=initial_route, appearance="maintenance")
            self.zombies.append(zombie)
            self._fork_patrols.append(zombie)
        if HEAVY_PATROL:
            (x, y), (next_x, next_y) = HEAVY_PATROL[:2]
            self.zombies.append(Zombie(x, y, aim_angle=math.atan2(next_y - y, next_x - x),
                                       state="patrol", patrol_points=HEAVY_PATROL,
                                       appearance=HEAVY_ZOMBIE_APPEARANCE))

    @property
    def weapon_name(self):
        return "쇠지렛대" if self.crowbar_equipped else "나무 배트"

    @property
    def _generator_phase(self):
        if not self.district_gimmicks_active:
            return None
        cycle = GENERATOR_OFF_SECONDS + GENERATOR_RUNNING_SECONDS
        # Simulation ticks accumulate floating-point error at the switch points.
        return (self.elapsed_play_time + 1e-9) % cycle

    @property
    def generator_running(self):
        phase = self._generator_phase
        return phase is not None and phase >= GENERATOR_OFF_SECONDS

    @property
    def generator_signal(self):
        phase = self._generator_phase
        if phase is None:
            return "idle"
        if phase >= GENERATOR_OFF_SECONDS:
            return "running"
        warning_elapsed = phase - (GENERATOR_OFF_SECONDS - GENERATOR_WARNING_SECONDS)
        if warning_elapsed < 0:
            return "idle"
        pulse = int(warning_elapsed / GENERATOR_BLINK_INTERVAL)
        return "warning_on" if pulse % 2 == 0 else "warning_off"

    def footstep_surface(self, point):
        x, y = point
        for surface, (left, bottom, right, top) in self.warehouse_surfaces:
            if left <= x < right and bottom <= y < top:
                return surface
        return "normal"

    def _emit_noise(self, radius, position=None):
        super()._emit_noise(radius * _ZOMBIE_HEARING_MULTIPLIER, position)

    def _footstep_noise_radius(self, radius):
        point = (self.player.x, self.player.y)
        radius *= _SURFACE_FOOTSTEP_FACTORS.get(self.footstep_surface(point), 1.0)
        if self.generator_running and math.dist(point, self.generator_position) <= GENERATOR_MASK_RADIUS:
            return radius * GENERATOR_FOOTSTEP_FACTOR
        return radius

    @property
    def armed_attack_reach(self):
        return CROWBAR_REACH if self.crowbar_equipped else super().armed_attack_reach

    @property
    def armed_attack_noise(self):
        return CROWBAR_SWING_NOISE if self.crowbar_equipped else super().armed_attack_noise

    def _can_change_weapons(self):
        return (self.attack is None and self.result == "playing"
                and self.player_hp > 0 and not self.route_sequence_active)

    @property
    def nearby_weapon(self):
        if self.weapon_pickup is not None and self._can_change_weapons() and self._near(self.weapon_pickup):
            return self.weapon_pickup

    def pick_up_weapon(self):
        if self.nearby_weapon is None:
            return False
        self.weapon_pickup = None
        self.has_crowbar = True
        self.crowbar_equipped = True
        return True

    def can_swap_weapon(self):
        return self.has_crowbar and self._can_change_weapons()

    def swap_weapon(self):
        if not self.can_swap_weapon():
            return False
        self.crowbar_equipped = not self.crowbar_equipped
        return True

    def _near(self, position, *, ignore_wall=None):
        origin = (self.player.x, self.player.y)
        return (math.dist(origin, position) <= INTERACTION_RANGE
                and not any(wall is not ignore_wall and wall_blocks(origin, position, wall)
                            for wall in self.walls))

    def _available_interaction(self):
        action = super()._available_interaction()
        if action is not None or not self.district_gimmicks_active or self.player_hp <= 0:
            return action
        if (self.crowbar_equipped and self.pry_gate is not None
                and self._can_change_weapons() and self._near(self.pry_position, ignore_wall=self.pry_gate)):
            return ("pry_gate", self.pry_position)
        if self.parcel == "carrying" and not self.return_service_powered and self._near(self.return_power_position):
            return ("service_power", self.return_power_position)
        if (self.returning and self.return_service_powered and self.return_service_gate is None
                and self.player.x < RETURN_SERVICE_GATE.x and self._near(self.return_close_position)
                and self._passage_clear(RETURN_SERVICE_GATE)):
            return ("close_service_gate", self.return_close_position)
        return None

    def interact(self):
        interaction = self._available_interaction()
        action = interaction[0] if interaction is not None else None
        if action == "service_power":
            self.return_service_powered = True
            return True
        if action == "close_service_gate":
            self.return_service_gate = replace(RETURN_SERVICE_GATE)
            self.walls.append(self.return_service_gate)
            self._clear_zombie_routes()
            self._emit_noise(GATE_CLOSE_NOISE_RANGE, self.return_service_position)
            self.route_sound += (("return_gate_close", self.return_service_position),)
            return True
        if action == "pry_gate":
            self.walls.remove(self.pry_gate)
            self.pry_gate = None
            self._clear_zombie_routes()
            self._emit_noise(PRY_GATE_NOISE, self.pry_position)
            self.route_sound += (("pry_open", self.pry_position),)
            return True
        completed = super().interact()
        if completed and action == "deliver" and self.returning:
            self.walls.remove(self.return_service_gate)
            self.return_service_gate = None
            self._clear_zombie_routes()
            self._redirect_fork_patrols(RETURN_PATROLS)
            self._redirect_patrol(self._return_crossing_zombie, RETURN_CROSSING_PATROL)
            self.route_sound += (("return_gate_open", self.return_service_position),)
        return completed

    def update(self, dt, axis_x=0.0, axis_y=0.0, *, facing_hint=None, sprint=False, sneak=False):
        self.route_sound = ()
        super().update(dt, axis_x, axis_y, facing_hint=facing_hint, sprint=sprint, sneak=sneak)

    def _advance_world_objects(self, dt):
        super()._advance_world_objects(dt)
        if not self.district_gimmicks_active or self.shutter_status == "closed":
            return
        if self.shutter_status == "waiting":
            if self.parcel == "carrying" and math.dist((self.player.x, self.player.y), WARNING_START) <= SHUTTER_TRIGGER_RANGE:
                self.shutter_status = "warning"
                self.shutter_seconds_remaining = SHUTTER_WARNING_SECONDS
                self.route_sound += (("shutter_warning", self.timed_shutter_position),)
                self._redirect_fork_patrols(road for _, road in FORK_PATROLS)
            return
        self.shutter_seconds_remaining = max(0.0, self.shutter_seconds_remaining - dt)
        if self.shutter_seconds_remaining > 1e-9:
            return
        if not self._passage_clear(self.timed_shutter):
            self.shutter_status = "blocked"
            return
        self.shutter_status = "closed"
        self.walls.append(self.timed_shutter)
        self._clear_zombie_routes()
        self._emit_noise(SHUTTER_CLOSE_NOISE, self.timed_shutter_position)
        self.route_sound += (("shutter_close", self.timed_shutter_position),)

    def _redirect_fork_patrols(self, routes):
        for zombie, route in zip(self._fork_patrols, routes, strict=True):
            self._redirect_patrol(zombie, route)

    @staticmethod
    def _redirect_patrol(zombie, route):
        if not zombie.alive:
            return
        zombie.patrol_points = route
        zombie.patrol_index = 0
        zombie.patrol_route = None
        if zombie.state in ("patrol", "idle") and zombie.heard_at is None:
            # Move idle patrols first without replacing an active chase or sound target.
            zombie.heard_at = route[0]
