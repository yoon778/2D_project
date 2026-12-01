import unittest

from game.combat import Zombie
from game.core import wall_blocks
from game.delivery import DeliveryWorld, PLAYABLE_CONTRACTS, WAREHOUSE_SHUTTER_NOISE_RANGE
from game.zombie_navigation import can_walk_direct


class WarehousePowerTests(unittest.TestCase):
    def setUp(self):
        self.world = DeliveryWorld()
        self.world.select_playable_contract(2)
        self.world.skip_route_sequence()
        self.move_to(self.world.pickup)

    def hold(self, seconds, *, pressed=True, held=True, moving=False, damaged=False):
        return self.world.update_interaction(
            seconds, pressed=pressed, held=held, moving=moving, damaged=damaged,
        )

    def move_to(self, point):
        self.world.player.x, self.world.player.y = point

    def test_lights_are_optional_single_use_and_reset(self):
        world = self.world
        lights = world.warehouse_power_nodes["power_lights"]
        shutter = world.warehouse_power_nodes["power_shutter"]
        original_lights = world.streetlights
        self.move_to(lights)
        self.assertFalse(world.warehouse_power_available)
        self.assertIsNone(world.interaction_candidate)
        self.move_to(world.contract.pickup)
        self.assertTrue(self.hold(0.50))
        self.move_to(lights)
        self.assertEqual(world.interaction_candidate, "power_lights")
        self.assertFalse(self.hold(0.69))
        self.assertFalse(self.hold(0.02, pressed=False, held=False))
        self.assertIsNone(world.warehouse_power_choice)
        self.assertFalse(self.hold(0.40))
        self.move_to(shutter)
        self.assertFalse(self.hold(0.40, pressed=False))
        self.assertIsNone(world.warehouse_power_choice)

        self.move_to(lights)
        self.assertFalse(self.hold(0.69))
        self.assertTrue(self.hold(0.01, pressed=False))
        self.assertEqual(world.warehouse_power_choice, "lights")
        self.assertTrue(world.warehouse_powered_lights)
        self.assertEqual(world.streetlights, original_lights + world.warehouse_powered_lights)
        self.assertIn(world.warehouse_shutter_wall, world.walls)
        self.assertIsNone(world.warehouse_shutter_source)
        self.move_to(shutter)
        self.assertIsNone(world.interaction_candidate)
        self.assertFalse(self.hold(1.00))
        world.reset()
        self.assertIsNone(world.warehouse_power_choice)
        self.assertEqual(world.streetlights, original_lights)
        self.assertIn(world.warehouse_shutter_wall, world.walls)

    def test_shutter_opens_passage_and_emits_noise_once(self):
        world = self.world
        self.assertTrue(self.hold(0.50))
        shutter = world.warehouse_shutter_wall
        source = (shutter.x + shutter.width / 2, shutter.y + shutter.depth / 2)
        south_node = world.warehouse_power_nodes["power_shutter"]
        north_landing = (source[0], shutter.y + shutter.depth + 25)
        self.assertFalse(can_walk_direct(south_node, north_landing, world.walls))
        near = Zombie(*source)
        far = Zombie(source[0] + WAREHOUSE_SHUTTER_NOISE_RANGE + 1, source[1])
        world.zombies = [near, far]
        self.move_to(south_node)
        self.assertEqual(world.interaction_candidate, "power_shutter")
        self.assertFalse(self.hold(0.69))
        self.assertFalse(self.hold(0.01, pressed=False, damaged=True))
        self.assertIsNone(near.heard_at)
        self.assertTrue(self.hold(0.70))
        self.assertEqual(world.warehouse_power_choice, "shutter")
        self.assertNotIn(shutter, world.walls)
        self.assertTrue(can_walk_direct(south_node, north_landing, world.walls))
        self.assertEqual(world.warehouse_shutter_source, source)
        self.assertEqual(near.heard_at, source)
        self.assertIsNone(far.heard_at)
        self.assertFalse(world.warehouse_powered_lights)
        world.update(0.01)
        self.assertIsNone(world.warehouse_shutter_source)
        self.assertFalse(self.hold(1.00))

    def test_playable_contracts_have_a_physical_perimeter(self):
        for number in PLAYABLE_CONTRACTS:
            with self.subTest(contract=number):
                self.world.select_playable_contract(number)
                width, height = self.world.world_size
                crossings = (
                    ((50, height / 2), (-10, height / 2)),
                    ((width - 50, height / 2), (width + 10, height / 2)),
                    ((width / 2, 50), (width / 2, -10)),
                    ((width / 2, height - 50), (width / 2, height + 10)),
                )
                for start, end in crossings:
                    self.assertTrue(any(wall_blocks(start, end, wall) for wall in self.world.walls))

    def test_warehouse_driveway_keeps_actors_on_the_marked_route(self):
        world = self.world
        self.assertTrue(self.hold(0.50))
        self.move_to((960, 270))
        world.update(2.00, axis_x=1)
        self.assertGreater(world.player.x, 960)
        self.assertLess(world.player.x, 1050)
        self.assertEqual(world.player.y, 270)
        self.assertTrue(can_walk_direct((960, 270), (960, 398), world.walls))
