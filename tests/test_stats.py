import json
import tempfile
import unittest
from pathlib import Path

from tiktok_live_monitor.jsonlog import JsonlLog, write_summary
from tiktok_live_monitor.stats import Session


class SessionTests(unittest.TestCase):
    def test_viewer_peak_updates_only_when_the_count_changes(self) -> None:
        session = Session("demo")
        self.assertTrue(session.record_viewers(10))
        self.assertFalse(session.record_viewers(10))
        self.assertTrue(session.record_viewers(7))
        self.assertEqual(session.viewers, 7)
        self.assertEqual(session.peak_viewers, 10)

    def test_gift_streak_is_counted_once_at_the_end(self) -> None:
        session = Session("demo")
        self.assertFalse(
            session.record_gift(streaking=True, repeat_count=2, diamond_count=1, key="a")
        )
        self.assertTrue(
            session.record_gift(streaking=False, repeat_count=5, diamond_count=1, key="a")
        )
        self.assertEqual(session.gifts, 1)
        self.assertEqual(session.gift_pieces, 5)
        self.assertEqual(session.diamonds, 5)
        self.assertEqual(session.unique_users, 1)

    def test_likes_keep_reported_sum_and_room_total(self) -> None:
        session = Session("demo")
        session.record_like(3, 100, "a")
        session.record_like(4, 90, "b")
        snapshot = session.snapshot()
        self.assertEqual(snapshot["likes_reported"], 7)
        self.assertEqual(snapshot["like_room_total"], 100)
        self.assertEqual(snapshot["unique_users"], 2)
        self.assertEqual(snapshot["duration_seconds"], 0)

    def test_duration_starts_when_the_room_connects(self) -> None:
        session = Session("demo")
        session.mark_connected("99", "live")
        session.mark_ended()
        snapshot = session.snapshot()
        self.assertEqual(snapshot["room_id"], "99")
        self.assertEqual(snapshot["room_title"], "live")
        self.assertGreaterEqual(snapshot["duration_seconds"], 0)
        self.assertIsNotNone(snapshot["ended_at"])


class JsonLogTests(unittest.TestCase):
    def test_jsonl_and_summary_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            log_path = root / "events.jsonl"
            summary_path = root / "summary.json"
            log = JsonlLog(log_path)
            log.write({"type": "comment", "text": "你好"})
            log.close()
            write_summary(summary_path, {"unique_id": "demo", "comments": 1})

            line = json.loads(log_path.read_text(encoding="utf-8"))
            summary = json.loads(summary_path.read_text(encoding="utf-8"))

        self.assertEqual(line["type"], "comment")
        self.assertEqual(line["text"], "你好")
        self.assertIn("ts", line)
        self.assertEqual(summary["unique_id"], "demo")


if __name__ == "__main__":
    unittest.main()
