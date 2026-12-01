import unittest

import helpers

import classifier
from common import read_jsonl, load_group, teacher_ids
from wechat_bridge import build


GROUP = load_group()["group"]["name"]


class TestClassifier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.messages = build(read_jsonl(helpers.ROOT / "sample_data/raw_messages.jsonl"),
                             GROUP, teacher_ids())
        cls.out = classifier.run(cls.messages)

    def test_hard_testset_accuracy_above_70_percent(self):
        """验收标准：标注集准确率 > 70%。这里用的是独立手写的 53 条难例，不是训练模板。"""
        hard = classifier.run(read_jsonl(helpers.ROOT / "sample_data/hard_testset.jsonl"))
        metrics = classifier.evaluate(hard, str(helpers.ROOT / "sample_data/hard_testset.jsonl"))
        self.assertGreaterEqual(metrics["accuracy"], 0.70, metrics)
        self.assertEqual(metrics["n"], 53)

    def test_all_seven_labels_produced(self):
        labels = {m["intent"] for m in self.out}
        for lb in classifier.LABELS:
            self.assertIn(lb, labels, f"{lb} 一条都没分出来，规则大概率写死了")

    def test_submission_messages_point_to_a_challenge(self):
        subs = [m for m in self.out if m["intent"] == "submission"]
        self.assertGreaterEqual(len(subs), 5, "至少要有 5 个提交事件")
        for m in subs:
            self.assertTrue(m["content"].endswith((".md", ".pdf", ".zip", ".png", ".txt", ".csv")))

    def test_answer_is_linked_to_question(self):
        answers = [m for m in self.out if m["intent"] == "answer" and m.get("reply_to")]
        self.assertTrue(answers, "没有从 reply_to 里得到回答")
        by_id = {m["msg_id"]: m for m in self.out}
        for a in answers[:10]:
            parent = by_id.get(a["reply_to"])
            self.assertIsNotNone(parent)
            self.assertNotEqual(parent["sender"]["nickname"], a["sender"]["nickname"])

    def test_llm_without_config_raises_instead_of_guessing(self):
        import classifier as c
        with self.assertRaises(RuntimeError):
            c.classify_llm(self.messages[0])

    def test_confidence_in_range(self):
        for m in self.out:
            self.assertGreaterEqual(m["confidence"], 0.0)
            self.assertLessEqual(m["confidence"], 1.0)


if __name__ == "__main__":
    unittest.main()
