import unittest
from compare import fuse


class RankingTests(unittest.TestCase):
    def test_agreement_and_limit(self):
        ranked = fuse(["a", "b", "c", "d", "e"], ["f", "b", "g", "h", "i"])
        self.assertEqual(ranked[0], "b")
        self.assertEqual(len(set(ranked)), 5)
        self.assertLess(ranked.index("a"), ranked.index("f"))

    def test_one_empty_list(self):
        self.assertEqual(fuse([], ["a", "b"]), ["a", "b"])
        self.assertEqual(fuse([], []), [])
