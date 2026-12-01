import os
import unittest

import helpers

import classifier
import challenge_linker
import graph_store
import qa_extractor
import submission_detector
from common import load_challenges, load_group, read_jsonl, teacher_ids
from wechat_bridge import build

GROUP = load_group()["group"]["name"]
DB = "out/test_class_graph.db"


class TestGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        msgs = challenge_linker.run(classifier.run(
            build(read_jsonl(helpers.ROOT / "sample_data/raw_messages.jsonl"), GROUP, teacher_ids())))
        subs = submission_detector.detect(msgs, msgs[-1]["timestamp"])
        qa = qa_extractor.run(msgs)
        cls.g = graph_store.build(msgs, subs, qa, str(helpers.ROOT / DB))
        cls.subs = subs

    @classmethod
    def tearDownClass(cls):
        cls.g.close()
        p = helpers.ROOT / DB
        if p.exists():
            p.unlink()

    def test_has_20_students_and_all_challenges(self):
        students = self.g.nodes_of("Student")
        challenges = self.g.nodes_of("Challenge")
        self.assertEqual(len(students), 20)
        self.assertEqual(len(challenges), len(load_challenges()["challenges"]))

    def test_node_crud(self):
        self.g.add_node("student:单元测试人", "Student", {"name": "单元测试人"})
        self.assertEqual(self.g.get_node("student:单元测试人")["props"]["name"], "单元测试人")
        self.g.add_edge("student:单元测试人", "challenge:C8", "TAGGED_WITH")
        self.assertTrue(any(e["other"] == "challenge:C8" for e in self.g.neighbors("student:单元测试人")))

    def test_student_submissions_query(self):
        subs = graph_store.student_submissions(self.g, "刘衡慧")
        self.assertEqual(len(subs), 1)
        self.assertEqual(subs[0]["challenge"], "C8")

    def test_missing_query(self):
        missing = graph_store.challenge_missing(self.g, "C8")
        self.assertEqual(len(missing), 17)
        self.assertIn("周舟", missing)

    def test_activity_and_profile(self):
        as_of = max(n["props"]["timestamp"] for n in self.g.nodes_of("Message"))
        rank = graph_store.activity(self.g, 7, as_of)
        self.assertTrue(rank)
        self.assertGreater(rank[0]["messages"], 0)
        p = graph_store.profile(self.g, "刘衡慧")
        self.assertEqual(p["name"], "刘衡慧")
        self.assertGreater(p["messages"], 0)
        self.assertIn("C8", p["submitted"])

    def test_qa_by_tag(self):
        pairs = graph_store.qa_by_tag(self.g, "GitHub")
        self.assertGreaterEqual(len(pairs), 1)

    def test_mentor_pairs_exclude_self(self):
        pairs = graph_store.mentor_pairs(self.g)
        self.assertTrue(pairs)
        for p in pairs:
            self.assertNotEqual(p["from"], p["to"])

    def test_stats_counts_are_consistent(self):
        st = self.g.stats()
        total = self.g.conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
        self.assertEqual(sum(st["nodes"].values()), total)
        edge_total = self.g.conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
        self.assertEqual(sum(st["edges"].values()), edge_total)


if __name__ == "__main__":
    unittest.main()
