"""Command line interface: ``airdp <verb>``.

Each invocation opens one RDP session, performs the action and exits, which
keeps the tool composable from scripts and agent shells.  For multi-step work
use the Python API instead.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from .client import RDPAgent, RDPError


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="airdp",
        description="Scriptable RDP client (NLA) for screenshots, input, clipboard and remote command execution.",
    )
    p.add_argument("--host", default=os.environ.get("AIRDP_HOST"), help="RDP host (env AIRDP_HOST)")
    p.add_argument("--port", type=int, default=int(os.environ.get("AIRDP_PORT", "3389")))
    p.add_argument("--user", default=os.environ.get("AIRDP_USER"), help="username (env AIRDP_USER)")
    p.add_argument("--password", default=os.environ.get("AIRDP_PASSWORD"),
                   help="password (env AIRDP_PASSWORD; prefer the env var)")
    p.add_argument("--domain", default=os.environ.get("AIRDP_DOMAIN", ""))
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=800)
    p.add_argument("--settle", type=float, default=1.5, help="seconds to wait after login")

    sub = p.add_subparsers(dest="verb", required=True)

    shot = sub.add_parser("shot", help="save a PNG screenshot")
    shot.add_argument("-o", "--out", default="screenshot.png")

    typ = sub.add_parser("type", help="type text")
    typ.add_argument("text")

    key = sub.add_parser("key", help="press one key, e.g. enter / esc / win")
    key.add_argument("name")

    combo = sub.add_parser("combo", help="press a chord, e.g. ctrl+shift+esc")
    combo.add_argument("spec")

    run = sub.add_parser("run", help="execute a command and print its output")
    run.add_argument("command")
    run.add_argument("--timeout", type=float, default=60.0)

    runps = sub.add_parser("run-ps", help="execute a PowerShell one-liner")
    runps.add_argument("script")
    runps.add_argument("--timeout", type=float, default=60.0)

    sub.add_parser("clip-get", help="print the remote clipboard text")

    clip_set = sub.add_parser("clip-set", help="set the remote clipboard text")
    clip_set.add_argument("text")

    click = sub.add_parser("click", help="click at pixel coordinates")
    click.add_argument("x", type=int)
    click.add_argument("y", type=int)
    click.add_argument("--button", default="left", choices=["left", "right", "middle"])
    click.add_argument("--double", action="store_true")
    return p


async def _run(args: argparse.Namespace) -> int:
    async with RDPAgent(args.host, args.user, args.password, port=args.port,
                        domain=args.domain, width=args.width, height=args.height,
                        settle=args.settle) as rdp:
        if args.verb == "shot":
            data = await rdp.screenshot(args.out)
            print(f"saved {args.out} ({len(data)} bytes)")
        elif args.verb == "type":
            await rdp.type_text(args.text)
        elif args.verb == "key":
            await rdp.tap(args.name)
        elif args.verb == "combo":
            await rdp.combo(args.spec)
        elif args.verb == "run":
            sys.stdout.write(await rdp.run(args.command, timeout=args.timeout))
        elif args.verb == "run-ps":
            sys.stdout.write(await rdp.run_ps(args.script, timeout=args.timeout))
        elif args.verb == "clip-get":
            sys.stdout.write(await rdp.clipboard_get())
        elif args.verb == "clip-set":
            await rdp.clipboard_set(args.text)
        elif args.verb == "click":
            await rdp.click(args.x, args.y, button=args.button, double=args.double)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    missing = [name for name, value in
               (("--host", args.host), ("--user", args.user), ("--password", args.password))
               if not value]
    if missing:
        parser.error("missing required option(s): " + ", ".join(missing))
    try:
        return asyncio.run(_run(args))
    except RDPError as exc:
        print(f"airdp: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
