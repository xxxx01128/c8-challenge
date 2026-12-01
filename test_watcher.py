import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import helpers


class TestWatcher(unittest.TestCase):
    """增量监控：第二次运行只应处理 checkpoint 之后的新消息。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wcm_watcher_"))
        (self.tmp / "out").mkdir()
        (self.tmp / "sample_data").mkdir()
        shutil.copy(helpers.ROOT / "sample_data/raw_messages.jsonl",
                    self.tmp / "sample_data/raw_messages.jsonl")
        self.cwd = os.getcwd()
        os.chdir(self.tmp)

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_second_run_only_processes_new_messages(self):
        import watcher
        first = watcher.process_once("sample_data/raw_messages.jsonl")
        self.assertGreater(first["new_messages"], 100)

        new_row = {
            "msg_id": "m99999",
            "timestamp": "2026-05-14T20:00:00+08:00",
            "sender": {"wechat_id": "wxid_lhh", "nickname": "刘衡慧"},
            "type": "text", "content": "补一句：C8 的 demo 我已经打包好了。",
            "media_ref": None, "reply_to": None,
        }
        with open("sample_data/raw_messages.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(new_row, ensure_ascii=False) + "\n")

        second = watcher.process_once("sample_data/raw_messages.jsonl")
        self.assertEqual(second["new_messages"], 1)
        self.assertEqual(second["total_messages"], first["total_messages"] + 1)
        self.assertEqual(second["last_ts"], "2026-05-14T20:00:00+08:00")

    def test_state_file_is_written(self):
        import watcher
        watcher.process_once("sample_data/raw_messages.jsonl")
        state = json.loads(Path("out/watcher_state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["runs"], 1)
        self.assertTrue(state["seen_ids"])


if __name__ == "__main__":
    unittest.main()
