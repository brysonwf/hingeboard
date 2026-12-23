"""The dock's groups and dragging between them: python3 -m unittest discover -s dock/test"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hbdock import order  # noqa: E402

GROUPS = [["start"], ["web", "mail"], ["files", "drive", "trash"], ["wifi", "clock"]]
HERE = sum(GROUPS, [])


def look(saved=(), groups=GROUPS):
    return " ".join(order.shown(order.merged(groups, list(saved)), sum(groups, [])))


class Order(unittest.TestCase):
    def drag(self, key, *over):
        saved = order.merged(GROUPS, [])
        for to in over:
            saved = order.moved(saved, key, to)
        return saved

    def test_four_groups(self):
        self.assertEqual(look(), "start web mail files drive trash wifi clock")

    def test_two_sets(self):
        keys, hard = ["start", "web", "wifi", "battery", "gear", "trash"], {"wifi", "battery", "gear"}
        self.assertEqual(order.first(keys, hard, set()), {"start", "web", "gear", "trash"})
        self.assertEqual(order.first(keys, hard, {"battery"}), {"start", "web", "battery", "gear", "trash"})
        self.assertEqual(order.second(keys, hard), ["wifi", "battery"])

    def test_launcher_and_drive_move(self):
        self.assertEqual(look(self.drag("start", "line-1", "web")), "web start mail files drive trash wifi clock")
        self.assertEqual(look(self.drag("drive", "files")), "start web mail drive files trash wifi clock")
        self.assertEqual(look(self.drag("drive", "files", "line-2")), "start web mail drive files trash wifi clock")
        self.assertEqual(look(self.drag("start", "clock")), "web mail files drive trash wifi clock start")

    def test_new_ones_go_to_their_own_group(self):
        saved = self.drag("mail", "clock")
        self.assertEqual(look(saved, [["start"], ["web", "mail", "new"], *GROUPS[2:]]),
                         "start web new files drive trash wifi clock mail")
        self.assertEqual(look(saved, [["start"], ["web", "mail"], GROUPS[2], ["mic", "wifi", "clock"]]),
                         "start web files drive trash mic wifi clock mail")

    def test_only_open_programs_stand_behind_the_trash(self):
        saved = order.merged(GROUPS, ())
        self.assertEqual(order.shown(saved, {"start", "web", "trash", "new", "mail"}, ["new", "mail"]),
                         ["start", "web", "trash", "new", "mail"])

    def test_one_that_was_away_comes_back_to_its_place(self):
        saved = self.drag("drive", "files", "line-2", "mail")
        away = [["start"], ["web", "mail"], ["files", "trash"], ["wifi", "clock"]]
        self.assertEqual(look(saved, away), "start web mail files trash wifi clock")
        self.assertEqual(look(saved), "start web drive mail files trash wifi clock")

    def test_empty_groups_and_broken_files(self):
        self.assertEqual(look((), [["start"], [], ["trash"], []]), "start trash")
        self.assertEqual(look(["web", "line-1"]), look())
        self.assertEqual(sorted(k for k in order.merged(GROUPS, self.drag("web", "trash")) if k not in order.LINES), sorted(HERE))


if __name__ == "__main__":
    unittest.main()
