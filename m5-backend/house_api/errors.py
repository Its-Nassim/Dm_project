"""Errors raised by the routes and turned into JSON responses by the application."""
from __future__ import annotations


class ApiError(Exception):
    """An error the client can act on. ``extra`` is merged into the JSON body."""

    def __init__(self, message: str, status: int = 400, **extra):
        super().__init__(message)
        self.message = message
        self.status = status
        self.extra = extra

    def to_dict(self) -> dict:
        return {"error": self.message, **self.extra}
