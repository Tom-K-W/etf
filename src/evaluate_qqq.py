from __future__ import annotations

import logging
import sys

from app import run
from env_loader import load_env_file


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
    load_env_file()
    return run()


if __name__ == "__main__":
    sys.exit(main())
