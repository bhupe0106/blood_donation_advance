"""Standardised API error envelope + validation error handling."""
import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.db import IntegrityError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.exceptions import ErrorDetail
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class DomainError(exceptions.APIException):
    """Business-rule violation with a stable machine-readable code."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "The operation could not be completed."
    default_code = "domain_error"

    def __init__(self, detail=None, code=None, status_code=None):
        resolved_code = code or self.default_code
        super().__init__(detail or self.default_detail, resolved_code)
        # Keep the machine-readable code on the instance so callers and the
        # error envelope never fall back to the generic parent code.
        self.default_code = resolved_code
        if status_code:
            self.status_code = status_code


class ConflictError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"


class ConsentError(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "consent_required"


class StateTransitionError(ConflictError):
    default_code = "invalid_state_transition"


class NotFoundError(DomainError):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "not_found"


def _flatten_details(detail):
    if isinstance(detail, dict):
        return {str(k): _flatten_details(v) for k, v in detail.items()}
    if isinstance(detail, (list, tuple)):
        return [_flatten_details(v) for v in detail]
    return str(detail)


def api_exception_handler(exc, context):
    if isinstance(exc, IntegrityError):
        logger.warning("Integrity error on %s", context.get("view"))
        return Response(
            {"error": {"code": "integrity_error", "message": "The operation conflicts with existing data."}},
            status=status.HTTP_409_CONFLICT,
        )
    if isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        if isinstance(exc, Http404):
            response = Response(status=status.HTTP_404_NOT_FOUND)
        else:
            logger.exception("Unhandled API error", exc_info=exc)
            return Response(
                {"error": {"code": "server_error", "message": "An unexpected error occurred. Please try again."}},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    detail = response.data
    code = "error"
    if isinstance(exc, exceptions.APIException):
        code = getattr(exc, "default_code", None) or "error"
        # ``DomainError`` passes a machine-readable code into ``APIException``;
        # DRF stores it on the ErrorDetail rather than on the exception.
        if isinstance(exc.detail, ErrorDetail) and exc.detail.code:
            code = exc.detail.code
        if isinstance(detail, dict) and "detail" in detail:
            # Serializer validation errors use ``{"detail": ..., "code": ...}``.
            if detail.get("code"):
                code = detail["code"]
            detail = detail["detail"]
            if isinstance(detail, (list, tuple)) and detail:
                detail = detail[0]
    elif response.status_code == 404:
        code = "not_found"

    if isinstance(detail, ErrorDetail):
        if detail.code:
            code = detail.code
        detail = str(detail)
    if isinstance(detail, (str,)):
        message = detail
        fields = None
    elif isinstance(detail, dict) and "code" in detail:
        message = detail.get("message", "Request failed.")
        fields = detail.get("fields")
        code = detail.get("code", code)
    else:
        message = "Please correct the highlighted fields."
        fields = _flatten_details(detail)

    response.data = {"error": {"code": str(code), "message": message, "fields": fields}}
    return response
