import unittest

from ai_rdp.keys import SCANCODES, parse_combo, scancode


class ScancodeTests(unittest.TestCase):
    def test_named_keys(self):
        self.assertEqual(scancode("enter"), 0x1C)
        self.assertEqual(scancode("ENTER"), 0x1C)
        self.assertEqual(scancode("esc"), 0x01)
        self.assertEqual(scancode("win"), 0xE05B)

    def test_hex_and_int(self):
        self.assertEqual(scancode("0x1c"), 0x1C)
        self.assertEqual(scancode(28), 0x1C)

    def test_single_character(self):
        self.assertEqual(scancode("r"), 0x13)
        self.assertEqual(scancode("5"), 0x06)

    def test_extended_keys_keep_full_code(self):
        for name in ("win", "delete", "up", "pageup", "rctrl"):
            self.assertGreater(SCANCODES[name], 0xFF)

    def test_unknown_key(self):
        with self.assertRaises(ValueError):
            scancode("hyper")


class ComboTests(unittest.TestCase):
    def test_win_r(self):
        self.assertEqual(parse_combo("win+r"), [0xE05B, 0x13])

    def test_ctrl_shift_esc(self):
        self.assertEqual(parse_combo("ctrl+shift+esc"), [0x1D, 0x2A, 0x01])

    def test_hyphen_separator(self):
        self.assertEqual(parse_combo("ctrl-alt-delete"), [0x1D, 0x38, 0xE053])

    def test_empty(self):
        with self.assertRaises(ValueError):
            parse_combo(" + ")


if __name__ == "__main__":
    unittest.main()
