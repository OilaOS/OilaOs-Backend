"""Every API error has one shape: {"error": {"code", "message", "details"}}."""

from rest_framework import exceptions, status
from rest_framework.views import exception_handler as drf_exception_handler


class APIError(exceptions.APIException):
    """Domain error with a stable machine-readable code that clients can branch on."""

    def __init__(self, code, message, status_code=status.HTTP_400_BAD_REQUEST, details=None):
        super().__init__(detail=message, code=code)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    details = None
    if isinstance(exc, APIError):
        code, message, details = exc.code, exc.message, exc.details
    elif isinstance(exc, exceptions.ValidationError):
        code, message, details = "validation_error", "Ma'lumotlar noto'g'ri.", response.data
    else:
        detail = response.data.get("detail", "")
        code = getattr(detail, "code", None) or response.data.get("code") or "error"
        message = str(detail)

    response.data = {"error": {"code": code, "message": message, "details": details}}
    return response
