import math
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from combat import SNEAK_SPEED
from delivery import (BUS_BROADCAST_COOLDOWN, MANAGEMENT_STOP, PLAYABLE_CONTRACTS, SHELTER_ROUND_TRIP,
                      SHOP_ROUND_TRIP, SHOP_STOP, SHOP_TERMINAL_STOP, SHOP_TOWN_ROADS, SHOP_TRUCK_PATROL,
                      TOWN_SIZE, DeliveryWorld)
from core import wall_blocks
from flashlight import Flashlight
from main import GROUND_SCALE_Y, Renderer, WALL_TEXTURE_SIZES
from zombie_navigation import can_walk_direct, find_route


class IndependentDeliveryLayoutsTests(unittest.TestCase):
    def select(self, number):
        world = DeliveryWorld()
        self.assertTrue(world.select_playable_contract(number))
        return world

    def hold(self, world, action, duration):
        self.assertEqual(world.interaction_candidate, action)
        self.assertFalse(world.update_interaction(duration - 0.01, held=True, pressed=True,
                                                  moving=False, damaged=False))
        self.assertTrue(world.update_interaction(0.01, held=True, pressed=False, moving=False, damaged=False))

    def collect_parcels(self, world):
        world.player.x, world.player.y = world.pickup
        self.hold(world, "pickup", 0.50)

    def test_active_contract_numbers_and_layout_reset(self):
        self.assertEqual(tuple(PLAYABLE_CONTRACTS), (1, 2, 3, 4))
        world = self.select(1)
        first = world.contract.layout
        self.assertEqual(world.world_size, (2800, 1750))
        self.assertFalse(world.select_playable_contract(5))
        self.assertIs(world.contract.layout, first)
        self.assertTrue(world.select_playable_contract(2))
        second = world.contract.layout
        self.assertNotEqual(first.roads, second.roads)
        self.assertNotEqual(first.walls, second.walls)
        self.assertNotEqual(first.ground_file, second.ground_file)
        self.assertEqual(world.world_size, (2420, 1850))
        self.assertIs(world.roads, second.roads)
        self.assertIsNone(world.gate)
        self.assertTrue(world.select_playable_contract(3))
        self.assertIs(world.contract, SHELTER_ROUND_TRIP)
        self.assertEqual(world.world_size, (2700, 1900))
        self.assertIsNotNone(world.contract.layout.interior)
        self.assertTrue(world.select_playable_contract(4))
        self.assertIs(world.contract, SHOP_ROUND_TRIP)
        self.assertIs(world.roads, SHOP_TOWN_ROADS)
        self.assertEqual(world.world_size, (4600, 2700))
        self.assertIsNotNone(world.bridge_puzzle)

    def test_delivery_landmarks_show_their_front_side_and_roof_in_the_beam(self):
        for number, texture, origin in (
            (1, "repair-reception", (1360, 735)),
            (2, "shipping-office", (1033, 855)),
            (3, "shelter-checkpoint", (978, 756)),
        ):
            with self.subTest(number=number):
                world = self.select(number)
                wall, = [wall for wall in world.walls if wall.texture == texture]
                angle = math.atan2(wall.y - origin[1], wall.x + wall.width - origin[0])
                light = Flashlight(origin, angle, world.walls, world.world_size)
                renderer = Renderer.__new__(Renderer)
                renderer.project = lambda x, y: (x - origin[0] + 640, (y - origin[1]) * GROUND_SCALE_Y + 360)
                renderer.ground_scale = lambda: GROUND_SCALE_Y
                front = SimpleNamespace(h=WALL_TEXTURE_SIZES[texture][1])
                side = SimpleNamespace(h=WALL_TEXTURE_SIZES[texture + "-side"][1])
                renderer.neighborhood_walls = {texture: front, texture + "-side": side}
                renderer.draw_wall_plane = Mock()
                renderer.wall(wall, (light.outline(),))

                draws = renderer.draw_wall_plane.call_args_list
                front_draws = [draw for draw in draws if draw.args[0] is front]
                self.assertTrue(any(draw.args[3] == 1 for draw in front_draws))
                self.assertTrue(any(draw.args[2] == 0 and draw.args[3] < 1 for draw in front_draws))
                self.assertTrue(any(draw.args[0] is side for draw in draws))

    def test_expanded_districts_connect_the_farther_delivery_stops(self):
        for number, minimum in ((1, 800), (2, 800), (3, 1000)):
            with self.subTest(contract=number):
                world = self.select(number)
                world.skip_route_sequence()
                stops = world.contract.stops
                start = stops[0].position if len(stops) > 1 else world.contract.pickup
                target = stops[-1].position
                self.assertTrue(target[0] > 2000 or target[1] > 1350)
                route = find_route(start, target, world.walls, world.world_size)
                self.assertTrue(route)
                distance = sum(math.dist(a, b) for a, b in zip((start, *route), route))
                self.assertGreater(distance, minimum)

    def test_terminal_extension_connects_two_roads_and_preserves_last_delivery(self):
        terminal = SHOP_TERMINAL_STOP.position
        self.assertGreater(terminal[0], TOWN_SIZE[0])
        approaches = (
            ((3380, 2240), (3650, 2240), (3650, 2075), (3885, 2075), (3885, 2195), terminal),
            ((3380, 1720), (3725, 1720), (3725, 1850), (4150, 1850), (4150, 2075),
             (4070, 2075), (4070, 2195), terminal),
        )
        for order in ((MANAGEMENT_STOP, SHOP_TERMINAL_STOP, SHOP_STOP),
                      (SHOP_STOP, SHOP_TERMINAL_STOP, MANAGEMENT_STOP)):
            with self.subTest(last_stop=order[-1].name):
                world = self.select(4)
                self.assertTrue(world.skip_route_sequence())
                self.assertTrue(all(can_walk_direct(a, b, world.walls)
                                    for approach in approaches for a, b in zip(approach, approach[1:])))
                self.assertTrue(any(zombie.patrol_points == SHOP_TRUCK_PATROL for zombie in world.zombies))
                self.assertIsNone(world.last_delivered_stop)
                self.collect_parcels(world)
                for stop in order:
                    world.player.x, world.player.y = stop.position
                    self.hold(world, "deliver", 1.00)
                    self.assertIs(world.last_delivered_stop, stop)
                self.assertTrue(world.returning)
                world.reset()
                self.assertIsNone(world.last_delivered_stop)

    def test_shelter_walls_preserve_collision_and_visibility_beside_the_door(self):
        world = self.select(3)
        room = world.contract.layout.interior
        door_center = sum(room.door_bounds) / 2
        wall_x = room.door_bounds[0] - 40
        solid_wall = (wall_x, room.y - 40), (wall_x, room.y + 70)
        through_door = (door_center, room.y - 40), (door_center, room.y + 70)
        self.assertFalse(can_walk_direct(*solid_wall, world.walls))
        self.assertTrue(any(wall_blocks(*solid_wall, wall) for wall in world.walls))
        self.assertTrue(can_walk_direct(*through_door, world.walls))
        self.assertFalse(any(wall_blocks(*through_door, wall) for wall in world.walls))
        self.assertTrue(any(world.contract.layout.interior.contains((z.x, z.y)) for z in world.zombies))

    def test_shelter_delivery_can_be_completed_through_the_entrance_without_combat(self):
        def sneak_to(world, point):
            dx, dy = point[0] - world.player.x, point[1] - world.player.y
            distance = math.hypot(dx, dy)
            remaining = distance / SNEAK_SPEED
            while remaining > 1e-10:
                frame = min(remaining, 0.05)
                world.update(frame, dx / distance, dy / distance, sneak=True)
                remaining -= frame
            self.assertAlmostEqual(world.player.x, point[0])
            self.assertAlmostEqual(world.player.y, point[1])

        for detour in (False, True):
            with self.subTest(west_detour=detour):
                world = self.select(3)
                self.assertTrue(world.skip_route_sequence())
                self.collect_parcels(world)
                stop, = world.contract.stops
                layout = world.contract.layout
                self.assertTrue(layout.interior.contains(stop.position))
                self.assertGreater(math.dist(world.pickup, stop.position), 1200)
                self.assertFalse(world.can_interact())

                approach = (1000, 185)
                direct = ((1000, 345), (1000, layout.interior.y - 70))
                access = layout.detour_routes[0] if detour else direct
                for point in ((world.pickup[0], approach[1]), approach, *access, stop.position):
                    sneak_to(world, point)
                self.hold(world, "deliver", 1.00)
                self.assertTrue(world.returning)
                self.assertEqual(world.result, "playing")

                for point in (*reversed(access), approach, world.contract.return_point):
                    sneak_to(world, point)
                self.hold(world, "board_truck", 0.70)
                self.assertTrue(world.advance_route_sequence(2.00))
                self.assertEqual(world.result, "delivered")
                self.assertTrue(world.combat_free)
                self.assertFalse(world.just_unlocked_two_stop)
                world.reset()
                self.assertFalse(world.completed_stops)

    def test_new_truck_lane_and_all_delivery_orders(self):
        for number in (1, 2):
            for reverse in (False, True):
                with self.subTest(contract=number, reverse=reverse):
                    world = self.select(number)
                    layout = world.contract.layout
                    x, y, width, depth = world.truck_footprint
                    self.assertLessEqual(x + width, world.world_size[0])
                    self.assertTrue(world.skip_route_sequence())
                    parked_x = world.truck_wall.x
                    for wall in layout.walls:
                        overlaps_lane = (wall.x < x + width and wall.x + wall.width > 2 * parked_x - x
                                         and wall.y < y + depth and wall.y + wall.depth > y)
                        self.assertFalse(overlaps_lane)
                    self.collect_parcels(world)
                    self.assertFalse(world.can_board_truck())
                    stops = world.contract.stops[::-1] if reverse else world.contract.stops
                    self.assertEqual(len(stops), 2)
                    for stop in stops:
                        self.assertTrue(can_walk_direct(stop.position, stop.position, world.walls))
                        world.player.x, world.player.y = stop.position
                        self.hold(world, "deliver", 1.00)
                    self.assertEqual(world.mission_phase, "returning")
                    self.assertEqual(world.result, "playing")
                    world.player.x, world.player.y = world.contract.truck_door_position
                    self.hold(world, "board_truck", 0.70)
                    self.assertEqual(world.mission_phase, "boarding")
                    self.assertTrue(world.advance_route_sequence(2.00))
                    self.assertEqual(world.result, "delivered")
                    self.assertFalse(world.just_unlocked_two_stop)
                    world.reset()
                    self.assertEqual(world.mission_phase, "arriving")
                    self.assertFalse(world.completed_stops)

    def test_repair_gate_opens_a_shortcut_and_emits_noise_across_the_partition(self):
        world = self.select(1)
        world.skip_route_sequence()
        self.collect_parcels(world)
        origin, beyond_gate = (980, 575), (980, 650)
        self.assertFalse(can_walk_direct(origin, beyond_gate, world.walls))
        self.assertTrue(find_route(origin, beyond_gate, world.walls, world.world_size))
        detour, = world.contract.layout.detour_routes
        self.assertTrue(all(can_walk_direct(a, b, world.walls) for a, b in zip(detour, detour[1:])))
        world.player.x, world.player.y = origin
        guard = world.zombies[0]
        self.assertTrue(any(wall is not world.gate and wall_blocks((guard.x, guard.y), origin, wall)
                            for wall in world.walls))
        self.hold(world, "gate", 0.70)
        self.assertIsNone(world.gate)
        self.assertTrue(can_walk_direct(origin, beyond_gate, world.walls))
        self.assertEqual(guard.heard_at, world.gate_position)
        world.update(0.02)
        self.assertEqual(guard.state, "investigate")
        self.assertFalse(world.can_open_gate())

    def test_warehouse_broadcast_draws_guards_off_the_lane_and_preserves_detour(self):
        world = self.select(2)
        world.skip_route_sequence()
        self.collect_parcels(world)
        world.player.x, world.player.y = 790, 457
        speaker = world.bus_speaker_position
        self.assertTrue(any(wall_blocks(world.bus_switch_position, speaker, wall) for wall in world.walls))
        guard = world.zombies[0]
        start_x = guard.x
        self.assertTrue(any(wall_blocks((guard.x, guard.y), speaker, wall) for wall in world.walls))
        self.hold(world, "bus_broadcast", 0.70)
        self.assertEqual(world.bus_broadcast_source, speaker)
        self.assertEqual(world.bus_broadcast_cooldown, BUS_BROADCAST_COOLDOWN)
        self.assertEqual(guard.heard_at, speaker)
        self.assertFalse(world.can_start_bus_broadcast())
        world.update(1.00)
        self.assertEqual(guard.state, "investigate")
        self.assertGreater(guard.x, start_x)
        detour, = world.contract.layout.detour_routes
        self.assertTrue(all(can_walk_direct(a, b, world.walls) for a, b in zip(detour, detour[1:])))

        cold_storage = world.contract.stops[-1].position
        north = ((1220, 850), (1220, 1080), (1320, 1080), (1320, 1205), (1320, 1530), cold_storage)
        east = ((1320, 1205), (1770, 1205), (1770, 1608), (1480, 1608), cold_storage)
        for route in (north, east):
            self.assertTrue(all(can_walk_direct(a, b, world.walls) for a, b in zip(route, route[1:])))
