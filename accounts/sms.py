"""SMS delivery. A real provider is a class with `send(phone, text)`, chosen via SMS_BACKEND."""

import logging

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


class ConsoleSMSBackend:
    def send(self, phone, text):
        logger.info("SMS %s: %s", phone, text)


def send_sms(phone, text):
    import_string(settings.SMS_BACKEND)().send(phone, text)
