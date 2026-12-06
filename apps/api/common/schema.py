"""OpenAPI schema behaviour shared by the LifeLink AI API.

Most endpoints are hand-written ``APIView`` classes that validate input inside
the handler rather than exposing a ``serializer_class``. drf-spectacular emits
a warning and drops those operations from the schema. For this project we want
every route documented, so this schema class falls back to a free-form JSON
object when no serializer interface is available. Endpoints that do expose a
serializer (or use ``@extend_schema``) are still documented precisely.
"""
from __future__ import annotations

from drf_spectacular.openapi import AutoSchema
from drf_spectacular.types import OpenApiTypes
from rest_framework.generics import GenericAPIView
from rest_framework.views import APIView


class LifeLinkAutoSchema(AutoSchema):
    """Document hand-written APIViews without dropping their operations."""

    def _has_serializer_interface(self) -> bool:
        view = self.view
        return (
            callable(getattr(view, "get_serializer", None))
            or callable(getattr(view, "get_serializer_class", None))
            or hasattr(view, "serializer_class")
        )

    def _get_serializer(self):
        if isinstance(self.view, APIView) and not isinstance(self.view, GenericAPIView):
            if not self._has_serializer_interface():
                # Free-form JSON object: the real shape is validated in the
                # handler and described in the API documentation.
                return OpenApiTypes.OBJECT
        return super()._get_serializer()
