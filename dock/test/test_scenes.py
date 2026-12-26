"""The changing background: python3 -m unittest discover -s dock/test"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hbdock import scenes  # noqa: E402


class Scenes(unittest.TestCase):
    def test_goes_round(self):
        names = ["silk.jpg", "aurora.jpg", "neon.jpg"]
        self.assertEqual(scenes.after(names, "aurora.jpg"), "neon.jpg")
        self.assertEqual(scenes.after(names, "silk.jpg"), "aurora.jpg")
        self.assertEqual(scenes.after(names, "gone.jpg"), "aurora.jpg")
        self.assertIsNone(scenes.after([], "silk.jpg"))


if __name__ == "__main__":
    unittest.main()
