import unittest

import helpers

import challenge_linker
import classifier
import qa_extractor
import submission_detector
from common import load_group, read_jsonl, teacher_ids
from wechat_bridge import build

GROUP = load_group()["group"]["name"]


def pipeline_messages():
    msgs = build(read_jsonl(helpers.ROOT / "sample_data/raw_messages.jsonl"), GROUP, teacher_ids())
    return challenge_linker.run(classifier.run(msgs))


class TestSubmissionDetector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.messages = pipeline_messages()
        cls.subs = submission_detector.detect(cls.messages, "2026-05-14T06:34:00+08:00")

    def test_detects_at_least_five_submissions(self):
        self.assertGreaterEqual(self.subs["stats"]["pairs_submitted"], 5)

    def test_matrix_keys_are_real_students(self):
        names = {s["name"] for s in load_group()["students"]}
        self.assertEqual(len(self.subs["students"]), 20)
        for name in self.subs["matrix"]:
            self.assertIn(name, names, f"{name} 不在群成员名单里（可能是解析出来的假名字）")
        for name in self.subs["students"]:
            self.assertIn(name, names)

    def test_complete_c8_submission_is_accepted(self):
        entry = self.subs["matrix"]["刘衡慧"]["C8"]
        self.assertEqual(entry["status"], "accepted")
        self.assertEqual(entry["completeness"], 1.0)
        self.assertEqual(len(entry["files"]), 5)

    def test_partial_c8_submission_is_flagged(self):
        entry = self.subs["matrix"]["赵艺涵"]["C8"]
        self.assertEqual(entry["status"], "needs_revision")
        self.assertGreater(len(entry["missing"]), 0)
        self.assertIn("C8_demo", " ".join(entry["missing"]))

    def test_files_are_grouped_not_duplicated(self):
        entry = self.subs["matrix"]["刘衡慧"]["C8"]
        names = [f["name"] for f in entry["files"]]
        self.assertEqual(len(names), len(set(names)))

    def test_unrelated_file_message_is_not_a_submission(self):
        msg = {"msg_id": "z1", "timestamp": "2026-05-14T10:00:00+08:00",
               "sender": {"wechat_id": "wxid_lhh", "nickname": "刘衡慧"}, "type": "file",
               "content": "C8_参考资料.pdf", "media_ref": None, "reply_to": None,
               "group": GROUP, "is_teacher": False, "intent": "resource"}
        res = submission_detector.detect([msg])
        self.assertEqual(res["stats"]["pairs_submitted"], 0)


class TestQAExtractor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.messages = pipeline_messages()
        cls.qa = qa_extractor.run(cls.messages)

    def test_extracts_at_least_ten_pairs(self):
        self.assertGreaterEqual(self.qa["total"], 10)

    def test_pairs_have_question_answer_and_score(self):
        for p in self.qa["pairs"]:
            self.assertTrue(p["question"].strip())
            self.assertTrue(p["answer"].strip())
            self.assertGreaterEqual(p["quality_score"], 0.0)
            self.assertLessEqual(p["quality_score"], 1.0)

    def test_direct_replies_are_used_first(self):
        direct = [p for p in self.qa["pairs"] if p["link"] == "reply_to"]
        self.assertGreaterEqual(len(direct), 8, "reply_to 配对少于 8 组，说明配对逻辑退化了")

    def test_answer_is_not_from_asker(self):
        for p in self.qa["pairs"]:
            self.assertNotEqual(p["asker"], p["answerer"])


class TestChallengeLinker(unittest.TestCase):
    def test_links_more_than_half_of_messages(self):
        msgs = pipeline_messages()
        hit = sum(1 for m in msgs if m.get("challenge_ref"))
        self.assertGreater(hit / len(msgs), 0.5)

    def test_c1_does_not_match_c10(self):
        import challenge_linker as cl
        ids, kw = cl.build_matcher()
        res = cl.link({"type": "text", "content": "C10 那个挑战下周再说"}, ids, kw)
        self.assertNotEqual(res["challenge_ref"], "C1")


if __name__ == "__main__":
    unittest.main()
