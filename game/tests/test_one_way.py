import math
import unittest

from game.combat import ATTACK_RANGE, HEAVY_ZOMBIE_APPEARANCE, Zombie
from game.core import WALK_SPEED, Wall, wall_blocks
from game.one_way import (CROWBAR_REACH, GENERATOR_MASK_RADIUS, GENERATOR_OFF_SECONDS, GENERATOR_RUNNING_SECONDS,
                          SHUTTER_WARNING_SECONDS, OneWayWorld)
from game.one_way_layout import (DETOUR_ROUTE, FORK_PATROLS, MAIN_ROUTE, PRY_ROUTE, RETURN_CROSSING_PATROL,
                                 RETURN_CROSSING_ZOMBIE_POSITION, RETURN_PATROLS, RETURN_ROUTE,
                                 WAREHOUSE_DIRT_PATH, WAREHOUSE_METAL_PATH, WARNING_START)
from game.zombie_navigation import can_walk_direct


class OneWayTests(unittest.TestCase):
    def setUp(self):
        self.world = OneWayWorld()

    def hold(self, seconds, *, held=True, pressed=True, moving=False, damaged=False):
        return self.world.update_interaction(
            seconds, held=held, pressed=pressed, moving=moving, damaged=damaged,
        )

    def move_to(self, point):
        self.world.player.x, self.world.player.y = point

    def receive_parcel(self):
        world = self.world
        self.assertTrue(world.skip_route_sequence())
        self.move_to(world.pickup)
        self.assertTrue(self.hold(0.50))

    def walk_route(self, points):
        player = self.world.player
        for x, y in points:
            dx, dy = x - player.x, y - player.y
            distance = math.hypot(dx, dy)
            if distance:
                player.aim_angle = math.atan2(dy, dx)
                duration = distance / WALK_SPEED
                ticks = math.ceil(duration)
                for _ in range(ticks):
                    self.world.update(duration / ticks, dx, dy)
            self.assertAlmostEqual(player.x, x, places=4)
            self.assertAlmostEqual(player.y, y, places=4)

    def test_shelter_delivery_unlocks_shortcut_then_boarding_and_departure_complete_run(self):
        world = self.world
        self.assertEqual(len(world.available_contracts), 1)
        self.assertEqual(len(world.contract.stops), 1)
        self.assertEqual(world.mission_phase, "arriving")
        self.assertFalse(self.hold(0.50))
        self.assertEqual(world.contract.truck_door_position, world.contract.return_point)
        self.assertNotEqual(world.contract.return_point, world.pickup)
        gate = world.return_service_gate
        across_gate = ((3830, 1330), (3750, 1330))
        self.assertIn(gate, world.walls)
        self.assertTrue(wall_blocks(*across_gate, gate))
        self.assertFalse(can_walk_direct(*across_gate, world.walls))
        self.assertTrue(world.skip_route_sequence())
        self.walk_route(((world.pickup[0], world.player.y), world.pickup))
        self.assertTrue(self.hold(0.50))
        self.assertEqual(world.mission_phase, "delivering")
        world.zombies.clear()
        self.walk_route(MAIN_ROUTE)
        self.assertFalse(self.hold(0.99))
        self.assertTrue(self.hold(0.01, pressed=False))
        self.assertEqual(world.result, "playing")
        self.assertEqual(world.mission_phase, "returning")
        self.assertEqual(world.next_stop, world.contract.return_point)
        self.assertIsNone(world.return_service_gate)
        self.assertNotIn(gate, world.walls)
        self.assertTrue(can_walk_direct(*across_gate, world.walls))
        self.assertEqual(world.route_sound, (("return_gate_open", world.return_service_position),))
        self.assertFalse(world.can_board_truck())
        self.assertFalse(world.route_sequence_active)
        west_of_gate = RETURN_ROUTE.index((3750, 1330)) + 1
        self.walk_route(RETURN_ROUTE[:west_of_gate])
        self.assertFalse(world.return_service_powered)
        self.assertIsNone(world.interaction_candidate)
        self.assertFalse(self.hold(0.70))
        self.walk_route(RETURN_ROUTE[west_of_gate:])
        self.assertEqual(world.interaction_candidate, "board_truck")
        self.assertFalse(self.hold(0.69))
        self.assertTrue(self.hold(0.01, pressed=False))
        self.assertEqual(world.mission_phase, "boarding")
        self.assertTrue(world.advance_route_sequence(0.5))
        self.assertEqual(world.mission_phase, "departing")
        self.assertEqual(world.result, "playing")
        self.assertFalse(world.advance_route_sequence(1.49))
        self.assertTrue(world.advance_route_sequence(0.01))
        self.assertEqual(world.result, "delivered")
        self.assertEqual(world.mission_phase, "finished")

    def test_prepare_escape_power_requires_carrying_and_a_full_hold(self):
        world = self.world
        self.assertTrue(world.skip_route_sequence())
        self.move_to(world.return_power_position)
        self.assertIsNone(world.interaction_candidate)
        self.move_to(world.pickup)
        self.assertTrue(self.hold(0.50))
        self.move_to((2900, 1580))
        self.assertIsNone(world.interaction_candidate)
        self.walk_route((world.return_power_position,))
        self.assertEqual(world.interaction_candidate, "service_power")
        for cancelled_by in ({"held": False}, {"moving": True}, {"damaged": True}):
            self.assertFalse(self.hold(0.40))
            self.assertFalse(self.hold(0.30, pressed=False, **cancelled_by))
            self.assertFalse(world.return_service_powered)
            self.assertEqual(world.route_sound, ())
        self.assertFalse(self.hold(0.69))
        self.assertTrue(self.hold(0.01, pressed=False))
        self.assertTrue(world.return_service_powered)
        self.assertIsNone(world.interaction_candidate)
        self.assertIn(world.return_service_gate, world.walls)
        world.reset()
        self.assertFalse(world.return_service_powered)
        self.assertIn(world.return_service_gate, world.walls)

    def test_powered_escape_gate_closes_only_from_west_after_occupants_clear(self):
        world = self.world
        self.receive_parcel()
        self.move_to(world.return_close_position)
        self.assertIsNone(world.interaction_candidate)
        self.move_to(world.return_power_position)
        self.assertTrue(self.hold(0.70))
        self.move_to(world.destination)
        self.assertTrue(self.hold(1.00))
        self.assertIsNone(world.return_service_gate)

        x, y = world.return_service_position
        self.move_to((x + 8, y))
        self.assertIsNone(world.interaction_candidate)
        self.move_to((x - 10, y))
        self.assertIsNone(world.interaction_candidate)
        self.move_to(world.return_close_position)
        self.assertEqual(world.interaction_candidate, "close_service_gate")
        world.update(0)
        blocker = Zombie(x, y)
        world.zombies.append(blocker)
        self.assertIsNone(world.interaction_candidate)
        self.assertFalse(self.hold(0.70))
        blocker.x = x + 52
        self.assertFalse(self.hold(0.40))
        blocker.x = x
        self.assertFalse(self.hold(0.30, pressed=False))
        self.assertIsNone(world.return_service_gate)
        self.assertEqual(world.route_sound, ())

        blocker.x = x + 52
        self.assertTrue(world._player_line_clear(blocker))
        self.assertFalse(self.hold(0.69))
        self.assertTrue(self.hold(0.01, pressed=False))
        self.assertIn(world.return_service_gate, world.walls)
        self.assertFalse(world._player_line_clear(blocker))
        self.assertEqual(blocker.heard_at, world.return_service_position)
        self.assertEqual(world.route_sound, (("return_gate_close", world.return_service_position),))
        self.assertIsNone(world.interaction_candidate)
        self.assertTrue(can_walk_direct(world.return_close_position, (2600, 1330), world.walls))

    def test_shutter_waits_for_actors_and_route_still_works(self):
        world = self.world
        self.receive_parcel()
        world.zombies.clear()
        self.move_to(WARNING_START)
        world.update(0.01)
        self.assertEqual(world.shutter_status, "warning")
        self.assertEqual(world.route_sound, (("shutter_warning", world.timed_shutter_position),))
        time_left = world.shutter_seconds_remaining
        world.update(0)
        world.update(float("nan"))
        self.assertEqual(world.shutter_seconds_remaining, time_left)
        self.assertNotIn(world.timed_shutter, world.walls)

        self.move_to(world.timed_shutter_position)
        world.update(SHUTTER_WARNING_SECONDS)
        self.assertEqual(world.shutter_status, "blocked")
        self.assertFalse(world.route_sound)
        self.assertNotIn(world.timed_shutter, world.walls)
        self.move_to(WARNING_START)
        world.update(0.01)
        self.assertEqual(world.shutter_status, "closed")
        self.assertIn(world.timed_shutter, world.walls)
        self.assertEqual(world.route_sound, (("shutter_close", world.timed_shutter_position),))
        self.assertTrue(any(wall_blocks(a, b, world.timed_shutter) for a, b in zip(MAIN_ROUTE, MAIN_ROUTE[1:])))

        self.move_to(world.pickup)
        self.walk_route(DETOUR_ROUTE)
        self.assertTrue(self.hold(1))
        self.assertEqual(world.result, "playing")
        self.walk_route((*reversed(DETOUR_ROUTE[1:]), world.contract.return_point))
        self.assertTrue(self.hold(0.70))
        self.assertTrue(world.skip_route_sequence())
        self.assertEqual(world.result, "delivered")
        world.reset()
        self.assertEqual(world.shutter_status, "waiting")
        self.assertNotIn(world.timed_shutter, world.walls)
        self.assertEqual(world.parcel, "waiting")
        self.assertIn(world.return_service_gate, world.walls)

    def test_delivery_moves_existing_patrols_to_return_lane_without_replacing_pursuit(self):
        world = self.world
        self.receive_parcel()
        zombies = tuple(world.zombies)
        crossing = next(zombie for zombie in zombies if (zombie.x, zombie.y) == RETURN_CROSSING_ZOMBIE_POSITION)
        self.assertIsNone(crossing.patrol_points)
        patrols = {zombie.patrol_points: zombie for zombie in zombies if zombie.patrol_points}
        chaser, listener = (patrols[initial] for initial, _ in FORK_PATROLS)
        chaser.state = "chase"
        chaser.target = world.destination
        pending_noise = (4210, 1850)
        listener.heard_at = pending_noise
        self.move_to(world.destination)
        self.assertTrue(self.hold(1))
        self.assertEqual(tuple(world.zombies), zombies)
        self.assertEqual((chaser.patrol_points, listener.patrol_points), RETURN_PATROLS)
        self.assertEqual((chaser.state, chaser.target), ("chase", world.destination))
        self.assertEqual(listener.heard_at, pending_noise)
        self.assertEqual((crossing.x, crossing.y), RETURN_CROSSING_ZOMBIE_POSITION)
        self.assertEqual(crossing.patrol_points, RETURN_CROSSING_PATROL)
        self.assertEqual(crossing.heard_at, RETURN_CROSSING_PATROL[0])
        self.assertTrue(can_walk_direct(*RETURN_CROSSING_PATROL, world.walls))
        self.assertTrue(all(can_walk_direct(*patrol, world.walls) for patrol in RETURN_PATROLS))

    def test_return_crossing_patrol_notices_straight_walk_and_house_provides_cover(self):
        world = self.world
        self.receive_parcel()
        crossing = next(zombie for zombie in world.zombies if (zombie.x, zombie.y) == RETURN_CROSSING_ZOMBIE_POSITION)
        world.zombies[:] = [crossing]
        self.move_to(world.destination)
        self.assertTrue(self.hold(1))
        for _ in range(15):
            world.update(1)
        self.assertEqual(crossing.state, "patrol")

        self.move_to((3480, 1330))
        self.walk_route(((3030, 1330),))
        self.assertEqual(crossing.state, "chase")

        # The adjacent house breaks the sight line and leaves a walkable bypass.
        cover = ((3430, 1200), (3430, 1035), (3085, 1035), (3085, 1330))
        self.assertTrue(all(can_walk_direct(a, b, world.walls) for a, b in zip(cover, cover[1:])))
        self.assertTrue(any(wall_blocks((3330, 1250), cover[2], wall) for wall in world.walls))

    def test_return_generator_still_masks_steps_and_active_pursuit_blocks_boarding(self):
        world = self.world
        self.receive_parcel()
        self.move_to(world.destination)
        self.assertTrue(self.hold(1))
        self.move_to(world.generator_position)
        world.elapsed_play_time = GENERATOR_OFF_SECONDS
        self.assertTrue(world.generator_running)
        self.assertEqual(world._footstep_noise_radius(100), 35)

        x, y = world.contract.truck_door_position
        self.move_to((x, y))
        chaser = Zombie(x + 60, y, state="chase", target=(x, y))
        world.zombies.append(chaser)
        self.assertTrue(world.return_blocked)
        self.assertFalse(self.hold(0.70))
        world.walls.append(Wall(x + 35, y - 10, 8, 20))
        self.assertFalse(world.return_blocked)
        self.assertTrue(self.hold(0.70))
        self.assertEqual(world.mission_phase, "boarding")

    def test_warning_redirects_patrols_to_main_road_once(self):
        world = self.world
        self.receive_parcel()
        patrols = {zombie.patrol_points: zombie for zombie in world.zombies if zombie.patrol_points}
        self.move_to(WARNING_START)
        world.update(0.01)
        self.assertEqual(world.route_sound, (("shutter_warning", world.timed_shutter_position),))
        for initial, road in FORK_PATROLS:
            zombie = patrols[initial]
            self.assertEqual(zombie.patrol_points, road)
            self.assertEqual((zombie.state, zombie.target), ("investigate", road[0]))
            self.assertLessEqual(math.dist((zombie.x, zombie.y), initial[0]), WALK_SPEED * 0.01 + 1e-7)

        self.move_to(world.pickup)
        world.update(SHUTTER_WARNING_SECONDS - 1)
        self.assertEqual(world.shutter_status, "warning")
        self.assertFalse(world.route_sound)
        for initial, road in FORK_PATROLS:
            zombie = patrols[initial]
            nearest = min(math.dist((zombie.x, zombie.y), point) for point in road)
            self.assertLessEqual(nearest, math.dist(*road) / 2 + 1e-7)
            self.assertIn(zombie.state, ("search", "patrol"))

        world.reset()
        self.assertEqual(world.shutter_status, "waiting")
        routes = {zombie.patrol_points for zombie in world.zombies}
        for initial, road in FORK_PATROLS:
            self.assertIn(initial, routes)
            self.assertNotIn(road, routes)

    def test_warning_preserves_active_chase_and_other_sound(self):
        world = self.world
        self.receive_parcel()
        patrols = {zombie.patrol_points: zombie for zombie in world.zombies if zombie.patrol_points}
        chaser, listener = (patrols[initial] for initial, _ in FORK_PATROLS)
        chaser.x, chaser.y = WARNING_START[0] - 60, WARNING_START[1]
        chaser.state = "chase"
        chaser.target = WARNING_START
        sound = (listener.x + 20, listener.y)
        listener.heard_at = sound
        self.move_to(WARNING_START)
        world.update(0.01)
        self.assertEqual((chaser.state, chaser.target), ("chase", WARNING_START))
        self.assertEqual((listener.state, listener.target), ("investigate", sound))

    def test_shelter_cover_hides_player_from_patrol_and_allows_luring_it_away(self):
        world = self.world
        self.receive_parcel()
        listen = world.shelter_listen_point
        self.move_to(listen)
        heavy = next(zombie for zombie in world.zombies if zombie.appearance == HEAVY_ZOMBIE_APPEARANCE)
        crossed_to_left = False
        for _ in range(75):
            world.update(.1)
            self.assertEqual(heavy.state, "patrol")
            self.assertFalse(world._player_line_clear(heavy))
            crossed_to_left |= heavy.x < listen[0]
        self.assertTrue(crossed_to_left)

        for flank in (4200, 4360):
            path = (listen, (flank, listen[1]), (flank, 1856), (4325, 1856), world.destination)
            self.assertTrue(all(can_walk_direct(a, b, world.walls) for a, b in zip(path, path[1:])))

        lure = (4035, listen[1])
        self.assertTrue(world.pick_up_bottle())
        self.assertTrue(world.throw_bottle(lure))
        world.update(.3)
        self.assertEqual(world.bottle_impact, lure)
        self.assertEqual((heavy.state, heavy.target), ("investigate", lure))
        prev_x = heavy.x
        world.update(1)
        self.assertLess(heavy.x, prev_x)

    def test_generator_only_runs_while_carrying_and_advances_with_simulation(self):
        world = self.world
        world.elapsed_play_time = GENERATOR_OFF_SECONDS
        self.assertFalse(world.generator_running)
        world.reset()
        self.receive_parcel()
        world.zombies.clear()
        world.update(GENERATOR_OFF_SECONDS - .001)
        self.assertFalse(world.generator_running)
        world.update(.001)
        self.assertTrue(world.generator_running)
        world.update(0)
        world.update(float("nan"))
        self.assertTrue(world.generator_running)
        world.update(GENERATOR_RUNNING_SECONDS - .001)
        self.assertTrue(world.generator_running)
        world.update(.001)
        self.assertFalse(world.generator_running)
        world.update(GENERATOR_OFF_SECONDS)
        self.assertTrue(world.generator_running)
        world.reset()
        self.assertFalse(world.generator_running)

    def test_generator_signal_flashes_before_the_same_running_phase(self):
        world = self.world
        world.elapsed_play_time = 4.8
        self.assertEqual(world.generator_signal, "idle")
        world.reset()
        self.receive_parcel()
        world.zombies.clear()
        self.move_to(world.generator_position)
        previous = 0.0
        for elapsed, signal in ((4.799, "idle"), (4.8, "warning_on"), (4.999, "warning_on"),
                                (5.0, "warning_off"), (5.2, "warning_on"), (5.4, "warning_off"),
                                (5.6, "warning_on"), (5.8, "warning_off"), (5.999, "warning_off"),
                                (6.0, "running"), (9.999, "running"), (10.0, "idle"),
                                (14.8, "warning_on")):
            with self.subTest(elapsed=elapsed):
                world.update(elapsed - previous)
                previous = elapsed
                self.assertEqual(world.generator_signal, signal)
                running = signal == "running"
                self.assertEqual(world.generator_running, running)
                self.assertEqual(world._footstep_noise_radius(100), 35 if running else 100)
        world.result = "defeated"
        self.assertEqual(world.generator_signal, "idle")
        world.reset()
        self.assertEqual(world.generator_signal, "idle")

    def test_walking_noise_reaches_further_behind_a_wall(self):
        world = self.world
        self.receive_parcel()
        x, y = (2600, 1100)
        self.move_to((x, y))
        world.player.aim_angle = 0
        near, far = [Zombie(x + 36, y + radius, aim_angle=-math.pi / 2) for radius in (96, 102)]
        world.zombies = [near, far]
        world.walls = [Wall(x - 100, y + 40, 200, 8)]

        world.update(.42, 1, 0)

        self.assertEqual(near.state, "investigate")
        self.assertAlmostEqual(near.target[0], x + 36)
        self.assertEqual(near.target[1], y)
        self.assertEqual(far.state, "idle")

    def test_generator_masks_only_local_footsteps_and_never_sight(self):
        for phase, offset, wall, expected in (
            (0, -60, True, "investigate"),
            (GENERATOR_OFF_SECONDS, -60, True, "idle"),
            (GENERATOR_OFF_SECONDS + GENERATOR_RUNNING_SECONDS, -60, True, "investigate"),
            (GENERATOR_OFF_SECONDS, GENERATOR_MASK_RADIUS + 1, True, "investigate"),
            (GENERATOR_OFF_SECONDS, -60, False, "chase"),
        ):
            with self.subTest(phase=phase, offset=offset, wall=wall):
                world = self.world
                world.reset()
                self.receive_parcel()
                gx, y = world.generator_position
                x = gx + offset
                self.move_to((x, y))
                world.player.aim_angle = 0
                listener = Zombie(x + 36, y + 64, aim_angle=-math.pi / 2)
                world.zombies = [listener]
                world.walls = [Wall(x - 100, y + 24, 220, 8)] if wall else []
                world.elapsed_play_time = phase
                world.update(.42, 1, 0)
                self.assertEqual(listener.state, expected)

    def test_warehouse_dirt_path_rejoins_the_shorter_metal_path(self):
        self.assertEqual(WAREHOUSE_DIRT_PATH[0], WAREHOUSE_METAL_PATH[0])
        self.assertEqual(WAREHOUSE_DIRT_PATH[-1], WAREHOUSE_METAL_PATH[-1])
        lengths = []
        for path in (WAREHOUSE_METAL_PATH, WAREHOUSE_DIRT_PATH):
            legs = tuple(zip(path, path[1:]))
            self.assertTrue(all(can_walk_direct(start, end, self.world.walls) for start, end in legs))
            lengths.append(sum(math.dist(start, end) for start, end in legs))
        self.assertLess(*lengths)

    def test_warehouse_footstep_hearing_by_surface_stance_and_generator_phase(self):
        world = self.world
        centers = {}
        for surface, (left, bottom, right, top) in world.warehouse_surfaces:
            center = ((left + right) / 2, (bottom + top) / 2)
            if math.dist(center, world.generator_position) <= GENERATOR_MASK_RADIUS:
                centers.setdefault(surface, center)
        self.assertEqual(set(centers), {"metal", "dirt"})
        self.assertEqual(world.footstep_surface(world.pickup), "normal")
        for surface, sneak, running, limit in (
            ("metal", False, False, 148.5),
            ("metal", True, False, 74.25),
            ("metal", False, True, 51.975),
            ("metal", True, True, 25.9875),
            ("dirt", False, False, 49.5),
            ("dirt", True, False, 24.75),
            ("dirt", False, True, 17.325),
            ("dirt", True, True, 8.6625),
        ):
            with self.subTest(surface=surface, sneak=sneak, running=running):
                world.reset()
                self.receive_parcel()
                point = centers[surface]
                self.move_to(point)
                self.assertEqual(world.footstep_surface(point), surface)
                world.elapsed_play_time = GENERATOR_OFF_SECONDS if running else 0
                self.assertEqual(world.generator_running, running)
                x, y = point
                near = Zombie(x + limit - .1, y)
                far = Zombie(x + limit + .1, y)
                world.zombies = [near, far]
                # Emit one completed step and inspect hearing before vision runs.
                world._advance_footsteps(36, sprinting=False, sneak=sneak)
                self.assertEqual(near.heard_at, point)
                self.assertIsNone(far.heard_at)

    def test_generator_does_not_dampen_attack_or_bottle_noise(self):
        world = self.world
        self.receive_parcel()
        x, y = world.generator_position
        self.move_to((x, y))
        world.player.aim_angle = 0
        world.walls = [Wall(x - 100, y + 24, 220, 8)]
        listener = Zombie(x + 40, y + 220)
        world.zombies = [listener]
        world.elapsed_play_time = GENERATOR_OFF_SECONDS
        self.assertTrue(world.start_attack())
        self.assertEqual(listener.heard_at, (x, y))
        world.update(1)
        world.zombies = [Zombie(x + 40, y + 220)]
        world.bottle_pickups = [(x, y)]
        self.assertTrue(world.pick_up_bottle())
        self.assertTrue(world.throw_bottle((x + 40, y)))
        world.update(.31)
        self.assertEqual(world.zombie.state, "investigate")
        self.assertEqual(world.zombie.target, (x + 40, y))

    def test_crowbar_clearance_interaction_and_pickup_reset(self):
        world = self.world
        self.receive_parcel()
        pickup = world.weapon_pickup
        self.move_to(world.pry_position)
        self.assertIsNone(world.interaction_candidate)
        self.assertFalse(world.pick_up_weapon())
        self.move_to(pickup)
        self.assertTrue(world.pick_up_weapon())
        self.assertTrue(world.has_crowbar)
        self.assertEqual(world.weapon_name, "쇠지렛대")
        self.assertIsNone(world.weapon_pickup)
        self.assertTrue(world.swap_weapon())
        self.assertEqual(world.weapon_name, "나무 배트")
        self.assertTrue(world.swap_weapon())
        gate = world.pry_gate
        self.move_to(world.pry_position)
        self.assertEqual(world.interaction_candidate, "pry_gate")
        self.assertFalse(self.hold(0.69))
        self.assertFalse(self.hold(0.01, pressed=False, damaged=True))
        self.assertIn(gate, world.walls)
        self.assertTrue(self.hold(0.70))
        self.assertNotIn(gate, world.walls)
        self.assertIsNone(world.pry_gate)
        self.assertEqual(world.route_sound, (("pry_open", world.pry_position),))
        world.zombies.clear()
        self.walk_route(PRY_ROUTE[PRY_ROUTE.index(world.pry_position) + 1:])
        self.assertTrue(self.hold(1.00))
        self.assertEqual(world.mission_phase, "returning")
        world.reset()
        self.assertFalse(world.has_crowbar)
        self.assertEqual(world.weapon_pickup, pickup)
        self.assertIn(world.pry_gate, world.walls)

    def test_permanent_weapons_have_distinct_reach_and_noise(self):
        world = self.world
        self.receive_parcel()
        self.move_to(world.weapon_pickup)
        self.assertTrue(world.pick_up_weapon())
        world.walls.clear()
        world.player.aim_angle = 0
        x, y = world.player.x, world.player.y
        near = Zombie(x + CROWBAR_REACH - 1, y)
        far = Zombie(x + ATTACK_RANGE - 1, y)
        listener = Zombie(x + 300, y)
        world.zombies = [near, far, listener]
        self.assertTrue(world.start_attack())
        self.assertFalse(world.swap_weapon())
        self.assertIsNone(listener.heard_at)
        self.assertEqual(world._advance_player_attack(world.attack.duration), (near,))
        self.assertTrue(world.swap_weapon())
        for _ in range(12):
            for zombie in (near, far):
                zombie.hp = zombie.max_hp
            self.assertTrue(world.start_attack())
            self.assertEqual(listener.heard_at, (x, y))
            self.assertEqual(world._advance_player_attack(world.attack.duration), (near, far))
        self.assertIsNone(world.bat_uses_left)
        self.assertFalse(world.unarmed)
