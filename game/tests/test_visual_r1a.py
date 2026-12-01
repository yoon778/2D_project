"""R1-A ground projection, mouse conversion, and painter-order contracts."""
from dataclasses import asdict
import json
import math
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import Player, Wall
import main
from main import (CAMERA_TIME, DELIVERY_CONTRACTS, GROUND_SCALE_Y, RETURN_PERSPECTIVE_STRENGTH,
                  NeighborhoodWall, Renderer, house_planes, screen_to_world, sdl_to_world, sorted_drawables,
                  world_to_screen)
from player_visual import METADATA_PATH, PlayerVisual, sprite_rect


class ProjectionTests(unittest.TestCase):
    def assertPointAlmostEqual(self, actual, expected):
        self.assertEqual(len(actual), 2)
        self.assertAlmostEqual(actual[0], expected[0], places=9)
        self.assertAlmostEqual(actual[1], expected[1], places=9)

    def test_lower_pitch_changes_ground_depth_while_preserving_wall_height(self):
        wall = NeighborhoodWall(2470, 1370, 140, 120, "west-house", height=96, oblique=True)
        camera = (2060, 1000)
        for scale in (GROUND_SCALE_Y, GROUND_SCALE_Y - RETURN_PERSPECTIVE_STRENGTH):
            project = lambda x, y: world_to_screen(x, y, camera, ground_scale=scale)
            self.assertPointAlmostEqual(project(2540, 1360), (640, 306))
            base = project(wall.x, wall.y)
            front, side, roof = house_planes(wall, *base, ground_scale=scale)
            for foot, top in ((front[0], front[3]), (side[0], side[3]), (side[1], side[2])):
                self.assertPointAlmostEqual(top, (foot[0], foot[1] + wall.height))
            self.assertAlmostEqual(roof[2][1] - roof[1][1], wall.depth * scale)
            self.assertAlmostEqual(side[1][1], project(wall.x, wall.y + wall.depth)[1])
            self.assertPointAlmostEqual(sdl_to_world(base[0], 719 - base[1], camera, ground_scale=scale),
                                        (wall.x, wall.y))

    def test_perspective_only_blends_inside_the_round_trip_return_alley(self):
        renderer = Renderer.__new__(Renderer)
        renderer.camera = (2060, 1000)
        player = Player(2545, 1302)
        world = renderer.delivery = SimpleNamespace(contract=DELIVERY_CONTRACTS[3], player=player, parcel="carrying")
        self.assertEqual(renderer.perspective_strength(), 0.0)
        world.parcel = "delivered"
        self.assertAlmostEqual(renderer.perspective_strength(), RETURN_PERSPECTIVE_STRENGTH)
        player.y = 1238
        self.assertAlmostEqual(renderer.perspective_strength(), RETURN_PERSPECTIVE_STRENGTH / 2)
        player.y = 1220
        self.assertEqual(renderer.perspective_strength(), 0.0)
        player.y = 1302
        cursor = (864, 384)
        self.assertAlmostEqual(renderer.ground_scale(), .54)
        self.assertPointAlmostEqual(renderer.cursor_world(cursor),
                                    sdl_to_world(*cursor, renderer.camera, ground_scale=.54))
        world.contract = DELIVERY_CONTRACTS[2]
        self.assertEqual(renderer.perspective_strength(), 0.0)

    def test_ground_corners_have_expected_screen_positions(self):
        cases = (
            ((0.0, 0.0), (160.0, 90.0)),
            ((960.0, 0.0), (1120.0, 90.0)),
            ((0.0, 720.0), (160.0, 522.0)),
            ((960.0, 720.0), (1120.0, 522.0)),
        )
        for world, screen in cases:
            with self.subTest(world=world):
                self.assertPointAlmostEqual(world_to_screen(*world), screen)
                self.assertPointAlmostEqual(screen_to_world(*screen), world)

    def test_projection_round_trips_fractional_and_boundary_points(self):
        points = (
            (0.0, 0.0), (960.0, 720.0), (480.0, 180.0),
            (1.25, 719.5), (831.125, 263.875), (959.75, 0.125),
        )
        for world in points:
            with self.subTest(world=world):
                self.assertPointAlmostEqual(
                    screen_to_world(*world_to_screen(*world)), world,
                )
        for screen in ((0.0, 0.0), (1279.0, 719.0), (321.5, 111.25)):
            with self.subTest(screen=screen):
                self.assertPointAlmostEqual(
                    world_to_screen(*screen_to_world(*screen)), screen,
                )

    def test_sdl_mouse_uses_last_pixel_y_and_inverse_projection(self):
        cases = (
            ((0.0, 0.0), (-160.0, 1048.3333333333333)),
            ((1279.0, 719.0), (1119.0, -150.0)),
            ((640.0, 521.0), (480.0, 180.0)),
            ((321.5, 111.25), (161.5, 862.9166666666666)),
        )
        for mouse, world in cases:
            with self.subTest(mouse=mouse):
                self.assertPointAlmostEqual(sdl_to_world(*mouse), world)


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.renderer = Renderer.__new__(Renderer)
        self.renderer.camera = (0, 0)
        self.renderer.delivery = SimpleNamespace(world_size=(3600, 2400))
        self.player = Player(1300, 900)

    def test_reset_restores_anchor_and_practice_keeps_fixed_camera(self):
        self.renderer.follow(self.player)
        self.assertEqual(world_to_screen(1300, 900, self.renderer.camera), (640, 306))
        self.renderer.delivery = None
        self.renderer.camera = (0, 0)
        self.renderer.follow(self.player, CAMERA_TIME, cursor=(1279, 0))
        self.assertEqual(self.renderer.camera, (0, 0))

    def test_diagonal_lead_is_capped_in_screen_pixels_and_is_frame_independent(self):
        self.renderer.follow(self.player)
        base = self.renderer.camera
        cursor = (1200, 65)
        self.renderer.follow(self.player, CAMERA_TIME, cursor=cursor)
        whole = self.renderer.camera
        lead = math.hypot(whole[0] - base[0], .6 * (whole[1] - base[1]))
        self.assertAlmostEqual(lead, 72 * (1 - math.exp(-1)))
        self.renderer.follow(self.player)
        for _ in range(10):
            self.renderer.follow(self.player, CAMERA_TIME / 10, cursor=cursor)
        for actual, expected in zip(self.renderer.camera, whole):
            self.assertAlmostEqual(actual, expected)

    def test_follow_clamps_to_old_map_edges_and_removes_lead_without_mouse(self):
        self.player.x, self.player.y = 3580, 2380
        self.renderer.follow(self.player)
        self.renderer.follow(self.player, 3, cursor=(1279, 0))
        self.assertEqual(self.renderer.camera, (2640, 1680))
        self.player.x, self.player.y = 20, 20
        self.renderer.follow(self.player)
        self.renderer.follow(self.player, 3, cursor=(0, 719))
        self.assertEqual(self.renderer.camera, (0, 0))
        self.player.x, self.player.y = 1300, 900
        self.renderer.follow(self.player)
        base = self.renderer.camera
        self.renderer.follow(self.player, 3, cursor=(1279, 413))
        self.assertGreater(self.renderer.camera[0], base[0] + 70)
        self.renderer.follow(self.player, 3)
        self.assertAlmostEqual(self.renderer.camera[0], base[0], places=6)
        self.assertAlmostEqual(self.renderer.camera[1], base[1])


class MapProjectionTests(unittest.TestCase):
    def test_sdl_mouse_maps_inside_actual_map_area_only(self):
        renderer = Renderer.__new__(Renderer)
        renderer.delivery = main.DeliveryWorld()
        for screen, world in (((64, 615), (0, 0)), ((856, 87), (3600, 2400)), ((460, 351), (1800, 1200))):
            with self.subTest(screen=screen):
                actual = renderer.map_world_at(*screen)
                self.assertAlmostEqual(actual[0], world[0])
                self.assertAlmostEqual(actual[1], world[1])
        for screen in ((63, 400), (857, 400), (400, 86), (400, 616), (1000, 350)):
            self.assertIsNone(renderer.map_world_at(*screen))

    def test_truck_map_views_share_click_projection_and_return_to_overview_outside_the_area(self):
        renderer = Renderer.__new__(Renderer)
        renderer.delivery = world = main.DeliveryWorld()
        renderer.map_full_view = False
        self.assertTrue(world.select_contract(3))
        self.assertTrue(world.skip_route_sequence())
        self.assertEqual(renderer._play_map_bounds(), main.TRUCK_MAP_AREA)
        west, south, east, north = main.TRUCK_MAP_AREA
        waypoints = ((west, south), (west, north), (east, south), (east, north), world.contract.pickup,
                     *(stop.position for stop in world.contract.stops))
        for bounds in (main.TRUCK_MAP_AREA, None):
            left, bottom, scale = renderer._map_layout(*main.PLAY_MAP_VIEWPORT, world_bounds=bounds)
            for x, y in waypoints:
                if bounds is not None and not (west <= x <= east and south <= y <= north):
                    continue
                with self.subTest(bounds=bounds, point=(x, y)):
                    mouse = left + x * scale, main.WINDOW_HEIGHT - 1 - (bottom + y * scale)
                    actual = renderer.map_world_at(*mouse)
                    self.assertAlmostEqual(actual[0], x)
                    self.assertAlmostEqual(actual[1], y)
            renderer.toggle_map_view()
        self.assertIsNone(renderer.map_world_at(65, 350))
        world.player.x = west - 1
        self.assertIsNone(renderer._play_map_bounds())
        self.assertFalse(renderer.map_full_view)
        self.assertIsNotNone(renderer.map_world_at(65, 350))

    def test_shop_terminal_has_local_detail_and_preserves_full_map_waypoint_coordinates(self):
        renderer = Renderer.__new__(Renderer)
        renderer.delivery = world = main.DeliveryWorld()
        renderer.map_full_view = False
        self.assertTrue(world.select_playable_contract(4))
        self.assertTrue(world.skip_route_sequence())
        x, y = world.player.x, world.player.y = main.SHOP_TERMINAL_STOP.position
        for bounds in (main.SHOP_TERMINAL_MAP_AREA, None):
            with self.subTest(bounds=bounds):
                self.assertEqual(renderer._play_map_bounds(), bounds)
                left, bottom, scale = renderer._map_layout(*main.PLAY_MAP_VIEWPORT, world_bounds=bounds)
                cursor = left + x * scale, main.WINDOW_HEIGHT - 1 - (bottom + y * scale)
                point_x, point_y = renderer.map_world_at(*cursor)
                self.assertAlmostEqual(point_x, x)
                self.assertAlmostEqual(point_y, y)
                renderer.toggle_map_view()

    def test_player_heading_draws_last_at_the_position_shared_with_a_map_pin(self):
        renderer = Renderer.__new__(Renderer)
        renderer.map_icons = None
        world = renderer.delivery = main.DeliveryWorld()
        self.assertTrue(world.select_contract(3))
        self.assertTrue(world.skip_route_sequence())
        left, bottom, scale = renderer._map_layout(*main.PLAY_MAP_VIEWPORT)

        for parcel, point, pin_method in (
            ("waiting", world.pickup, "draw_map_truck"),
            ("carrying", world.contract.stops[0].position, "draw_map_pin"),
        ):
            with self.subTest(parcel=parcel):
                world.parcel = parcel
                world.player.x, world.player.y = point
                world.player.aim_angle = math.pi / 2
                x, y = left + point[0] * scale, bottom + point[1] * scale
                paint = Mock()
                renderer.font = paint.font

                def geometry(renderer, texture, vertices, count, indices, index_count):
                    self.assertEqual((count, index_count), (4, 6))
                    self.assertAlmostEqual(vertices[0].position.x, x, places=3)
                    self.assertAlmostEqual(vertices[0].position.y, main.WINDOW_HEIGHT - 1 - y - 10, places=3)
                    self.assertEqual(tuple((v.color.r, v.color.g, v.color.b, v.color.a) for v in vertices),
                                     ((*main.MAP_PLAYER, 255),) * count)
                    paint.heading()
                    return 0

                with (patch.object(main, "rectangle", paint.rectangle),
                      patch.object(main.p, "renderer", None, create=True),
                      patch.object(main.p, "draw_line", paint.line),
                      patch.object(main.p, "draw_circle", paint.circle),
                      patch.object(main.p, "SDL_RenderGeometry", side_effect=geometry),
                      patch.object(renderer, pin_method, paint.pin)):
                    renderer.draw_town_map(world.contract, *main.PLAY_MAP_VIEWPORT, world.player)
                self.assertTrue(any(mark.args[:2] == (x, y) for mark in paint.pin.call_args_list))
                self.assertEqual(paint.method_calls[-1], call.heading())


class PuzzleMarkerTests(unittest.TestCase):
    def test_puzzle_dots_follow_gate_cooldown_and_bridge_progress(self):
        world = main.DeliveryWorld()
        for number, expected in ((1, {"G"}), (2, {"B", "P"}), (4, {"S", "B", "N", "K"})):
            with self.subTest(number=number):
                self.assertTrue(world.select_playable_contract(number))
                self.assertTrue(world.skip_route_sequence())
                self.assertEqual(main.puzzle_markers(world), {})
                world.player.x, world.player.y = world.pickup
                self.assertTrue(world.interact())
                self.assertEqual(set(main.puzzle_markers(world)), expected)
                if number == 2:
                    world.player.x, world.player.y = world.warehouse_power_nodes["power_lights"]
                    self.assertTrue(world.interact())
                    self.assertEqual(set(main.puzzle_markers(world)), {"B"})
        world.shutter_closed = True
        world.bus_broadcast_cooldown = 1
        world.bridge_puzzle.has_key = True
        self.assertEqual(set(main.puzzle_markers(world)), {"C"})
        world.bridge_puzzle.bridge_down = True
        self.assertEqual(main.puzzle_markers(world), {})
        world.bus_broadcast_cooldown = 0
        self.assertEqual(set(main.puzzle_markers(world)), {"B"})

    def test_gate_dot_ignores_its_own_wall_and_hides_behind_other_blockers(self):
        renderer = Renderer.__new__(Renderer)
        renderer.project = Mock(side_effect=[(640, 360), (600, 330)])
        renderer.ground_scale = Mock(return_value=.6)
        renderer.player_visual = SimpleNamespace(metadata={"display_height": 110}, display_scale=.6)
        renderer.draw_puzzle_dot = Mock()
        gate = NeighborhoodWall(90, 85, 20, 10, "iron-gate", height=38)
        target, origin = (100, 90), (100, 70)
        renderer.draw_world_puzzle_marker(target, origin, (gate,), gate)
        renderer.draw_puzzle_dot.assert_called_once_with(640, 410)
        renderer.draw_puzzle_dot.reset_mock()
        renderer.draw_world_puzzle_marker(target, origin, (gate, Wall(95, 75, 10, 5)), gate)
        renderer.draw_world_puzzle_marker(target, (100, 400), (gate,), gate)
        renderer.draw_puzzle_dot.assert_not_called()


class DepthOrderTests(unittest.TestCase):
    def test_prop_uses_ground_depth_and_precedes_characters_on_ties(self):
        prop = (365.0, 300.0)
        for player_y, zombie_y, kinds in (
            (301.0, 299.0, ["player", "prop", "zombie"]),
            (299.0, 301.0, ["zombie", "prop", "player"]),
            (300.0, 300.0, ["prop", "zombie", "player"]),
        ):
            with self.subTest(player_y=player_y, zombie_y=zombie_y):
                drawn = sorted_drawables(Player(y=player_y), [], Player(y=zombie_y), prop=prop)
                self.assertEqual([kind for kind, _ in drawn], kinds)

    def test_player_behind_in_front_and_on_wall_baseline(self):
        wall = Wall(400.0, 330.0, 220.0, 60.0)
        for player_y, kinds in (
            (331.0, ["player", "wall"]),
            (329.0, ["wall", "player"]),
            (330.0, ["wall", "player"]),
        ):
            player = Player(x=480.0, y=player_y)
            with self.subTest(player_y=player_y):
                drawn = sorted_drawables(player, [wall])
                self.assertIsInstance(drawn, list)
                self.assertEqual([kind for kind, _ in drawn], kinds)
                for kind, item in drawn:
                    self.assertIs(item, player if kind == "player" else wall)

    def test_wall_depth_uses_bottom_not_center_or_far_edge(self):
        wall = Wall(400.0, 330.0, 220.0, 60.0)
        player = Player(x=480.0, y=350.0)
        self.assertEqual(
            [kind for kind, _ in sorted_drawables(player, [wall])],
            ["player", "wall"],
        )

    def test_multiple_walls_follow_ground_depth(self):
        near = Wall(700.0, 50.0, 80.0, 240.0)
        far = Wall(20.0, 430.0, 70.0, 10.0)
        middle = Wall(300.0, 200.0, 40.0, 80.0)
        player = Player(x=480.0, y=350.0)
        drawn = sorted_drawables(player, [near, far, middle])
        expected = [("wall", far), ("player", player),
                    ("wall", middle), ("wall", near)]
        self.assertEqual(len(drawn), len(expected))
        for actual, wanted in zip(drawn, expected):
            self.assertEqual(actual[0], wanted[0])
            self.assertIs(actual[1], wanted[1])

    def test_sorting_does_not_mutate_player_walls_or_input_order(self):
        player = Player(x=480.0, y=350.0, aim_angle=0.7, moved=True)
        walls = [Wall(600.0, 200.0, 40.0, 80.0),
                 Wall(100.0, 430.0, 90.0, 20.0)]
        original_walls = walls.copy()
        player_before = asdict(player)
        walls_before = [asdict(wall) for wall in walls]

        first = sorted_drawables(player, walls)
        second = sorted_drawables(player, walls)

        self.assertEqual(asdict(player), player_before)
        self.assertEqual([asdict(wall) for wall in walls], walls_before)
        self.assertEqual(len(walls), len(original_walls))
        for actual, original in zip(walls, original_walls):
            self.assertIs(actual, original)
        self.assertEqual(first, second)


class SpriteGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))

    def test_metadata_matches_png_canvas_and_valid_clip_and_pivot(self):
        image_path = METADATA_PATH.parent / self.metadata["image"]
        with image_path.open("rb") as image:
            header = image.read(24)
        self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(header[12:16], b"IHDR")
        canvas = struct.unpack(">II", header[16:24])
        self.assertEqual(tuple(self.metadata["canvas_size"]), canvas)

        left, top, width, height = self.metadata["clip_topleft"]
        for value in (left, top, width, height):
            self.assertIsInstance(value, int)
        self.assertGreaterEqual(left, 0)
        self.assertGreaterEqual(top, 0)
        self.assertGreater(width, 0)
        self.assertGreater(height, 0)
        self.assertLessEqual(left + width, canvas[0])
        self.assertLessEqual(top + height, canvas[1])
        pivot_x, pivot_y = self.metadata["foot_pivot_topleft"]
        self.assertLessEqual(left, pivot_x)
        self.assertLessEqual(pivot_x, left + width)
        self.assertLessEqual(top, pivot_y)
        self.assertLessEqual(pivot_y, top + height)

    def test_longer_bat_keeps_body_sampling_and_draws_the_tip_flush_with_the_body_crop(self):
        bat_image = Mock(h=240)
        unarmed_image = Mock(h=240)
        with patch("player_visual.load_atlas", return_value=bat_image):
            visual = PlayerVisual()
        visual.display_scale = main.DELIVERY_CHARACTER_SCALE
        frame = self.metadata["frames"]["right"][0]
        visual.unarmed_images[frame["source"], False] = unarmed_image
        for foot_x in (60, 60.75):
            visual.draw(foot_x, 18, pose=("right", 0), unarmed=True)
            visual.draw(foot_x, 18, pose=("right", 0))
            body = bat_image.clip_draw.call_args.args
            self.assertEqual(body, unarmed_image.clip_draw.call_args.args)
            src_x, src_y, body_w, body_h, center_x, _, width, _ = body
            self.assertEqual(body_w, frame["body_clip_width"])
            strip = bat_image.clip_draw_to_origin.call_args.args
            self.assertEqual(strip[:4], (src_x + body_w, src_y, frame["clip_topleft"][2] - body_w, body_h))
            self.assertEqual(strip[4], int(center_x - width / 2) + int(width))
        unarmed_image.clip_draw_to_origin.assert_not_called()

    def test_top_left_png_pivot_lands_on_screen_ground_point(self):
        # The pivot is 20px from the clip's left, 25px from its bottom.
        rectangle = sprite_rect(123.0, 456.0, (10, 20, 80, 100), (30, 95), 50)
        for actual, expected in zip(rectangle, (113.0, 443.5, 40.0, 50.0)):
            self.assertAlmostEqual(actual, expected, places=9)

        clip = self.metadata["clip_topleft"]
        pivot = self.metadata["foot_pivot_topleft"]
        foot = world_to_screen(480.0, 180.0)
        left, bottom, width, height = sprite_rect(
            *foot, clip, pivot, self.metadata["display_height"],
        )
        source_left_fraction = (pivot[0] - clip[0]) / clip[2]
        source_bottom_fraction = (clip[1] + clip[3] - pivot[1]) / clip[3]
        self.assertAlmostEqual(left + width * source_left_fraction, foot[0], places=9)
        self.assertAlmostEqual(bottom + height * source_bottom_fraction, foot[1], places=9)

    def test_sample_display_size_preserves_source_aspect_ratio(self):
        clip = self.metadata["clip_topleft"]
        rectangle = sprite_rect(
            640.0, 198.0, clip, self.metadata["foot_pivot_topleft"],
            self.metadata["display_height"],
        )
        self.assertEqual(self.metadata["display_height"], 128)
        self.assertEqual(self.metadata["sampling"], "nearest")
        self.assertAlmostEqual(rectangle[3], 128.0, places=9)
        self.assertAlmostEqual(rectangle[2] / rectangle[3], clip[2] / clip[3], places=9)

    def test_ground_translation_moves_sprite_without_changing_size_or_metadata(self):
        clip = self.metadata["clip_topleft"].copy()
        pivot = self.metadata["foot_pivot_topleft"].copy()
        arguments_before = (clip.copy(), pivot.copy())
        first = sprite_rect(640.0, 198.0, clip, pivot, 128)
        second = sprite_rect(517.75, 289.5, clip, pivot, 128)
        self.assertAlmostEqual(second[0] - first[0], -122.25, places=9)
        self.assertAlmostEqual(second[1] - first[1], 91.5, places=9)
        self.assertEqual(first[2:], second[2:])
        self.assertEqual((clip, pivot), arguments_before)


if __name__ == "__main__":
    unittest.main()
