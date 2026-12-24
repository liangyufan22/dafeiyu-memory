import tempfile
import unittest
from pathlib import Path

import dafeiyu_memory as mod


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.store = mod.MemoryStore(Path(self.td.name) / "m.db")

    def tearDown(self):
        self.store.close()
        self.td.cleanup()

    def test_add_search_and_isolation(self):
        self.store.add("a", "facts", "我喜欢蓝莓", 2.0)
        self.store.add("b", "facts", "我喜欢蓝莓", 2.0)
        self.assertEqual(len(self.store.search("a", "蓝莓")), 1)
        self.assertEqual(self.store.search("a", "蓝莓")[0]["content"], "我喜欢蓝莓")
        self.assertEqual(len(self.store.search("b", "蓝莓")), 1)

    def test_forget(self):
        self.store.add("a", "journal", "今天去面试了")
        self.assertEqual(self.store.forget("a", "面试"), 1)
        self.assertEqual(self.store.search("a", "面试"), [])

    def test_invalid_kind(self):
        with self.assertRaises(ValueError):
            self.store.add("a", "bad", "x")

    def test_stats(self):
        self.store.add("a", "facts", "x")
        self.store.add("a", "episodes", "y")
        self.assertEqual(self.store.stats("a"), {"facts": 1, "episodes": 1})


if __name__ == "__main__":
    unittest.main()
