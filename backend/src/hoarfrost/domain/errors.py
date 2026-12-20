"""Typed domain error classes translated by handlers to the RULES.md section 8 error model."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for expected domain errors."""


class NotFound(DomainError):
    """Raised when a requested resource or fixture does not exist or is invalid."""


class UpstreamUnavailable(DomainError):
    """Raised when an external dependency fails after retries."""
