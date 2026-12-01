import json
import re
import unittest
from pathlib import Path

import helpers

from common import load_challenges, load_group, read_jsonl


class TestConfigConsistency(unittest.TestCase):
    def test_yaml_view_matches_json_source(self):
        """challenges.yaml 是给人看的视图，必须和 json 的挑战数量一致。"""
        yaml_text = (helpers.ROOT / "config/challenges.yaml").read_text(encoding="utf-8")
        y_ids = re.findall(r"^\s+- id: (C\d{1,2}[A-Z]?)", yaml_text, re.M)
        j_ids = [c["id"] for c in load_challenges()["challenges"]]
        self.assertEqual(y_ids, j_ids)

    def test_every_challenge_has_keywords_and_patterns(self):
        for c in load_challenges()["challenges"]:
            self.assertTrue(c["keywords"], f"{c['id']} 没有关键词")
            self.assertTrue(c["file_patterns"], f"{c['id']} 没有文件模式")

    def test_group_has_20_students_and_2_teachers(self):
        g = load_group()
        self.assertEqual(len(g["students"]), 20)
        self.assertEqual(len(g["teacher"]), 2)
        ids = [s["wechat_id"] for s in g["students"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_raw_sample_has_no_label_leakage(self):
        """原始数据里不能带 gold 字段，否则分类器等于开卷考试。"""
        raw = read_jsonl(helpers.ROOT / "sample_data/raw_messages.jsonl")
        for row in raw:
            self.assertNotIn("gold", row)
            self.assertNotIn("label", row)

    def test_hard_testset_labels_are_valid(self):
        allowed = {"submission", "announcement", "question", "answer", "resource", "discussion", "social"}
        rows = read_jsonl(helpers.ROOT / "sample_data/hard_testset.jsonl")
        self.assertEqual(len(rows), 53)
        for r in rows:
            self.assertIn(r["label"], allowed)
            self.assertIn("msg_id", r)
        self.assertEqual(len({r["msg_id"] for r in rows}), len(rows), "msg_id 有重复")


if __name__ == "__main__":
    unittest.main()
