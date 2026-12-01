import math
import unittest

from game.combat import Zombie
from game.core import PLAYER_RADIUS, Wall
from game.delivery import DeliveryWorld
from game.flashlight import Flashlight
from game.zombie_navigation import can_walk_direct


class RepairGateCloseTests(unittest.TestCase):
    def setUp(self):
        self.world = DeliveryWorld()
        self.assertTrue(self.world.select_playable_contract(1))
        self.assertTrue(self.world.skip_route_sequence())
        self.world.zombies.clear()
        self.world.player.x, self.world.player.y = self.world.pickup
        self.assertTrue(self.world.interact())
        self.gate = self.world.repair_gate_wall
        self.gate_x, self.gate_y = self.world.gate_position
        self.south = (self.gate_x, self.gate_y - 25)
        self.north = (self.gate_x, self.gate_y + 50)
        self.world.player.x, self.world.player.y = self.south

    def hold_e(self, dt, *, held=True, pressed=False, moving=False, damaged=False):
        return self.world.update_interaction(dt, held=held, pressed=pressed, moving=moving, damaged=damaged)

    def finish_deliveries(self):
        for stop in self.world.remaining_stops:
            self.world.player.x, self.world.player.y = stop.position
            self.assertTrue(self.world.interact())
        self.world.player.x, self.world.player.y = self.south
        self.assertTrue(self.world.returning)

    def test_close_requires_return_phase_full_hold_and_fresh_press_to_reopen(self):
        world = self.world
        self.assertIs(world.gate, self.gate)
        self.assertTrue(self.hold_e(.70, pressed=True))
        self.assertIsNone(world.gate)
        self.assertFalse(world.can_close_gate())
        self.finish_deliveries()
        self.assertEqual(world.interaction_candidate, "close_gate")

        near = Zombie(*self.north)
        far = Zombie(self.gate_x, self.gate_y + 100)
        world.zombies.extend((near, far))
        self.assertFalse(self.hold_e(.69, pressed=True))
        self.assertIsNone(near.heard_at)
        self.assertTrue(self.hold_e(.01))
        self.assertIs(world.gate, self.gate)
        self.assertEqual(world.walls.count(self.gate), 1)
        self.assertEqual(near.heard_at, world.gate_position)
        self.assertIsNone(far.heard_at)
        self.assertFalse(self.hold_e(1.0))
        self.assertIs(world.gate, self.gate)

        self.assertTrue(self.hold_e(.70, pressed=True))
        self.assertIsNone(world.gate)
        self.assertNotIn(self.gate, world.walls)
        self.assertEqual(far.heard_at, world.gate_position)
        self.assertTrue(self.hold_e(.70, pressed=True))
        self.assertEqual(world.walls.count(self.gate), 1)

    def test_player_wall_and_living_zombie_clearance_prevent_closure(self):
        world = self.world
        self.assertTrue(world.interact())
        self.finish_deliveries()
        world.player.y = self.gate.y - PLAYER_RADIUS + 1
        self.assertFalse(world.can_close_gate())
        world.player.x, world.player.y = self.south
        divider = Wall(self.gate_x - 5, self.gate.y - 5, 10, 2)
        world.walls.append(divider)
        self.assertFalse(world.can_close_gate())
        world.walls.remove(divider)

        zombie = Zombie(self.gate_x, self.gate.y + self.gate.depth + PLAYER_RADIUS - 1)
        world.zombies.append(zombie)
        self.assertFalse(world.can_close_gate())
        self.assertFalse(self.hold_e(.70, pressed=True))
        self.assertIsNone(world.gate)
        self.assertIsNone(zombie.heard_at)
        zombie.hp = 0
        self.assertTrue(world.can_close_gate())

    def test_held_close_cancels_on_release_movement_damage_or_new_occupant(self):
        world = self.world
        self.assertTrue(world.interact())
        self.finish_deliveries()
        zombie = Zombie(*self.north)
        world.zombies.append(zombie)
        for interrupt in ({"held": False}, {"moving": True}, {"damaged": True}, {}):
            with self.subTest(interrupt=interrupt):
                self.assertFalse(self.hold_e(.69, pressed=True))
                if not interrupt:
                    zombie.y = self.gate_y
                self.assertFalse(self.hold_e(.01, **interrupt))
                zombie.y = self.north[1]
                self.assertIsNone(world.interaction_action)
                self.assertIsNone(world.gate)
                self.assertIsNone(zombie.heard_at)
                self.assertFalse(self.hold_e(.70))
        self.assertTrue(self.hold_e(.70, pressed=True))

    def test_closed_gate_restores_collision_light_and_zombie_line_of_sight(self):
        world = self.world
        self.assertTrue(world.interact())
        self.finish_deliveries()
        zombie = Zombie(*self.north, state="chase", target=self.south)
        zombie.patrol_route = [self.south]
        zombie.investigation_route = [self.south]
        world.zombies.append(zombie)
        self.assertTrue(can_walk_direct(self.south, self.north, world.walls))
        self.assertTrue(world._player_line_clear(zombie))
        self.assertTrue(Flashlight(self.south, math.pi / 2, world.walls).contains(self.north))
        self.assertTrue(self.hold_e(.70, pressed=True))
        self.assertFalse(can_walk_direct(self.south, self.north, world.walls))
        self.assertFalse(world._player_line_clear(zombie))
        self.assertFalse(Flashlight(self.south, math.pi / 2, world.walls).contains(self.north))
        self.assertIsNone(zombie.patrol_route)
        self.assertIsNone(zombie.investigation_route)
        self.assertEqual(zombie.state, "chase")
        world.update(.001)
        self.assertEqual((zombie.state, zombie.target), ("search", world.gate_position))

    def test_restart_resets_repair_gate_and_other_contracts_have_no_close_gate(self):
        world = self.world
        self.assertTrue(world.interact())
        world.reset()
        self.assertIs(world.gate, world.repair_gate_wall)
        self.assertIsNot(world.gate, self.gate)
        self.assertEqual(world.walls.count(world.gate), 1)
        for number in (2, 3, 4):
            with self.subTest(number=number):
                self.assertTrue(world.select_playable_contract(number))
                self.assertIsNone(world.repair_gate_wall)
                self.assertFalse(world.can_close_gate())
