"""Verify SDL desktop fullscreen, aspect ratio, and scaled pointer events."""
import ctypes
import math
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pico2d.pico2d as p

import display
import main
from combat import Attack, Zombie
from combat_visual import CombatVisual
from contract_selection import contract_card_at
from core import Wall
from flashlight import Flashlight
from locomotion import _DIRECTIONS
from one_way import OneWayWorld
from one_way_layout import WAREHOUSE_BUS_STOP
from play_hud import SAFE_GREEN


SHELTER_CARD_POINT = (230, 363)


class FullscreenTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
                                     SDL_RENDER_DRIVER="software"))
        if p.SDL_WasInit(p.SDL_INIT_VIDEO):
            self.assertEqual(p.SDL_GetCurrentVideoDriver(), b"dummy")
        self.addCleanup(p.close_canvas)
        p.open_canvas(1280, 720)
        self.addCleanup(display.close)
        self.assertEqual(p.SDL_GetCurrentVideoDriver(), b"dummy")
        self.assertTrue(p.renderer, p.SDL_GetError())

    def test_fullscreen_uses_desktop_mode_and_keeps_canvas_coordinates(self):
        monitor = p.SDL_GetWindowDisplayIndex(p.window)
        before, after = p.SDL_DisplayMode(), p.SDL_DisplayMode()
        self.assertEqual(p.SDL_GetCurrentDisplayMode(monitor, ctypes.byref(before)), 0)

        display.configure(fullscreen=True)

        fullscreen = p.SDL_WINDOW_FULLSCREEN_DESKTOP
        self.assertEqual(p.SDL_GetWindowFlags(p.window) & fullscreen, fullscreen)
        self.assertEqual(p.SDL_GetCurrentDisplayMode(monitor, ctypes.byref(after)), 0)
        self.assertEqual((after.w, after.h), (before.w, before.h))
        width, height = ctypes.c_int(), ctypes.c_int()
        p.SDL_RenderGetLogicalSize(p.renderer, ctypes.byref(width), ctypes.byref(height))
        self.assertEqual((width.value, height.value), (1280, 720))

    def test_resized_viewports_letterbox_and_preserve_contract_clicks(self):
        display.configure(fullscreen=False)
        for width, height in ((1600, 900), (960, 600), (2560, 1080), (900, 1200)):
            with self.subTest(output=(width, height)):
                p.SDL_SetWindowSize(p.window, width, height)
                p.SDL_PumpEvents()
                xscale, yscale = ctypes.c_float(), ctypes.c_float()
                p.SDL_RenderGetScale(p.renderer, ctypes.byref(xscale), ctypes.byref(yscale))
                self.assertAlmostEqual(xscale.value, min(width / 1280, height / 720), places=5)
                self.assertAlmostEqual(xscale.value, yscale.value)

                x, y = ctypes.c_int(), ctypes.c_int()
                logical_x, logical_y = SHELTER_CARD_POINT
                p.SDL_RenderLogicalToWindow(p.renderer, logical_x, logical_y, ctypes.byref(x), ctypes.byref(y))
                click = self.push_pointer(p.SDL_MOUSEBUTTONDOWN, x.value, y.value)
                self.assertEqual(contract_card_at(*display.cursor_in_canvas(*click)), 2)
                self.assertAlmostEqual(click[0], logical_x, delta=2)
                self.assertAlmostEqual(click[1], logical_y, delta=2)

                has_bars = width * 720 != height * 1280
                motion = self.push_pointer(p.SDL_MOUSEMOTION, 0, 0)
                self.assertEqual(display.cursor_in_canvas(*motion), None if has_bars else (0, 0))

                samples = self.render_pixels(
                    lambda: display.clear((36, 50, 63)),
                    p.SDL_Rect(width // 2, height // 2, 1, 1), p.SDL_Rect(0, 0, 1, 1))
                self.assertEqual(samples, [[0xFF24323F], [0xFF000000 if has_bars else 0xFF24323F]])
                self.assertEqual(self.read_cursor_at(x.value, y.value), click)
                self.assertEqual(self.read_cursor_at(0, 0), None if has_bars else (0, 0))

    def test_integer_pixels_center_at_1080p_double_at_1440p_and_fit_small_output(self):
        display.configure(fullscreen=False, integer_scale=True)

        def draw_canvas():
            display.clear((36, 50, 63))
            p.SDL_SetRenderDrawColor(p.renderer, 255, 255, 255, 255)
            p.SDL_RenderDrawPoint(p.renderer, 0, 0)

        for width, height, left, top, scale in (
            (1920, 1080, 320, 180, 1),
            (2560, 1440, 0, 0, 2),
            (960, 540, 0, 0, 0.75),
            (1920, 1080, 320, 180, 1),
        ):
            with self.subTest(output=(width, height)):
                p.SDL_SetWindowSize(p.window, width, height)
                list(main.poll_events())
                right = left + round(1280 * scale)
                bottom = top + round(720 * scale)
                first_pixel = p.SDL_Rect(left, top, 3, 1)
                last_pixel = p.SDL_Rect(right - 1, bottom - 1, 1, 1)
                top_left = p.SDL_Rect(0, 0, 1, 1)
                row, edge, corner = self.render_pixels(draw_canvas, first_pixel, last_pixel, top_left)
                self.assertTrue(display.integer_scale_enabled())
                self.assertEqual(edge, [0xFF24323F])
                if scale >= 1:
                    self.assertEqual(row, [0xFFFFFFFF] * scale + [0xFF24323F] * (3 - scale))
                if left:
                    self.assertEqual(corner, [0xFF000000])
                    self.assertIsNone(self.read_cursor_at(left - 1, top))
                    self.assertIsNone(self.read_cursor_at(right, bottom - 1))
                    for physical, logical in (((left, top), (0, 0)),
                                              ((right - 1, bottom - 1), (1279, 719))):
                        self.assertEqual(self.read_cursor_at(*physical), logical)
                        self.assertEqual(self.push_pointer(p.SDL_MOUSEBUTTONDOWN, *physical), logical)
                x = left + round(SHELTER_CARD_POINT[0] * scale)
                y = top + round(SHELTER_CARD_POINT[1] * scale)
                click = self.push_pointer(p.SDL_MOUSEBUTTONDOWN, x, y)
                self.assertEqual(contract_card_at(*click), 2)
                self.assertEqual(self.read_cursor_at(x, y), click)

        display.set_integer_scale(False)
        self.assertFalse(display.integer_scale_enabled())
        left, right = self.render_pixels(lambda: display.clear((36, 50, 63)),
                                         p.SDL_Rect(0, 0, 1, 1), p.SDL_Rect(1919, 1079, 1, 1))
        self.assertEqual((left, right), ([0xFF24323F], [0xFF24323F]))

    def test_scaled_output_preserves_adjacent_one_pixel_clip_rows(self):
        display.configure(fullscreen=False)

        def draw_light_band():
            display.clear()
            p.SDL_SetRenderDrawColor(p.renderer, 255, 255, 255, 255)
            # Lighting uses adjacent one-pixel-high strips to clip the silhouette.
            for y in range(200, 520):
                clip = p.SDL_Rect(0, y, 1280, 1)
                p.SDL_RenderSetClipRect(p.renderer, ctypes.byref(clip))
                p.SDL_RenderFillRect(p.renderer, None)
            p.SDL_RenderSetClipRect(p.renderer, None)

        for width, height in ((1920, 1080), (960, 540)):
            with self.subTest(output=(width, height)):
                p.SDL_SetWindowSize(p.window, width, height)
                p.SDL_PumpEvents()
                column, = self.render_pixels(draw_light_band, p.SDL_Rect(width // 2, 0, 1, height))
                first, end = 200 * height // 720, 520 * height // 720
                self.assertEqual(column[:first], [0xFF000000] * first)
                self.assertEqual(column[first:end], [0xFFFFFFFF] * (end - first))
                self.assertEqual(column[end:], [0xFF000000] * (height - end))

    def test_warehouse_surfaces_follow_light_and_dirt_path_stays_visible_behind_bus_stop(self):
        display.configure(fullscreen=False)
        world = OneWayWorld()
        world.skip_route_sequence()
        renderer = main.Renderer()
        self.addCleanup(renderer.close)
        renderer.combat = renderer.delivery = world
        renderer.load_neighborhood()
        origin, metal, dirt = (3885, 2133), (3990, 2075), (3990, 2192)
        world.player.x, world.player.y = origin
        renderer.follow(world.player)

        def region(point):
            x, y = renderer.project(*point)
            return p.SDL_Rect(round(x), main.WINDOW_HEIGHT - 1 - round(y), 1, 1)

        def draw_ground(walls):
            display.clear()
            light = Flashlight(origin, 0, walls, world.world_size)
            renderer.draw_ground_light(light, light.outline(), (110, 110, 110), (0, 0, 0), feathered=True)

        metal_pixel, dirt_pixel, dark = self.render_pixels(
            lambda: draw_ground(()), region(metal), region(dirt), region((3800, 2112)))
        self.assertGreater(metal_pixel[0] & 0xFF, (metal_pixel[0] >> 16) & 0xFF)
        self.assertGreater((dirt_pixel[0] >> 16) & 0xFF, dirt_pixel[0] & 0xFF)
        self.assertEqual(dark, [0xFF000000])
        blocked, still_lit = self.render_pixels(
            lambda: draw_ground((Wall(3960, 2050, 9, 51),)), region(metal), region(dirt))
        self.assertEqual(blocked, dark)
        self.assertEqual(still_lit, dirt_pixel)

        world.player.x, world.player.y = (3940, 2192)
        renderer.follow(world.player)
        bus_stop = next(wall for wall in world.walls if (wall.x, wall.y) == WAREHOUSE_BUS_STOP)
        aim = (4100, 2192)
        draw_scene = lambda: renderer.draw(world.player, world.walls, aim)
        self.assertEqual(self.render_pixels(draw_scene, region(dirt)), [dark])
        renderer.update_building_fades(world.player, world.walls, main.BUILDING_FADE_OUT)
        self.assertEqual(renderer.building_opacity(bus_stop), 0.0)
        visible, = self.render_pixels(draw_scene, region(dirt))
        self.assertGreater((visible[0] >> 16) & 0xFF, 50)
        beam = renderer.prepare_light(world.player, world.walls, (3940, 2075)).lights[0]
        self.assertFalse(beam.contains((3940, 2075)))
        world.player.x, world.player.y = (3885, 2075)
        renderer.update_building_fades(world.player, world.walls, main.BUILDING_FADE_IN)
        self.assertEqual(renderer.building_opacity(bus_stop), 1.0)

    def test_one_way_routes_are_on_the_map_and_the_signal_stays_in_the_world(self):
        display.configure(fullscreen=False)
        world = OneWayWorld()
        world.skip_route_sequence()
        world.player.x, world.player.y = world.pickup
        self.assertTrue(world.interact())
        # Moving sprites may legitimately cover the paint at a sample point.
        world.zombies.clear()
        renderer = main.Renderer()
        self.addCleanup(renderer.close)
        renderer.combat = renderer.delivery = world
        renderer.load_neighborhood()

        def capture(position, elapsed, aim=None):
            world.player.x, world.player.y = position
            world.elapsed_play_time = elapsed
            renderer.follow(world.player)
            renderer.update_building_fades(world.player, world.walls, main.BUILDING_FADE_OUT)
            aim = (position[0] - 150, position[1]) if aim is None else aim
            regions = []
            for ground, height in (((3918, 2075), 0), ((3950, 2075), 0),
                                   ((3885, 2120), 0), ((3885, 2149), 0),
                                   ((3903, 2062), 23), ((3903, 2062), 13)):
                x, y = renderer.project(*ground)
                regions.append(p.SDL_Rect(round(x), main.WINDOW_HEIGHT - 1 - round(y + height), 1, 1))
            return [((sample >> 16) & 255, (sample >> 8) & 255, sample & 255) for (sample,) in
                    self.render_pixels(lambda: renderer.draw(world.player, world.walls, aim), *regions)]

        entry = (3850, 2075)
        amber, old_blue, off = (255, 182, 78), (108, 209, 230), (76, 70, 61)
        self.assertEqual(capture((3800, 2075), 4.8)[-2:], [amber, off])
        workshop = next(wall for wall in world.walls if (wall.x, wall.y) == (3825, 1930))
        self.assertEqual(renderer.building_opacity(workshop), 0.0)
        self.assertTrue(main.wall_blocks((3850, 2075), (3850, 1910), workshop))
        for elapsed, lights in ((4.79, [off, off]), (4.8, [amber, off]), (5, [off, off]),
                                (6, [off, SAFE_GREEN]), (10, [off, off])):
            with self.subTest(elapsed=elapsed):
                samples = capture(entry, elapsed)
                self.assertEqual(samples[-2:], lights)
                for sample, old_mark in zip(samples[:4], (amber, amber, old_blue, old_blue)):
                    self.assertNotEqual(sample, old_mark)
        with (patch.object(renderer.play_hud, "_text", wraps=renderer.play_hud._text) as hud_text,
              patch.object(renderer.font, "draw", wraps=renderer.font.draw) as world_text):
            capture(entry, 4.8, aim=world.generator_position)
            capture((3725, 1945), 4.8, aim=world.pry_position)
            world.shutter_status = "closed"
            capture((3725, 1850), 4.8, aim=world.timed_shutter_position)
            world.bottle_pickups.clear()
            capture(world.shelter_listen_point, 4.8)
            capture(world.weapon_pickup, 4.8)
        labels = [call.args[0] for call in hud_text.call_args_list] + [call.args[2] for call in world_text.call_args_list]
        self.assertIn("쇠지렛대 줍기", labels)
        guide_words = ("철판", "흙길", "발전기", "우회", "큰길", "개방 소음", "유인", "지나가면 잠행")
        self.assertFalse([label for label in labels if any(word in label for word in guide_words)])
        for hidden in ((3930, 2182), (3755, 2075)):
            with self.subTest(hidden=hidden):
                self.assertNotEqual(capture(hidden, 4.8)[-2], amber)

        with patch.object(renderer.font, "draw", wraps=renderer.font.draw) as map_text:
            self.render_pixels(lambda: renderer.draw_map(world.player))
        map_labels = [call.args[2] for call in map_text.call_args_list]
        self.assertIn("철판길", map_labels)
        self.assertIn("흙길", map_labels)

    def test_return_map_and_nearby_controls_show_the_service_power_and_gate(self):
        display.configure(fullscreen=False)
        world = OneWayWorld()
        world.skip_route_sequence()
        world.player.x, world.player.y = world.pickup
        self.assertTrue(world.interact())
        renderer = main.Renderer()
        self.addCleanup(renderer.close)
        renderer.combat = renderer.delivery = world
        renderer.load_neighborhood()

        def capture_map():
            with (patch.object(renderer.font, "draw", wraps=renderer.font.draw) as labels,
                  patch.object(renderer, "draw_map_route", wraps=renderer.draw_map_route) as paths):
                self.render_pixels(lambda: renderer.draw_map(world.player))
            return [call.args[2] for call in labels.call_args_list], [call.args[0] for call in paths.call_args_list]

        gate = world.return_service_gate
        labels, paths = capture_map()
        self.assertIn("정비 통로 · 잠김", labels)
        self.assertIn("정비문 전원 · 꺼짐", labels)
        self.assertNotIn(world.return_route, paths)
        self.assertIn(gate, renderer.map_walls_for(world.contract))

        def hold_control_at(position, expected_label):
            world.player.x, world.player.y = position
            renderer.follow(world.player)
            with patch.object(renderer.play_hud, "draw_action_prompt", wraps=renderer.play_hud.draw_action_prompt) as prompt:
                self.render_pixels(lambda: renderer.draw(world.player, world.walls, position))
            self.assertEqual(prompt.call_args.args[2:4], ("E", expected_label))
            self.assertTrue(world.update_interaction(.70, held=True, pressed=True, moving=False, damaged=False))

        hold_control_at(world.return_power_position, "정비문 전원 켜기 · 길게")
        self.assertIn("정비문 전원 · 켜짐", capture_map()[0])

        def light_reaches_across_the_passage():
            x, y = world.return_service_position
            world.player.x, world.player.y = x - 36, y
            target = (x + 52, y)
            renderer.follow(world.player)
            return renderer.prepare_light(world.player, world.walls, target).lights[0].contains(target)

        self.assertFalse(light_reaches_across_the_passage())

        world.player.x, world.player.y = world.destination
        self.assertTrue(world.interact())
        self.assertEqual(world.mission_phase, "returning")
        labels, paths = capture_map()
        self.assertIn("정비 통로 · 열림", labels)
        self.assertIn("복귀 트럭", labels)
        self.assertIn(world.return_route, paths)
        self.assertNotIn(gate, renderer.map_walls_for(world.contract))
        self.assertTrue(light_reaches_across_the_passage())

        hold_control_at(world.return_close_position, "정비문 닫기 · 길게")
        labels, paths = capture_map()
        self.assertIn("정비 통로 · 닫힘", labels)
        self.assertIn("정비문 전원 · 켜짐", labels)
        self.assertNotIn(world.return_route, paths)
        self.assertFalse(light_reaches_across_the_passage())

    def test_one_way_renderer_tracks_picked_up_and_swapped_weapons(self):
        display.configure(fullscreen=False)
        world = OneWayWorld()
        self.assertTrue(world.skip_route_sequence())
        renderer = main.Renderer()
        self.addCleanup(renderer.close)
        renderer.combat = renderer.delivery = world
        renderer.player_visual.load_delivery_sprites()
        renderer.combat_visual.load_empty_hands()
        renderer.player_visual.load_crowbar_sprites()
        renderer.combat_visual.load_crowbar_sprites()
        renderer.load_neighborhood()
        world.zombies.clear()

        def render():
            renderer.follow(world.player)
            aim = (world.player.x + 80, world.player.y - 80)
            self.render_pixels(lambda: renderer.draw(world.player, world.walls, aim))

        with (patch.object(renderer.player_visual, "draw", wraps=renderer.player_visual.draw) as movement,
              patch.object(renderer.combat_visual, "draw_attack", wraps=renderer.combat_visual.draw_attack) as attack):
            render()
            self.assertEqual(movement.call_args.kwargs, {"empty_handed": True})
            world.player.x, world.player.y = world.pickup
            self.assertTrue(world.interact())
            world.player.x, world.player.y = world.weapon_pickup
            self.assertTrue(world.pick_up_weapon())
            angle = -math.pi / 4
            world.player.aim_angle = angle
            for dx, dy, sprinting in ((0, 0, False), (3, -3, False), (7, -7, True)):
                with self.subTest(sprinting=sprinting, displacement=dx):
                    renderer.player_visual.update(angle, dx, dy, sprinting=sprinting)
                    render()
                    self.assertEqual(movement.call_args.kwargs, {"empty_handed": False, "crowbar": True})
                    self.assertEqual(renderer.player_visual.sprinting, sprinting)

            renderer.player_visual.update(angle, 0, 0)
            self.assertTrue(world.start_attack("front_right", stationary_swing=True))
            world.attack.elapsed = world.attack.hit_time
            self.assertFalse(world.swap_weapon())
            render()
            self.assertTrue(attack.call_args.kwargs["crowbar"])
            self.assertFalse(attack.call_args.kwargs["empty_handed"])
            world.update(world.attack.duration)
            self.assertIsNone(world.attack)

            world.player.x, world.player.y = world.destination
            self.assertTrue(world.interact())
            render()
            self.assertEqual(movement.call_args.kwargs, {"empty_handed": True, "crowbar": True})
            self.assertTrue(world.swap_weapon())
            render()
            self.assertEqual(movement.call_args.kwargs, {"empty_handed": True})

    def test_eight_direction_stationary_strikes_render_gear_and_recovery(self):
        display.configure(fullscreen=False)
        visual = CombatVisual()
        self.addCleanup(visual.close)
        visual.display_scale = main.DELIVERY_CHARACTER_SCALE
        visual.load_empty_hands()
        visual.load_crowbar_sprites()
        visual.load_unarmed_sprites()
        foot_x, foot_y = 360, 240
        width, height = 124, 124
        rect = p.SDL_Rect(foot_x - width // 2, main.WINDOW_HEIGHT - foot_y - 100, width, height)
        background = 0xFF070B11
        foot_band = [row * width + x for row in range(97, 104) for x in range(44, 80)]

        def render(attack, elapsed, *, crowbar, empty):
            attack.elapsed = elapsed

            def draw():
                display.clear((7, 11, 17))
                active = visual.draw_attack(attack, foot_x, foot_y, crowbar=crowbar, empty_handed=empty)
                self.assertEqual(active, elapsed < attack.duration)

            pixels, = self.render_pixels(draw, rect)
            self.assertEqual([pixels[0], pixels[width - 1], pixels[-width], pixels[-1]], [background] * 4)
            return pixels

        for facing, angle in _DIRECTIONS:
            equipment_pixels = {}
            for item in ("bat", "crowbar", "unarmed"):
                for empty in (False, True):
                    with self.subTest(facing=facing, item=item, empty=empty):
                        unarmed = item == "unarmed"
                        options = {"crowbar": item == "crowbar", "empty": empty}
                        attack = Attack(angle, facing, stationary_swing=True, unarmed=unarmed)
                        self.assertEqual((attack.hit_time, attack.duration), (.16, .42) if unarmed else (.24, .66))
                        idle = render(attack, 0.0, **options)
                        contact = render(attack, attack.hit_time, **options)
                        equipment_pixels[item, empty] = contact
                        self.assertNotEqual(idle, contact)
                        self.assertTrue(any(idle[i] == contact[i] != background for i in foot_band))
                        self.assertEqual(visual.attack_frame_index(attack), 6)
                        recovery_time = .21 if unarmed else .33
                        follow = render(attack, recovery_time, **options)
                        self.assertNotEqual(follow, contact)
                        attack.landed = True
                        attack.hit_targets = (Zombie(0, 0),)
                        if not unarmed:
                            self.assertEqual(render(attack, .32, **options), contact)
                        recoil = render(attack, recovery_time, **options)
                        self.assertNotEqual(recoil, follow)
                        self.assertTrue(any(idle[i] == recoil[i] != background for i in foot_band))
                        self.assertEqual(render(attack, attack.duration - .001, **options), idle)
                        self.assertTrue(all(value == background for value in render(attack, attack.duration, **options)))

            with self.subTest(facing=facing):
                self.assertEqual(len({tuple(equipment_pixels[item, False]) for item in ("bat", "crowbar", "unarmed")}), 3)
                for item in ("bat", "crowbar", "unarmed"):
                    same_parcel_pixels = equipment_pixels[item, False] == equipment_pixels[item, True]
                    self.assertEqual(same_parcel_pixels, facing in ("back", "back_right"))

    def render_pixels(self, draw, *regions):
        samples = []

        def before_present():
            # SDL pixel reads clip to the viewport. Restore the full viewport
            # briefly to sample letterbox bars as well as the image itself.
            width, height = ctypes.c_int(), ctypes.c_int()
            p.SDL_RenderGetLogicalSize(p.renderer, ctypes.byref(width), ctypes.byref(height))
            self.assertEqual(p.SDL_RenderSetLogicalSize(p.renderer, 0, 0), 0)
            try:
                samples.extend(self.pixels(region) for region in regions)
            finally:
                self.assertEqual(p.SDL_RenderSetLogicalSize(p.renderer, width.value, height.value), 0)

        with patch.object(p, "update_canvas", side_effect=before_present) as present:
            with display.frame():
                draw()
            present.assert_called_once()
        return samples

    def push_pointer(self, event_type, x, y):
        event = p.SDL_Event()
        event.type = event_type
        point = event.motion if event_type == p.SDL_MOUSEMOTION else event.button
        point.windowID = p.SDL_GetWindowID(p.window)
        point.x, point.y = x, y
        p.SDL_FlushEvent(event_type)
        self.assertEqual(p.SDL_PushEvent(ctypes.byref(event)), 1)
        self.assertEqual(p.SDL_PeepEvents(ctypes.byref(event), 1, p.SDL_GETEVENT, event_type, event_type), 1)
        return point.x, point.y

    def read_cursor_at(self, x, y):
        def pointer_state(output_x, output_y):
            ctypes.cast(output_x, ctypes.POINTER(ctypes.c_int))[0] = x
            ctypes.cast(output_y, ctypes.POINTER(ctypes.c_int))[0] = y
            return 0

        with (patch.object(p, "SDL_GetMouseFocus", return_value=p.window),
              patch.object(p, "SDL_GetMouseState", side_effect=pointer_state)):
            return main.current_cursor()

    def pixels(self, rect):
        data = (ctypes.c_uint32 * (rect.w * rect.h))()
        self.assertEqual(p.SDL_RenderReadPixels(p.renderer, ctypes.byref(rect), p.SDL_PIXELFORMAT_ARGB8888,
                                                data, rect.w * 4), 0, p.SDL_GetError())
        return list(data)
