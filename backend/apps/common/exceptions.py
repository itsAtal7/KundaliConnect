"""Stable error codes and the DRF exception handler (API docs §1, §12)."""
import logging
import uuid

from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class APIError(exceptions.APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "VALIDATION_ERROR"
    default_detail = "Request could not be processed."
    default_code = "VALIDATION_ERROR"

    def __init__(self, message=None, code=None, errors=None):
        self.code = code or self.code
        self.errors = errors
        super().__init__(detail=message or self.default_detail, code=self.code)


class Conflict(APIError):
    status_code = status.HTTP_409_CONFLICT
    code = "CONFLICT"


class BusinessRuleViolation(APIError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "BUSINESS_RULE_VIOLATION"


class NotFound(APIError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "NOT_FOUND"
    default_detail = "Not found."


class PermissionDenied(APIError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "PERMISSION_DENIED"
    default_detail = "You do not have permission to perform this action."


class AccountSuspended(APIError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "ACCOUNT_SUSPENDED"
    default_detail = "This account is suspended."


def _as_list(value):
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    if isinstance(value, dict):
        return [str(item) for item in value.values()]
    return [str(value)]


def _flatten(detail):
    if isinstance(detail, dict):
        return {key: _as_list(value) for key, value in detail.items()}
    return {"non_field_errors": _as_list(detail)}


def _code_for(exc):
    if isinstance(exc, APIError):
        return exc.code
    if isinstance(exc, exceptions.ValidationError):
        return "VALIDATION_ERROR"
    if isinstance(exc, exceptions.NotAuthenticated):
        return "AUTH_REQUIRED"
    if isinstance(exc, exceptions.AuthenticationFailed):
        return "AUTH_REQUIRED"
    if isinstance(exc, exceptions.PermissionDenied):
        return "PERMISSION_DENIED"
    if isinstance(exc, (Http404, exceptions.NotFound)):
        return "NOT_FOUND"
    if isinstance(exc, exceptions.MethodNotAllowed):
        return "METHOD_NOT_ALLOWED"
    if isinstance(exc, exceptions.Throttled):
        return "RATE_LIMITED"
    if isinstance(exc, exceptions.APIException):
        return "SERVER_ERROR"
    return "SERVER_ERROR"


def envelope_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    request = context.get("request")
    request_id = getattr(request, "request_id", str(uuid.uuid4()))

    if response is None:
        logger.exception("Unhandled exception", exc_info=exc)
        code = "SERVER_ERROR"
        payload = {
            "success": False,
            "message": "Something went wrong. Please try again.",
            "code": code,
            "request_id": request_id,
        }
        response = Response(payload, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return response

    code = _code_for(exc)
    if isinstance(exc, exceptions.ValidationError):
        message = "Please correct the highlighted fields."
        errors = _flatten(exc.detail)
    elif isinstance(exc, APIError):
        message = str(exc.detail)
        errors = getattr(exc, "errors", None)
    elif isinstance(exc, exceptions.Throttled):
        message = "Too many requests. Please slow down."
        errors = None
    else:
        detail = getattr(exc, "detail", None)
        if detail is None and isinstance(exc, Http404):
            detail = "Not found."
        message = str(detail) if detail is not None else "Request could not be processed."
        errors = None

    payload = {
        "success": False,
        "message": message,
        "code": code,
        "request_id": request_id,
    }
    if errors:
        payload["errors"] = errors
    response.data = payload
    return response
