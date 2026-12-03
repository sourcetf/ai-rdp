"""Async RDP client tuned for programmatic (agent) control of Windows hosts.

Only NLA (CredSSP) logins carry input on the servers this was validated
against: a TLS-only session paints a framebuffer but the server silently drops
every keyboard and mouse event.  ``RDPAgent`` therefore always offers
``SUPP_PROTOCOLS.SSL | SUPP_PROTOCOLS.HYBRID`` and authenticates with an
explicit ``NTLMCredential`` (the URL-parsed credential produces an anonymous
token and CredSSP rejects it).

``run()`` is the useful primitive for agents: it executes a command through the
Run dialog, redirects output to a temp file, copies the file to the remote
clipboard with ``clip.exe``, and reads it back over the RDP clipboard channel.
"""

from __future__ import annotations

import asyncio
import secrets
import time
from pathlib import Path
from typing import Optional

from aardwolf.commons.factory import RDPConnectionFactory
from aardwolf.commons.iosettings import RDPIOSettings
from aardwolf.commons.queuedata.constants import MOUSEBUTTON, VIDEO_FORMAT
from aardwolf.commons.target import RDPTarget
from aardwolf.protocol.x224.constants import SUPP_PROTOCOLS
from asyauth.common.constants import asyauthSecret
from asyauth.common.credentials import NTLMCredential

from .keys import parse_combo, scancode

__all__ = ["RDPAgent", "RDPError", "build_exec_line", "build_clip_line",
           "build_cleanup_line", "extract_capture"]

_END_PREFIX = "AIRDP-END-"


class RDPError(RuntimeError):
    pass


def build_exec_line(command: str, tag: str) -> str:
    out = f'"%TEMP%\\airdpr_{tag}.out"'
    return (f"cmd /c chcp 65001 >nul & {command} > {out} 2>&1"
            f" & echo {_END_PREFIX}{tag}>> {out}")


def build_clip_line(tag: str) -> str:
    return f'cmd /c type "%TEMP%\\airdpr_{tag}.out" | clip'


def build_cleanup_line(tag: str) -> str:
    return f'cmd /c del /f /q "%TEMP%\\airdpr_{tag}.out" 2>nul'


def extract_capture(text: str, tag: str) -> Optional[str]:
    """Return the command output if the capture end marker is present, else None."""
    marker = _END_PREFIX + tag
    idx = text.find(marker)
    if idx < 0:
        return None
    return text[:idx]


class RDPAgent:
    """A single interactive RDP session.

    Example::

        async with RDPAgent("10.0.0.5", "administrator", "secret") as rdp:
            await rdp.screenshot("desktop.png")
            print(await rdp.run("whoami"))
    """

    def __init__(self, host: str, username: str, password: str, *,
                 port: int = 3389, domain: str = "",
                 width: int = 1280, height: int = 800,
                 key_delay: float = 0.012, settle: float = 1.5) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.domain = domain
        self.width = width
        self.height = height
        self.key_delay = key_delay
        self.settle = settle
        self._conn = None
        self._run_lock = asyncio.Lock()

    async def __aenter__(self) -> "RDPAgent":
        await self.connect()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    # -- session -----------------------------------------------------------

    async def connect(self) -> "RDPAgent":
        ios = RDPIOSettings()
        ios.supported_protocols = SUPP_PROTOCOLS.SSL | SUPP_PROTOCOLS.HYBRID
        ios.video_width = self.width
        ios.video_height = self.height
        ios.video_bpp_min = 15
        ios.video_bpp_max = 32
        ios.video_out_format = VIDEO_FORMAT.PNG
        ios.clipboard_use_pyperclip = False
        target = RDPTarget(ip=self.host, port=self.port, unsafe_ssl=True)
        cred = NTLMCredential(self.password, self.username, self.domain,
                              asyauthSecret.PASSWORD)
        conn = RDPConnectionFactory(ios, target, cred).create_connection_newtarget(
            self.host, ios)
        ok, err = await conn.connect()
        if not ok or err is not None:
            raise RDPError(f"RDP connect failed: {err!r}")
        self._conn = conn
        await asyncio.sleep(self.settle)
        try:
            await conn.send_focus_in()
        except Exception:
            pass
        return self

    async def close(self) -> None:
        if self._conn is not None:
            try:
                await self._conn.terminate()
            finally:
                self._conn = None

    # -- keyboard ----------------------------------------------------------

    async def _scancode(self, code: int, pressed: bool) -> None:
        ok, err = await self._conn.send_key_scancode(code, pressed, False)
        if err is not None:
            raise RDPError(f"scancode 0x{code:x} failed: {err!r}")

    async def key_down(self, key: str | int) -> None:
        await self._scancode(scancode(key), True)

    async def key_up(self, key: str | int) -> None:
        await self._scancode(scancode(key), False)

    async def tap(self, key: str | int, delay: float = 0.02) -> None:
        code = scancode(key)
        await self._scancode(code, True)
        await self._scancode(code, False)
        await asyncio.sleep(delay)

    async def combo(self, spec: str, delay: float = 0.02) -> None:
        """Press a chord such as ``"ctrl+shift+esc"`` or ``"win+r"``."""
        codes = parse_combo(spec)
        for code in codes:
            await self._scancode(code, True)
            await asyncio.sleep(delay)
        for code in reversed(codes):
            await self._scancode(code, False)
            await asyncio.sleep(delay)

    async def type_text(self, text: str, delay: Optional[float] = None) -> None:
        """Type text using Unicode key events (layout independent)."""
        delay = self.key_delay if delay is None else delay
        for ch in text:
            if ch in "\r\n":
                await self.tap("enter", delay)
                continue
            if ch == "\t":
                await self.tap("tab", delay)
                continue
            await self._conn.send_key_char(ch, True)
            await self._conn.send_key_char(ch, False)
            await asyncio.sleep(delay)

    # -- mouse -------------------------------------------------------------

    async def move(self, x: int, y: int) -> None:
        await self._conn.send_mouse(MOUSEBUTTON.MOUSEBUTTON_HOVER, x, y, False)

    async def click(self, x: int, y: int, *, button: str = "left",
                    double: bool = False) -> None:
        btn = {"left": MOUSEBUTTON.MOUSEBUTTON_LEFT,
               "right": MOUSEBUTTON.MOUSEBUTTON_RIGHT,
               "middle": MOUSEBUTTON.MOUSEBUTTON_MIDDLE}[button.lower()]
        await self.move(x, y)
        await asyncio.sleep(0.1)
        clicks = 2 if double else 1
        for _ in range(clicks):
            await self._conn.send_mouse(btn, x, y, True)
            await asyncio.sleep(0.06)
            await self._conn.send_mouse(btn, x, y, False)
            await asyncio.sleep(0.06)

    # -- screen ------------------------------------------------------------

    async def screenshot(self, path: str | Path | None = None) -> bytes:
        """Grab the current framebuffer as PNG bytes and optionally save it."""
        deadline = time.monotonic() + 5.0
        data = None
        while time.monotonic() < deadline:
            data = self._conn.get_desktop_buffer(VIDEO_FORMAT.PNG)
            if data:
                break
            await asyncio.sleep(0.2)
        if not data:
            raise RDPError("no framebuffer received")
        if path is not None:
            Path(path).write_bytes(data)
        return data

    # -- clipboard ---------------------------------------------------------

    async def clipboard_get(self) -> str:
        try:
            return await self._conn.get_current_clipboard_text() or ""
        except Exception:
            return ""

    async def clipboard_set(self, text: str) -> None:
        await self._conn.set_current_clipboard_text(text)

    # -- remote execution --------------------------------------------------

    async def open_run(self, line: str) -> None:
        """Open the Run dialog and execute one command line."""
        await self.combo("win+r")
        await asyncio.sleep(0.5)
        await self.type_text(line)
        await asyncio.sleep(0.15)
        await self.tap("enter")
        await asyncio.sleep(0.35)

    async def run(self, command: str, *, timeout: float = 60.0,
                  poll: float = 1.0, cleanup: bool = True) -> str:
        """Execute ``command`` with cmd.exe and return its combined stdout/stderr.

        ``command`` is raw cmd syntax; quote it the way you would on a Windows
        command line.  Use single quotes for inner strings to avoid the nested
        double-quote rules of ``cmd /c``.  The result is UTF-8 because the
        wrapper selects code page 65001 first.
        """
        async with self._run_lock:
            tag = secrets.token_hex(4).upper()
            await self.open_run(build_exec_line(command, tag))
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                await self.open_run(build_clip_line(tag))
                await asyncio.sleep(poll)
                text = await self.clipboard_get()
                captured = extract_capture(text, tag)
                if captured is not None:
                    if cleanup:
                        await self.open_run(build_cleanup_line(tag))
                    return captured
            raise RDPError(f"timed out after {timeout:.0f}s waiting for command output")

    async def run_ps(self, script: str, *, timeout: float = 60.0) -> str:
        """Convenience wrapper for a PowerShell one-liner (single-quote inner strings)."""
        return await self.run(
            f'powershell -NoProfile -ExecutionPolicy Bypass -Command "{script}"',
            timeout=timeout)
