#!/usr/bin/env python3
"""The SIM card's icon and facts, with a made-up modem. Run: python3 desktop/test/test_sim.py"""
# SPDX-License-Identifier: GPL-2.0-or-later
import importlib.machinery
import importlib.util
import os
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("sim", os.path.join(HERE, "..", "hingeboard-sim"))
sim = importlib.util.module_from_spec(importlib.util.spec_from_loader("sim", loader))
loader.exec_module(sim)

WITH = {"/m": {sim.MODEM: {"Sim": "/sim/1", "State": 8, "SignalQuality": (71, True), "AccessTechnologies": 1 << 14,
                           "UnlockRequired": 3, "OwnNumbers": ["15550100123"], "PrimarySimSlot": 2,
                           "SimSlots": ["/", "/sim/1"]},
               sim.CELL: {"OperatorName": "Test Mobile", "RegistrationState": 1}}}
WITHOUT = {"/m": {sim.MODEM: {"Sim": "/", "State": -1}}}


class SimTest(unittest.TestCase):
    def test_facts(self):
        self.assertIsNone(sim.card(WITHOUT))
        _path, faces = sim.card(WITH)
        out = dict(sum((rows for _n, rows in sim.facts(faces[sim.MODEM], faces[sim.CELL], {"SimIdentifier": "89"}, 2)), []))
        self.assertEqual((out["Carrier"], out["Slot"], out["Type"], out["Lock"], out["Signal"], out["ICCID (the card)"]),
                         ("Test Mobile", "2 of 2", "LTE", "None", "71 %", "89"))
        self.assertNotIn("EID (for eSIMs)", out)

    def test_icon_follows_the_card(self):
        with tempfile.TemporaryDirectory() as desk, mock.patch.object(sim, "read") as read, \
                mock.patch.object(sim.GLib, "timeout_add_seconds", return_value=1) as later:
            read.return_value = WITH
            icon = sim.Desktop(mock.Mock(), desk)
            with open(icon.file) as f:
                self.assertIn("Name=Test Mobile (555) 010-0123\n", f.read())
            read.return_value = WITHOUT
            icon.look(1)                                          # not at once: the modem may be starting again
            self.assertTrue(os.path.exists(icon.file))
            later.assert_called_with(sim.GONE_AFTER, icon.look, sim.GONE_AFTER)
            icon.look(sim.GONE_AFTER)
            self.assertFalse(os.path.exists(icon.file))
            read.return_value = WITH
            icon.look(1)
            self.assertTrue(os.path.exists(icon.file))


if __name__ == "__main__":
    unittest.main()
