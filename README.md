# ai-rdp

A small, scriptable RDP client for AI agents and automation. Instead of driving
a desktop with synthetic clicks on `mstsc`, it speaks RDP directly and exposes
the operations an agent actually needs:

- **NLA login** (`CredSSP`) with an explicit NTLM credential
- **Screenshots** of the live framebuffer as PNG
- **Keyboard** input: single keys, chords (`ctrl+shift+esc`), text typing
- **Mouse** input: move, click, double click, scrolling coordinates
- **Clipboard** in both directions
- **Command execution with output capture** — `await rdp.run("whoami")`

The last one is the point of the project. `mstsc` is an interactive terminal:
there is no supported way to feed it keystrokes or read results back. This
library opens its own RDP session, so an agent can execute a command and read
its stdout/stderr without touching a GUI.

## Install

```bash
pip install "git+https://github.com/sourcetf/ai-rdp"
```

Requires Python 3.10+. Built on [aardwolf](https://github.com/skelsec/aardwolf)
(0.2.17) and [asyauth](https://github.com/skelsec/asyauth).

## CLI

Credentials come from flags or environment variables (`AIRDP_HOST`,
`AIRDP_USER`, `AIRDP_PASSWORD`; prefer the env vars so secrets stay out of
shell history).

```bash
export AIRDP_HOST=203.0.113.10 AIRDP_USER=administrator AIRDP_PASSWORD=secret

airdp shot -o desktop.png
airdp run "whoami /all"
airdp run-ps "Get-Service | Where-Object Status -eq 'Running'"
airdp type "hello"
airdp combo "win+r"
airdp key enter
airdp clip-set "copied text"
airdp clip-get
airdp click 640 400 --double
```

## Python API

```python
import asyncio
from ai_rdp import RDPAgent

async def main():
    async with RDPAgent("203.0.113.10", "administrator", "secret") as rdp:
        await rdp.screenshot("before.png")
        print(await rdp.run("systeminfo"))
        print(await rdp.run_ps("(Get-CimInstance Win32_OperatingSystem).Caption"))
        await rdp.combo("win+r")
        await rdp.type_text("notepad")
        await rdp.tap("enter")

asyncio.run(main())
```

## How `run()` captures output

1. `Win+R` → `cmd /c chcp 65001 >nul & <command> > "%TEMP%\airdpr_<tag>.out" 2>&1 & echo AIRDP-END-<tag>>> ...`
2. `Win+R` → `type "%TEMP%\airdpr_<tag>.out" | clip` (repeated while waiting)
3. The remote clipboard change makes the RDP server push a `CF_UNICODETEXT`
   format list; aardwolf requests and stores it
4. The client polls until the unique `AIRDP-END-<tag>` marker appears, then
   returns everything before it, and deletes the temp file

The marker makes the capture immune to stale clipboard contents, and the
repeated `clip` makes it work for long-running commands. The `chcp 65001`
prefix keeps non-ASCII output as UTF-8.

`command` is raw `cmd.exe` syntax. Use single quotes for inner strings to avoid
`cmd /c`'s nested double-quote rules, e.g.
`rdp.run('powershell -c "Get-Date"')` or simply `rdp.run_ps("Get-Date")`.

## Protocol notes (learned the hard way)

These are the details that make a naive implementation fail silently:

- **Input requires NLA.** Against the tested hosts, requesting only
  `PROTOCOL_SSL` produced a working framebuffer but every keyboard/mouse event
  was dropped. Offering `SSL | HYBRID` and answering the CredSSP exchange fixed
  input.
- **Use an explicit `NTLMCredential`.** `UniCredential.from_url("ntlm-password://...")`
  builds an anonymous token; CredSSP then fails with
  `Anonymous NTLM credentials cannot contain a secret`.
- **Extended scancodes are full codes.** aardwolf's `send_key_scancode` splits
  anything above `0xFF` into the low byte plus the RDP *extended* flag, so pass
  `0xE05B` for the Windows key, not `0x5B` with a flag.
- **Type text with Unicode events, not scancodes.** `send_key_char` accepts a
  one-character *string* and is layout independent; passing `ord(ch)` raises
  `TypeError`.
- **Clipboard read is event driven.** `get_current_clipboard_text()` returns
  what the server last copied. It is populated when the server announces a new
  `CF_UNICODETEXT` format list (aardwolf auto-requests it), so poll it after
  triggering a remote copy.

## Limitations

- Windows-only target. Validated against Windows 10 22H2 (build 19045) behind
  NAT; server SKUs should work but are untested.
- A single session is one connection; there is no reconnect logic. Reconnect by
  creating a new `RDPAgent`.
- Clipboard file transfer is not exposed yet (aardwolf supports it; the API is
  a roadmap item).
- `unsafe_ssl=True` is set because RDP hosts commonly use self-signed
  certificates. Point this at hosts you control.

## Security

This tool holds plaintext credentials and gives full interactive control of the
target. Treat the password like any other secret: use the environment variable,
never commit it, and only run against machines you are authorized to access.

## Appendix: Rust development on a CN-restricted host

The agent host used to build and test this project could not reach
`static.rust-lang.org`, `crates.io` or `github.com`. `scripts/bootstrap-cn-rust.sh`
captures the setup that worked there: APT and rustup through the TUNA/NJU
mirrors, crates.io through USTC's sparse index, plus nightly and `cargo-fuzz`.

```bash
sudo bash scripts/bootstrap-cn-rust.sh
```

All mirror hosts and settings are overridable through environment variables;
no machine-specific values live in the script.

## License

MIT. See [LICENSE](LICENSE).
