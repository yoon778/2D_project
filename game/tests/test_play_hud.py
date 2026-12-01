"""Delivery status, contextual prompts, pause pages and receipts."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, PropertyMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from delivery import DeliveryWorld, INTERACTION_RANGE
from one_way import OneWayWorld
import play_hud


class PlayHUDTests(unittest.TestCase):
    def setUp(self):
        self.world = DeliveryWorld()
        self.hud = play_hud.PlayHUD.__new__(play_hud.PlayHUD)
        self.hud.width, self.hud.height = 1280, 720
        self.hud._labels = {}
        self.hud._attack_label = None
        self.hud._waypoint_label = None
        self.hud.reset_delivery()
        self.hud._vitals = Mock()
        self.hud._objective = Mock()
        self.hud._notice = Mock()
        self.light = Mock()

    def test_normal_hud_keeps_status_without_drawn_actions_after_pickup(self):
        self.assertTrue(self.world.interact())
        with (patch.object(self.hud, "draw_action_prompt") as prompt,
              patch.object(self.hud, "_text") as text):
            self.hud.draw(self.world, self.light, self.world.next_stop, focused=True, alarm=False)
        self.hud._vitals.assert_called_once_with(self.world)
        self.hud._objective.assert_called_once_with(self.world)
        prompt.assert_not_called()
        text.assert_not_called()

    def test_one_way_hud_keeps_objective_without_automatic_route_advice(self):
        world = OneWayWorld()
        self.assertTrue(world.skip_route_sequence())
        world.player.x, world.player.y = world.pickup
        self.assertTrue(world.interact())
        shutter_x, shutter_y = world.timed_shutter_position

        for status, position, has_crowbar in (
            ("warning", (shutter_x - 60, shutter_y), False),
            ("blocked", (shutter_x - 60, shutter_y), False),
            ("closed", (shutter_x - 60, shutter_y), False),
            ("closed", world.pry_position, False),
            ("closed", world.pry_position, True),
        ):
            with self.subTest(status=status, position=position, has_crowbar=has_crowbar):
                world.shutter_status = status
                world.player.x, world.player.y = position
                world.has_crowbar = has_crowbar
                self.hud.draw(world, self.light, world.next_stop, focused=True, alarm=False)

        self.hud._notice.assert_not_called()
        self.hud._objective.assert_called_with(world)
        self.hud._vitals.assert_called_with(world)

    def test_health_bar_and_label_follow_actual_health_fraction(self):
        for hp, label, width in ((3, "100%", 180), (2, "67%", 120), (1, "33%", 60), (0, "0%", 0)):
            self.world.player_hp = hp
            with (self.subTest(hp=hp), patch.object(self.hud, "_text") as text,
                  patch.object(self.hud, "_keycap"), patch.object(play_hud, "panel"),
                  patch.object(play_hud, "fill") as fill):
                play_hud.PlayHUD._vitals(self.hud, self.world)
            self.assertIn(label, [call.args[0] for call in text.call_args_list])
            health_fills = [call.args[2] for call in fill.call_args_list if call.args[4] == (*play_hud.HEALTH, 255)]
            self.assertEqual(health_fills, [width] if width else [])

    def test_head_prompt_uses_y_up_and_shows_progress_in_one_badge(self):
        with (patch.object(self.hud, "_label", return_value=(None, 48, 24)),
              patch.object(self.hud, "_keycap") as cap, patch.object(self.hud, "_text") as text,
              patch.object(play_hud, "panel") as panel, patch.object(play_hud, "fill") as fill):
            self.hud.draw_action_prompt(640, 440, "E", "택배 수령 중", progress=.25)
        left, top, width, height = panel.call_args.args
        self.assertLessEqual(top + height, 719 - 440 - 9)
        self.assertLessEqual(abs(left + width / 2 - 640), 1)
        cap.assert_called_once_with("E", left + 5, top + 4, 60)
        text.assert_called_once_with("택배 수령 중", left + 73, top + 16, play_hud.BODY)
        self.assertEqual(fill.call_args_list[0].args[:4], (left + 5, top + 33, width - 10, 4))
        self.assertEqual(fill.call_args_list[1].args[:4], (left + 5, top + 33, round((width - 10) * .25), 4))

    def test_prompt_moves_to_one_side_when_head_is_too_close_to_top(self):
        with (patch.object(self.hud, "_label", return_value=(None, 46, 20)),
              patch.object(self.hud, "_keycap"), patch.object(self.hud, "_text"),
              patch.object(play_hud, "panel") as panel, patch.object(play_hud, "fill") as fill):
            for x in (15, 1265):
                self.hud.draw_action_prompt(x, 715, "F", "빈 병 줍기")
                left, top, width, height = panel.call_args.args
                self.assertTrue(left + width <= x - 28 or left >= x + 28)
                self.assertGreaterEqual(top, 8)
                self.assertLessEqual(left + width, 1280 - 8)
                self.assertLessEqual(top + height, 720 - 8)
        fill.assert_not_called()

    def test_pause_pages_show_navigation_controls_and_selected_volume(self):
        with (patch.object(self.hud, "_text") as text, patch.object(self.hud, "_keycap") as cap,
              patch.object(play_hud, "panel"), patch.object(play_hud, "receipt_rule"),
              patch.object(play_hud, "trace"), patch.object(play_hud, "fill") as fill):
            self.hud.draw_pause("main", 1, (100, 45, 0))
            labels = [call.args for call in text.call_args_list]
            self.assertEqual([entry[0] for entry in labels[1:7]], list(play_hud.PAUSE_MENU))
            self.assertEqual(labels[2][4], play_hud.STAMP)
            self.assertEqual(labels[7][0], "화면 맞춤")
            text.reset_mock()
            self.hud.draw_pause("main", 5, (100, 45, 0), integer_scale=True)
            labels = [call.args for call in text.call_args_list]
            self.assertEqual(labels[6][0], "화면 배율")
            self.assertEqual((labels[7][0], labels[7][4]), ("정수 배율", play_hud.STAMP))
            self.assertIn("Enter 배율 전환", labels[8][0])
            text.reset_mock()
            self.hud.draw_pause("controls", 0, (100, 45, 0))
            keys = {call.args[0] for call in cap.call_args_list}
            self.assertTrue({"W", "A", "S", "D", "F", "Q", "M", "E", "Shift", "Ctrl", "Esc", "R", "Space",
                             "1", "2", "3"} <= keys)
            self.assertIn("마우스 조준 · 좌클릭 배트", {call.args[0] for call in text.call_args_list})
            text.reset_mock()
            fill.reset_mock()
            self.hud.draw_pause("audio", 1, (100, 45, 0))
            self.assertTrue({"전체", "음악", "효과음", "100%", "45%", "0%"} <= {
                call.args[0] for call in text.call_args_list})
            self.assertTrue(any(call.args[2:] == (97, 8, (*play_hud.STAMP, 255))
                                for call in fill.call_args_list))

    def test_result_draws_stats_and_retry_releases_dynamic_count_label(self):
        self.world.result = "delivered"
        self.world.attack_count = 123
        with patch.object(self.hud, "_text") as text, patch.object(play_hud, "panel"), patch.object(play_hud, "fill"):
            self.hud.draw_result(self.world)
        labels = {args[0] for args, _ in text.call_args_list}
        self.assertTrue({"배달 성공", "계약", self.world.contract.name, "남은 체력", "100%", "공격 횟수", "123회",
                         "교전 없이 배달", "미달성", "Enter 같은 배송 재도전  ·  R 배달 선택  ·  Esc 종료"} <= labels)
        texture = object()
        key = ("123회", play_hud.BODY, play_hud.TEXT)
        self.hud._labels[key] = (texture, 40, 20)
        with patch.object(play_hud.p, "SDL_DestroyTexture") as destroy:
            self.hud.reset_delivery()
        self.assertNotIn(key, self.hud._labels)
        destroy.assert_called_once_with(texture)

    def test_three_stop_hud_shows_last_target_and_partial_result(self):
        self.world = DeliveryWorld(two_stop_unlocked=True)
        self.assertTrue(self.world.select_contract(2))
        self.assertTrue(self.world.interact())
        shop, rear_door, bus = self.world.contract.stops
        self.world.player.x, self.world.player.y = rear_door.position
        self.assertEqual(self.world.interaction_target, rear_door.position)
        self.assertTrue(self.world.interact())

        with patch.object(self.hud, "_text") as text, patch.object(play_hud, "panel"), patch.object(play_hud, "fill"):
            play_hud.PlayHUD._objective(self.hud, self.world)
            self.assertTrue({"1 / 3", "배송지 선택"} <= {args[0] for args, _ in text.call_args_list})
            self.world.player.x, self.world.player.y = shop.position
            self.assertTrue(self.world.interact())
            text.reset_mock()
            play_hud.PlayHUD._objective(self.hud, self.world)
            self.assertTrue({"2 / 3", bus.name} <= {args[0] for args, _ in text.call_args_list})
            text.reset_mock()
            self.world.player_hp = 0
            self.world.result = "defeated"
            self.hud.draw_result(self.world)
        labels = {args[0] for args, _ in text.call_args_list}
        self.assertTrue({"배달 실패", "0%", f"{shop.name} · 완료", f"{rear_door.name} · 완료", f"{bus.name} · 미완료"}
                        <= labels)

    def test_first_success_result_announces_new_contract(self):
        self.assertTrue(self.world.interact())
        for stop in self.world.contract.stops:
            self.world.player.x, self.world.player.y = stop.position
            self.assertTrue(self.world.interact())
        with patch.object(self.hud, "_text") as text, patch.object(play_hud, "panel"), patch.object(play_hud, "fill"):
            self.hud.draw_result(self.world)
        labels = {args[0] for args, _ in text.call_args_list}
        self.assertIn("새 계약 열림 · R에서 3번 선택", labels)

    def test_truck_route_objective_and_receipt_follow_all_deliveries(self):
        self.assertTrue(self.world.select_contract(3))

        def shown_text():
            with (patch.object(self.hud, "_text") as text, patch.object(play_hud, "panel"),
                  patch.object(play_hud, "fill"), patch.object(play_hud, "receipt_rule")):
                if self.world.result == "delivered":
                    self.hud.draw_result(self.world)
                else:
                    play_hud.PlayHUD._objective(self.hud, self.world)
            return {args[0] for args, _ in text.call_args_list}

        self.assertTrue({"트럭 도착 중", "Enter 건너뛰기"} <= shown_text())
        self.assertTrue(self.world.advance_route_sequence(self.world.route_sequence_duration))
        self.assertIn("트럭 정차 중", shown_text())
        self.assertTrue(self.world.advance_route_sequence(self.world.route_sequence_duration))
        self.assertIn("트럭에서 내리는 중", shown_text())
        self.assertTrue(self.world.skip_route_sequence())
        self.assertTrue({"트럭에서 택배 수령", "오른쪽 뒷문에서 E 길게"} <= shown_text())
        self.world.player.x, self.world.player.y = self.world.pickup
        self.assertTrue(self.world.interact())
        self.assertTrue({"배송지 선택", "0 / 3"} <= shown_text())
        shop, rear, bus = self.world.contract.stops
        self.world.player.x, self.world.player.y = rear.position
        self.assertTrue(self.world.interact())
        self.assertTrue({"배송지 선택", "1 / 3"} <= shown_text())
        self.world.player.x, self.world.player.y = bus.position
        self.assertTrue(self.world.interact())
        self.assertTrue({shop.name, "2 / 3"} <= shown_text())
        self.world.player.x, self.world.player.y = shop.position
        self.assertTrue(self.world.interact())
        self.assertTrue({"트럭으로 복귀", "3 / 3"} <= shown_text())
        self.world.player.x, self.world.player.y = self.world.contract.truck_door_position
        self.assertTrue(self.world.interact())
        self.assertIn("트럭 탑승 중", shown_text())
        self.assertTrue(self.world.advance_route_sequence(self.world.route_sequence_duration))
        self.assertIn("트럭 출차 중", shown_text())
        self.assertTrue(self.world.skip_route_sequence())
        self.assertTrue({"배달 성공", "출차 완료", f"{shop.name} · 완료", f"{rear.name} · 완료", f"{bus.name} · 완료"}
                        <= shown_text())

    def test_default_delivery_hud_keeps_playing_until_truck_departure(self):
        world = OneWayWorld()

        def shown_text():
            with (patch.object(self.hud, "_text") as text, patch.object(play_hud, "panel"),
                  patch.object(play_hud, "fill"), patch.object(play_hud, "receipt_rule")):
                if world.result == "delivered":
                    self.hud.draw_result(world)
                else:
                    play_hud.PlayHUD._objective(self.hud, world)
            return {call.args[0] for call in text.call_args_list}

        self.assertTrue(world.skip_route_sequence())
        world.player.x, world.player.y = world.pickup
        self.assertTrue(world.interact())
        stop = world.contract.stops[0]
        self.assertIn(stop.name, shown_text())
        world.player.x, world.player.y = stop.position
        self.assertTrue(world.interact())

        with patch.object(OneWayWorld, "return_blocked", new_callable=PropertyMock, return_value=True):
            outside = shown_text()
            self.assertTrue({"트럭으로 복귀", "배송 완료", "1 / 1"} <= outside)
            self.assertFalse(any(label.endswith("E 길게") for label in outside))
            self.assertNotIn("추격 중", outside)
            self.assertNotIn("배달 성공", outside)

            world.player.x, world.player.y = world.contract.truck_door_position
            self.assertIn("추격 중", shown_text())
            self.assertIsNone(world.interaction_candidate)

        self.assertEqual(world.interaction_candidate, "board_truck")
        self.assertFalse(any(label.endswith("E 길게") for label in shown_text()))
        self.assertTrue(world.interact())
        self.assertTrue({"트럭 탑승 중", "Enter 건너뛰기"} <= shown_text())
        self.assertTrue(world.advance_route_sequence(world.route_sequence_duration))
        self.assertTrue({"트럭 출차 중", "Enter 건너뛰기"} <= shown_text())
        self.assertTrue(world.skip_route_sequence())
        self.assertTrue({"배달 성공", "출차 완료"} <= shown_text())

    def test_shop_return_guidance_matches_truck_boarding(self):
        world = self.world
        self.assertTrue(world.select_playable_contract(4))
        self.assertTrue(world.skip_route_sequence())
        world.player.x, world.player.y = world.pickup
        self.assertTrue(world.interact())
        for stop in world.contract.stops:
            world.player.x, world.player.y = stop.position
            self.assertTrue(world.interact())

        door_x, door_y = world.contract.truck_door_position
        enemy = world.zombies[0]
        enemy.x, enemy.y = door_x, door_y + 44
        for player, state, can_board, expected in (
            ((door_x, door_y), "chase", False, "추격 중 · 뒤 모퉁이로"),
            ((door_x + INTERACTION_RANGE + 1, door_y), "investigate", False, "트럭 문 앞으로 이동"),
            ((door_x, door_y), "investigate", True, "탑승 가능 · E 길게"),
        ):
            with self.subTest(expected=expected):
                world.player.x, world.player.y = player
                enemy.state = state
                self.assertEqual(world.can_board_truck(), can_board)
                with patch.object(self.hud, "_text") as text, patch.object(play_hud, "panel"):
                    play_hud.PlayHUD._objective(self.hud, world)
                self.assertIn(expected, [call.args[0] for call in text.call_args_list])

    def test_shop_return_guidance_follows_the_last_delivered_stop_and_bridge_state(self):
        world = self.world
        for last, expected in ((play_hud.SHOP_STOP, "상점 순찰을 피해 복귀"),
                               (play_hud.MANAGEMENT_STOP, "다리 닫힘 · 동쪽 우회")):
            with self.subTest(last=last):
                self.assertTrue(world.select_playable_contract(4))
                self.assertTrue(world.skip_route_sequence())
                world.player.x, world.player.y = world.pickup
                self.assertTrue(world.interact())
                order = (*(stop for stop in world.contract.stops if stop is not last), last)
                for stop in order:
                    world.player.x, world.player.y = stop.position
                    self.assertTrue(world.interact())
                self.assertEqual(play_hud.truck_return_guidance(world)[0], expected)
                if last is play_hud.MANAGEMENT_STOP:
                    world.bridge_puzzle.bridge_down = True
                    self.assertEqual(play_hud.truck_return_guidance(world)[0], "열어둔 다리로 복귀")

    def test_waypoint_arrow_uses_screen_direction_and_hides_on_focus_loss(self):
        with (patch.object(play_hud, "panel"), patch.object(play_hud, "trace") as trace,
              patch.object(self.hud, "_text") as text):
            for direction, head in (((10, 0), (8, 0)), ((0, -10), (0, -8)), ((10, 6), (7, 4))):
                self.hud.draw(self.world, self.light, self.world.next_stop, focused=True, alarm=False,
                              waypoint_direction=direction)
                self.assertEqual(trace.call_args.args[2][1], head)
                self.assertEqual(text.call_args.args[0], "경유지 1 방향")
            trace.reset_mock()
            self.hud.draw(self.world, self.light, self.world.next_stop, focused=False, alarm=False,
                          waypoint_direction=(0, -10))
            trace.assert_not_called()
