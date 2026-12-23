"""Errors a caller caused. The API turns them into 4xx responses."""


class LedgerError(Exception):
    status = 400


class NotFound(LedgerError):
    status = 404


class Invalid(LedgerError):
    status = 422
