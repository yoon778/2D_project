import math
import unittest

from game.core import Wall, wall_blocks
from game.delivery import DeliveryWorld, _RETURN_ALLEY_PATROLS
from game.zombie_navigation import can_walk_direct


class BridgePuzzleTests(unittest.TestCase):
    def setUp(self):
        self.world = DeliveryWorld(two_stop_unlocked=True)
        self.assertTrue(self.world.select_contract(3))
        self.puzzle = self.world.bridge_puzzle

    def hold(self, duration, *, pressed=True, held=True):
        return self.world.update_interaction(duration, held=held, pressed=pressed, moving=False, damaged=False)

    def move_to(self, position):
        self.world.player.x, self.world.player.y = position

    def collect_parcels(self):
        self.assertTrue(self.world.skip_route_sequence())
        self.move_to(self.world.pickup)
        self.assertTrue(self.hold(0.50))
        self.assertEqual(self.world.mission_phase, "delivering")

    def test_note_requires_parcel_and_clear_sight_and_yields_to_circuit(self):
        world, puzzle = self.world, self.puzzle
        self.move_to(puzzle.note_position)
        self.assertFalse(world.can_read_bridge_note())
        self.collect_parcels()
        x, y = puzzle.note_position
        self.move_to((x + 43, y))
        self.assertFalse(world.can_read_bridge_note())
        self.move_to((x + 22, y))
        self.assertTrue(world.can_read_bridge_note())
        world.walls.append(Wall(x + 8, y - 10, 4, 20))
        self.assertFalse(world.can_read_bridge_note())
        world.walls.pop()

        self.move_to(puzzle.key_position)
        self.assertTrue(self.hold(0.5))
        self.move_to((2568, 1282))
        self.assertTrue(world.can_open_bridge_panel())
        self.assertFalse(world.can_read_bridge_note())

    def test_panel_requires_key_and_keeps_tile_rotations_when_closed(self):
        world, puzzle = self.world, self.puzzle
        self.move_to(puzzle.key_position)
        self.assertFalse(self.hold(0.5))
        self.collect_parcels()
        self.move_to(puzzle.panel_position)
        self.assertTrue(world.can_reach_bridge_panel())
        self.assertFalse(self.hold(0.7))
        self.move_to(puzzle.key_position)
        self.assertFalse(self.hold(0.49))
        self.assertFalse(self.hold(0.01, held=False, pressed=False))
        self.assertFalse(puzzle.has_key)
        self.assertTrue(self.hold(0.5))
        self.move_to(puzzle.panel_position)
        self.assertTrue(self.hold(0.7))
        self.assertFalse(world.rotate_bridge_tile(0))
        world.close_bridge_panel()
        self.assertFalse(world.rotate_bridge_tile(0))
        self.assertTrue(self.hold(0.7))
        self.assertEqual(tuple(puzzle.rotations), (3, 1, 3))

    def test_shortcut_opens_only_on_connection_and_motor_draws_nearby_zombie(self):
        world, puzzle = self.world, self.puzzle
        crossing = (puzzle.panel_position, (2545, 1403))
        second_stop = world.contract.stops[1].position
        self.collect_parcels()
        bypass = (second_stop, (2750, 1422), (2750, 987), (2285, 987), world.contract.return_point)
        self.assertFalse(can_walk_direct(*crossing, world.walls))
        self.assertTrue(all(can_walk_direct(a, b, world.walls) for a, b in zip(bypass, bypass[1:])))

        self.move_to(puzzle.key_position)
        self.assertTrue(self.hold(0.5))
        self.move_to(puzzle.panel_position)
        self.assertTrue(self.hold(0.7))
        for index in (0, 0, 1, 1, 1):
            self.assertFalse(world.rotate_bridge_tile(index))
        self.assertFalse(puzzle.bridge_down)
        self.assertFalse(can_walk_direct(*crossing, world.walls))
        self.assertTrue(world.rotate_bridge_tile(2))
        self.assertTrue(puzzle.bridge_down)
        self.assertTrue(can_walk_direct(*crossing, world.walls))
        shortcut = (second_stop, (2545, 1328), (2608, 1280), (2608, 1000), (2290, 980), world.contract.return_point)
        self.assertTrue(all(can_walk_direct(a, b, world.walls) for a, b in zip(shortcut, shortcut[1:])))
        self.assertFalse(puzzle.panel_open)

        nearby = next(z for z in world.zombies if (z.x, z.y) == (2370, 1465))
        self.assertTrue(any(wall_blocks((nearby.x, nearby.y), puzzle.bridge_position, wall) for wall in world.walls))
        listeners = [z for z in world.zombies if z is nearby or z.patrol_points in _RETURN_ALLEY_PATROLS.values()]
        self.assertTrue(all(z.heard_at == puzzle.bridge_position for z in listeners))
        self.assertTrue(all(z.heard_at is None for z in world.zombies if z not in listeners))
        world.update(0.05)
        self.assertEqual((nearby.state, nearby.target), ("investigate", puzzle.bridge_position))
        self.assertFalse(world.rotate_bridge_tile(2))
        self.assertIsNone(nearby.heard_at)

    def test_return_motor_is_walkable_one_shot_and_does_not_move_bridge(self):
        world, puzzle = self.world, self.puzzle
        patrols = [z for z in world.zombies if z.patrol_points in _RETURN_ALLEY_PATROLS.values()]
        self.assertEqual(len(patrols), 3)
        self.collect_parcels()
        self.move_to(puzzle.return_switch_position)
        self.assertIsNone(world.bridge_motor_test_position)
        self.assertFalse(self.hold(0.7))
        for stop in world.contract.stops:
            self.move_to(stop.position)
            self.assertTrue(self.hold(1.0))
        self.assertEqual(world.bridge_motor_test_position, puzzle.return_switch_position)
        self.move_to(puzzle.return_switch_position)
        self.assertEqual(world.interaction_candidate, "bridge_motor_test")
        self.assertFalse(self.hold(0.69))
        self.assertFalse(self.hold(0.01, held=False, pressed=False))
        self.assertTrue(all(z.heard_at is None for z in patrols))
        self.assertTrue(self.hold(0.70))
        self.assertTrue(puzzle.return_motor_used)
        self.assertFalse(puzzle.bridge_down)
        self.assertIn(puzzle.bridge_wall, world.walls)
        self.assertIsNone(world.bridge_motor_test_position)
        self.assertTrue(all(z.heard_at == puzzle.return_motor_position for z in patrols))
        before = [math.dist((z.x, z.y), puzzle.return_motor_position) for z in patrols]
        world.update(0.4)
        self.assertTrue(all(z.state == "investigate" for z in patrols))
        self.assertTrue(all(math.dist((z.x, z.y), puzzle.return_motor_position) < distance
                            for z, distance in zip(patrols, before)))
        self.assertFalse(self.hold(0.70))
        self.assertTrue(all(z.heard_at is None for z in patrols))
        world.reset()
        self.assertFalse(world.bridge_puzzle.return_motor_used)
        self.assertIn(puzzle.return_bottle_position, world.bottle_pickups)

    def test_restart_restores_the_raised_bridge_and_other_contracts_exclude_it(self):
        self.collect_parcels()
        self.move_to(self.puzzle.key_position)
        self.assertTrue(self.hold(0.5))
        self.world.reset()
        self.assertFalse(self.world.bridge_puzzle.has_key)
        self.assertIn(self.world.bridge_puzzle.bridge_wall, self.world.walls)
        for index in (0, 1, 2):
            self.assertTrue(self.world.select_contract(index))
            self.assertIsNone(self.world.bridge_puzzle)
            self.assertFalse(self.world.can_reach_bridge_panel())
            self.assertTrue(can_walk_direct((2545, 1302), (2545, 1403), self.world.walls))

    def test_bat_alerts_the_southeast_zombie_that_the_bridge_motor_does_not(self):
        world, puzzle = self.world, self.puzzle
        southeast_start = (2898, 1274)
        southeast = next(zombie for zombie in world.zombies
                         if (zombie.x, zombie.y) == southeast_start)
        northwest = next(zombie for zombie in world.zombies if (zombie.x, zombie.y) == (2370, 1465))
        self.collect_parcels()
        self.move_to(puzzle.key_position)
        self.assertTrue(self.hold(0.5))
        swing_position = (2545, 1328)
        self.move_to(swing_position)
        self.assertTrue(self.hold(0.7))
        for index in (0, 0, 1, 1, 1, 2):
            world.rotate_bridge_tile(index)
        self.assertTrue(puzzle.bridge_down)
        self.assertEqual(northwest.heard_at, puzzle.bridge_position)
        self.assertIsNone(southeast.heard_at)
        world.update(0.2)
        self.assertEqual(southeast.state, "idle")
        self.assertEqual((southeast.x, southeast.y), southeast_start)

        self.assertTrue(world.start_attack())
        self.assertEqual((northwest.heard_at, southeast.heard_at), (swing_position, swing_position))
        world.update(0.05)
        self.assertEqual((southeast.state, southeast.target), ("investigate", swing_position))
        self.assertTrue(southeast.moved)
        for index in (0, 1, 2):
            self.assertTrue(world.select_contract(index))
            self.assertNotIn(southeast_start, ((zombie.x, zombie.y) for zombie in world.zombies))


if __name__ == "__main__":
    unittest.main()
