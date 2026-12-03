#!/usr/bin/env python3
"""Run a command on the remote Windows host and print its output."""

import asyncio
import os
import sys

from ai_rdp import RDPAgent


async def main() -> None:
    host = os.environ.get("AIRDP_HOST") or sys.exit("set AIRDP_HOST")
    user = os.environ.get("AIRDP_USER") or sys.exit("set AIRDP_USER")
    password = os.environ.get("AIRDP_PASSWORD") or sys.exit("set AIRDP_PASSWORD")

    async with RDPAgent(host, user, password) as rdp:
        print(await rdp.run("whoami & ipconfig /all | findstr IPv4", timeout=30))
        print(await rdp.run_ps("Get-ComputerInfo | Select-Object OsName,OsVersion,CsName", timeout=60))


if __name__ == "__main__":
    asyncio.run(main())
