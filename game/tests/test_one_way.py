import math
import unittest

from game.combat import ATTACK_RANGE, Zombie
from game.core import WALK_SPEED, wall_blocks
from game.one_way import CROWBAR_REACH, SHUTTER_WARNING_SECONDS, OneWayWorld
from game.one_way_layout import DETOUR_ROUTE, MAIN_ROUTE, PRY_ROUTE, WARNING_START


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
        self.move_to(world.contract.truck_door_position)
        self.assertTrue(self.hold(0.50))

    def walk_route(self, points):
        player = self.world.player
        for x, y in points:
            dx, dy = x - player.x, y - player.y
            distance = math.hypot(dx, dy)
            if distance:
                player.aim_angle = math.atan2(dy, dx)
                self.world.update(distance / WALK_SPEED, dx, dy)
            self.assertAlmostEqual(player.x, x, places=4)
            self.assertAlmostEqual(player.y, y, places=4)

    def test_truck_stops_before_one_shelter_delivery(self):
        world = self.world
        self.assertEqual(len(world.available_contracts), 1)
        self.assertEqual(len(world.contract.stops), 1)
        self.assertEqual(world.mission_phase, "arriving")
        self.assertFalse(self.hold(0.50))
        self.assertEqual(world.contract.truck_door_position, world.pickup)
        self.assertIsNone(world.contract.return_point)
        self.receive_parcel()
        self.assertEqual(world.mission_phase, "delivering")
        world.zombies.clear()
        self.walk_route(MAIN_ROUTE)
        self.assertFalse(self.hold(0.99))
        self.assertTrue(self.hold(0.01, pressed=False))
        self.assertEqual(world.result, "delivered")
        self.assertEqual(world.mission_phase, "finished")
        self.assertFalse(world.can_board_truck())
        self.assertFalse(world.route_sequence_active)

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
        self.assertEqual(world.result, "delivered")
        world.reset()
        self.assertEqual(world.shutter_status, "waiting")
        self.assertNotIn(world.timed_shutter, world.walls)
        self.assertEqual(world.parcel, "waiting")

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
        self.assertEqual(world.result, "delivered")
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
