#!/usr/bin/env python3
"""Take a screenshot and open the Run dialog, using the Python API."""

import asyncio
import os
import sys

from ai_rdp import RDPAgent


async def main() -> None:
    host = os.environ.get("AIRDP_HOST") or sys.exit("set AIRDP_HOST")
    user = os.environ.get("AIRDP_USER") or sys.exit("set AIRDP_USER")
    password = os.environ.get("AIRDP_PASSWORD") or sys.exit("set AIRDP_PASSWORD")

    async with RDPAgent(host, user, password) as rdp:
        data = await rdp.screenshot("before.png")
        print(f"screenshot: {len(data)} bytes")

        await rdp.combo("win+r")
        await rdp.type_text("cmd /k echo hello from ai-rdp")
        await rdp.tap("enter")
        await asyncio.sleep(1.0)
        await rdp.screenshot("after.png")


if __name__ == "__main__":
    asyncio.run(main())
