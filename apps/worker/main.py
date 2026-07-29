from __future__ import annotations

import logging
import time

from libs.common.config import get_settings


def run() -> None:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level.upper())
    logger = logging.getLogger("homesoc.worker")
    logger.info("Worker started in dry_run=%s mode", settings.dry_run)
    while True:
        logger.debug("worker heartbeat")
        time.sleep(30)


if __name__ == "__main__":
    run()
