import unittest

from tiktok_live_monitor.cli import parse_args
from tiktok_live_monitor.util import normalize_unique_id, room_title, user_parts


class IdentityTests(unittest.TestCase):
    def test_username_forms(self) -> None:
        self.assertEqual(normalize_unique_id("@some.user"), "some.user")
        self.assertEqual(normalize_unique_id("some_user"), "some_user")
        self.assertEqual(
            normalize_unique_id("https://www.tiktok.com/@some.user/live?lang=en"),
            "some.user",
        )

    def test_rejects_blank_and_paths(self) -> None:
        for raw in ("", "@", "hello world", "https://example.com/@user"):
            with self.assertRaises(ValueError):
                normalize_unique_id(raw)

    def test_user_label_prefers_nickname_and_handle(self) -> None:
        class User:
            nickname = "Alice"
            unique_id = "alice"

        label, key = user_parts(User())
        self.assertEqual(label, "Alice (@alice)")
        self.assertEqual(key, "alice")
        self.assertEqual(user_parts(None), ("未知用户", None))

    def test_room_title_reads_nested_data(self) -> None:
        self.assertEqual(room_title({"data": {"title": " 今晚直播 "}}), "今晚直播")
        self.assertIsNone(room_title({"data": {"status": 2}}))


class ParseArgsTests(unittest.TestCase):
    def test_flags_and_url(self) -> None:
        config = parse_args(
            [
                "https://www.tiktok.com/@some.user/live",
                "--wait",
                "--no-likes",
                "--no-joins",
                "--quiet",
                "--no-color",
                "--interval",
                "15",
                "--stats-every",
                "0",
                "--proxy",
                "socks5://127.0.0.1:7890",
            ]
        )
        self.assertEqual(config.unique_id, "some.user")
        self.assertTrue(config.wait)
        self.assertFalse(config.show_likes)
        self.assertFalse(config.show_joins)
        self.assertTrue(config.show_comments)
        self.assertTrue(config.quiet)
        self.assertFalse(config.color)
        self.assertEqual(config.interval, 15)
        self.assertEqual(config.stats_every, 0)
        self.assertEqual(config.proxy, "socks5://127.0.0.1:7890")

    def test_interval_has_a_floor(self) -> None:
        with self.assertRaises(SystemExit):
            parse_args(["some.user", "--interval", "1"])


if __name__ == "__main__":
    unittest.main()
