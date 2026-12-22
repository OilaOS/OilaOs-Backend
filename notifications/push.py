"""Push delivery. A backend has `send(device, title, body, data)`, chosen via PUSH_BACKEND."""

import logging
from functools import lru_cache

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


class DeviceGone(Exception):
    """The app was uninstalled or the token is dead: the device must be forgotten."""


class ConsolePushBackend:
    def send(self, device, title, body, data):
        logger.info("PUSH user=%s %s | %s %s", device.user_id, title, body, data)


class FCMPushBackend:
    def __init__(self):
        import firebase_admin
        from firebase_admin import credentials

        try:
            self.app = firebase_admin.get_app()
        except ValueError:
            certificate = credentials.Certificate(settings.FCM_CREDENTIALS_FILE)
            self.app = firebase_admin.initialize_app(certificate, {"httpTimeout": 10})

    def send(self, device, title, body, data):
        from firebase_admin import messaging

        message = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            data=data,
            android=messaging.AndroidConfig(priority="high"),
            apns=messaging.APNSConfig(
                payload=messaging.APNSPayload(aps=messaging.Aps(sound="default"))
            ),
            **{device.token_type: device.token},  # "fid" or "token"
        )
        try:
            messaging.send(message, app=self.app)
        except (messaging.UnregisteredError, messaging.SenderIdMismatchError) as exc:
            raise DeviceGone from exc


@lru_cache
def _backend(path):
    return import_string(path)()


def get_backend():
    return _backend(settings.PUSH_BACKEND)
