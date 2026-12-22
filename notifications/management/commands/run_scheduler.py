import logging
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from notifications.services import process

logger = logging.getLogger("notifications")


class Command(BaseCommand):
    help = "Create due medicine reminders and send pending push notifications."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run a single tick and exit.")
        parser.add_argument("--interval", type=int, default=30, help="Seconds between ticks.")

    def handle(self, *args, once, interval, **options):
        while True:
            close_old_connections()
            try:
                process()
            except Exception:
                if once:
                    raise
                logger.exception("Scheduler tick failed")
            if once:
                return
            time.sleep(interval)
