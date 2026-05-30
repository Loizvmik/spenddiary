from __future__ import annotations

import asyncio

from spenddiary.bot import run_bot


def main() -> None:
    asyncio.run(run_bot())


if __name__ == "__main__":
    main()

