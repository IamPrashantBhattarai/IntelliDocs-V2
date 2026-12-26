"""Errors the API turns into a clear message and the right HTTP status code."""


class AppError(Exception):
    status_code = 500


class NotConfiguredError(AppError):
    """A key, model file or program is missing on the server."""

    status_code = 503


class UpstreamError(AppError):
    """An external service (Groq, Cloudinary) failed."""

    status_code = 502


class InvalidFileError(AppError):
    """The uploaded file cannot be used."""

    status_code = 422
