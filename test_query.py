import unittest

import helpers

import query as Q


class TestQueryEngine(unittest.TestCase):
    """验收标准：自然语言查询能回答至少 5 种不同类型的问题。"""

    @classmethod
    def setUpClass(cls):
        cls.eng = Q.QueryEngine(db=str(helpers.ROOT / "out/class_graph.db"))

    @classmethod
    def tearDownClass(cls):
        cls.eng.close()

    def _ask(self, q, expect_type):
        res = self.eng.answer(q)
        self.assertEqual(res["type"], expect_type, f"{q} 被路由成了 {res['type']}")
        self.assertTrue(res["answer"])
        return res

    def test_type_1_student_submissions(self):
        res = self._ask("刘衡慧提交了哪些挑战？", "student_submissions")
        self.assertEqual(len(res["data"]), 1)

    def test_type_2_challenge_missing(self):
        res = self._ask("C4 还有谁没交？", "challenge_missing")
        self.assertGreaterEqual(len(res["data"]), 1)

    def test_type_3_activity(self):
        res = self._ask("最近一周谁最活跃？", "activity")
        self.assertGreater(len(res["data"]), 5)

    def test_type_4_faq(self):
        res = self._ask("关于 GitHub 的常见问题有哪些？", "faq")
        self.assertGreaterEqual(len(res["data"]), 1)

    def test_type_5_profile(self):
        res = self._ask("刘衡慧的画像", "profile")
        self.assertEqual(res["data"]["name"], "刘衡慧")

    def test_type_6_submission_rate(self):
        res = self._ask("C8 的提交率是多少？", "rate")
        self.assertIn("3/20", res["answer"])

    def test_type_7_mentor(self):
        res = self._ask("谁帮了谁？", "mentor")
        self.assertGreater(len(res["data"]), 0)

    def test_type_8_incomplete(self):
        res = self._ask("C8 缺件的同学是谁", "challenge_incomplete")
        self.assertGreaterEqual(len(res["data"]), 1)

    def test_fallback_returns_search(self):
        res = self._ask("proposal 怎么写", "search")
        self.assertGreaterEqual(len(res["data"]), 1)


if __name__ == "__main__":
    unittest.main()
