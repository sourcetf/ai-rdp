"""PC-set scancodes and combo parsing.

aardwolf's ``send_key_scancode`` accepts the full extended code (e.g. ``0xE05B``
for the left Windows key) and internally splits the high byte into the RDP
"extended" flag, so the table below stores complete codes and callers never
have to think about ``is_extended``.
"""

from __future__ import annotations

# Printable letters (PS/2 set 1) so combos like "ctrl+a" work.
_LETTERS = {
    "a": 0x1E, "b": 0x30, "c": 0x2E, "d": 0x20, "e": 0x12, "f": 0x21,
    "g": 0x22, "h": 0x23, "i": 0x17, "j": 0x24, "k": 0x25, "l": 0x26,
    "m": 0x32, "n": 0x31, "o": 0x18, "p": 0x19, "q": 0x10, "r": 0x13,
    "s": 0x1F, "t": 0x14, "u": 0x16, "v": 0x2F, "w": 0x11, "x": 0x2D,
    "y": 0x15, "z": 0x2C,
}
_DIGITS = {
    "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06,
    "6": 0x07, "7": 0x08, "8": 0x09, "9": 0x0A, "0": 0x0B,
}

SCANCODES: dict[str, int] = {
    **_LETTERS,
    **_DIGITS,
    "esc": 0x01,
    "escape": 0x01,
    "backspace": 0x0E,
    "tab": 0x0F,
    "enter": 0x1C,
    "return": 0x1C,
    "ctrl": 0x1D,
    "control": 0x1D,
    "lctrl": 0x1D,
    "rctrl": 0xE01D,
    "shift": 0x2A,
    "lshift": 0x2A,
    "rshift": 0x36,
    "alt": 0x38,
    "lalt": 0x38,
    "ralt": 0xE038,
    "space": 0x39,
    "capslock": 0x3A,
    "f1": 0x3B, "f2": 0x3C, "f3": 0x3D, "f4": 0x3E,
    "f5": 0x3F, "f6": 0x40, "f7": 0x41, "f8": 0x42,
    "f9": 0x43, "f10": 0x44, "f11": 0x57, "f12": 0x58,
    "home": 0xE047,
    "end": 0xE04F,
    "pageup": 0xE049,
    "pagedown": 0xE051,
    "insert": 0xE052,
    "delete": 0xE053,
    "up": 0xE048,
    "down": 0xE050,
    "left": 0xE04B,
    "right": 0xE04D,
    "win": 0xE05B,
    "lwin": 0xE05B,
    "rwin": 0xE05C,
    "menu": 0xE05D,
    "printscreen": 0xE037,
    "numlock": 0x45,
    "scrolllock": 0x46,
}


def scancode(name: str | int) -> int:
    """Resolve a key name (``"enter"``), hex string (``"0x1c"``) or int to a scancode."""
    if isinstance(name, int):
        return name
    key = name.strip().lower()
    if not key:
        raise ValueError("empty key name")
    if key in SCANCODES:
        return SCANCODES[key]
    if key.startswith("0x"):
        return int(key, 16)
    if len(key) == 1 and key in SCANCODES:
        return SCANCODES[key]
    raise ValueError(f"unknown key: {name!r}")


def parse_combo(spec: str) -> list[int]:
    """Parse ``"ctrl+shift+esc"`` into ``[0x1D, 0x2A, 0x01]`` (modifiers first)."""
    parts = [p for p in spec.replace("-", "+").split("+") if p.strip()]
    if not parts:
        raise ValueError("empty combo")
    return [scancode(p) for p in parts]
