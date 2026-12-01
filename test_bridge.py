import unittest
from datetime import datetime

import helpers  # noqa: F401  (把仓库根加进 sys.path)

from schema_check import validate
from wechat_bridge import build, normalize_row, guess_type
from common import parse_ts, read_jsonl


class TestBridge(unittest.TestCase):
    def setUp(self):
        self.raw = read_jsonl(helpers.ROOT / "sample_data/raw_messages.jsonl")

    def test_output_has_at_least_100_messages(self):
        msgs = build(self.raw, "AI+X 实验班 Elite20｜2026 春季班", {"wxid_t01", "wxid_t02"})
        self.assertGreaterEqual(len(msgs), 100)

    def test_every_message_matches_schema(self):
        msgs = build(self.raw, "AI+X 实验班 Elite20｜2026 春季班", {"wxid_t01", "wxid_t02"})
        for m in msgs:
            errors = validate(m, helpers.ROOT / "schemas/message.schema.json")
            self.assertEqual(errors, [], f"{m['msg_id']} 不符合 schema：{errors}")

    def test_types_are_distinguished(self):
        msgs = build(self.raw, "AI+X 实验班 Elite20｜2026 春季班", {"wxid_t01", "wxid_t02"})
        types = {m["type"] for m in msgs}
        for t in ("text", "file", "link", "image", "voice", "system"):
            self.assertIn(t, types, f"缺少类型 {t}")

    def test_time_filter_is_inclusive(self):
        msgs = build(self.raw, "AI+X 实验班 Elite20｜2026 春季班", {"wxid_t01"},
                     since=parse_ts("2026-05-12T00:00:00+08:00"),
                     until=parse_ts("2026-05-12T23:59:59+08:00"))
        self.assertTrue(msgs)
        for m in msgs:
            self.assertTrue(m["timestamp"].startswith("2026-05-12"))

    def test_normalize_rejects_rows_without_sender(self):
        self.assertIsNone(normalize_row({"msg_id": "x1", "timestamp": "2026-05-01T10:00:00+08:00",
                                        "type": "text", "content": "广告位"}, "g", set()))

    def test_guess_type_from_media_ref(self):
        self.assertEqual(guess_type({"media_ref": "a/b/c.pdf", "content": ""}), "file")
        self.assertEqual(guess_type({"media_ref": "x.jpg", "content": ""}), "image")
        self.assertEqual(guess_type({"type": "link", "content": ""}), "link")

    def test_teacher_flag_from_config(self):
        msgs = build(self.raw, "AI+X 实验班 Elite20｜2026 春季班", {"wxid_t01", "wxid_t02"})
        teachers = [m for m in msgs if m["is_teacher"]]
        self.assertGreater(len(teachers), 0)
        self.assertTrue(all("老师" in m["sender"]["nickname"] for m in teachers))


if __name__ == "__main__":
    unittest.main()
