"""Errors the service layer raises; the API maps each one to an HTTP status through `status`."""

from __future__ import annotations


class ServiceError(Exception):
    """Base for errors the API maps to HTTP statuses."""

    status = 400


class NotFound(ServiceError):
    """The project, requirement, ticket or job does not exist."""

    status = 404


class Conflict(ServiceError):
    """The request clashes with the current state (for example a duplicate external id)."""

    status = 409


class Unavailable(ServiceError):
    """A dependency the request needs (an LLM, Qdrant) is not available."""

    status = 503
