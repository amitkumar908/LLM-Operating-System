"""Public inference failures. Only these fixed messages cross the application boundary."""

import json
import math
import ssl
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from enum import StrEnum

import httpx

from nanobot.permissions.policy import UncertainOutcomeError


class Failure(StrEnum):
    INVALID = "invalid_request"
    DENIED = "permission_denied"
    CONFIG = "configuration"
    AUTH = "authentication"
    UNSUPPORTED = "unsupported"
    CONTEXT = "context_limit"
    OUTPUT = "output_limit"
    RATE = "rate_limit"
    QUOTA = "quota"
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    UNCERTAIN = "uncertain"
    MALFORMED = "malformed_arguments"
    EMPTY = "empty_response"
    INVALID_RESPONSE = "invalid_response"
    REFUSAL = "refusal"
    TOOL = "tool_failed"
    ARCHIVE = "archive_failed"
    BUDGET = "budget_exhausted"


PUBLIC = {
    Failure.INVALID: (422, "Invalid model request"), Failure.DENIED: (403, "Operation denied by workspace policy"),
    Failure.CONFIG: (503, "Model configuration is unavailable"), Failure.AUTH: (503, "Check the configured model credentials"),
    Failure.UNSUPPORTED: (422, "The configured model does not support this request"),
    Failure.CONTEXT: (413, "This request exceeds the model context budget"),
    Failure.OUTPUT: (422, "The model reached its output limit"), Failure.RATE: (429, "Model rate limit reached"),
    Failure.QUOTA: (429, "Model quota exhausted"), Failure.UNAVAILABLE: (503, "Model service unavailable"),
    Failure.TIMEOUT: (504, "Model request timed out"), Failure.CANCELLED: (499, "Model request cancelled"),
    Failure.UNCERTAIN: (504, "Operation outcome is uncertain. Check its state before retrying."),
    Failure.MALFORMED: (422, "The model supplied invalid tool arguments"),
    Failure.EMPTY: (502, "The model returned an empty answer"), Failure.INVALID_RESPONSE: (502, "Invalid model response"),
    Failure.REFUSAL: (422, "The model declined this request"), Failure.TOOL: (422, "Workspace operation failed"),
    Failure.ARCHIVE: (503, "Memory archival failed. The session was preserved."),
    Failure.BUDGET: (422, "Task execution budget exhausted"),
}


class InferenceError(RuntimeError):
    def __init__(self, code: Failure, *, temporary=False, retry_after=None):
        self.code = code
        self.status, message = PUBLIC[code]
        self.retryable = temporary and code in {Failure.RATE, Failure.UNAVAILABLE, Failure.TIMEOUT}
        self.retry_after = retry_after
        super().__init__(message)


def retry_delay(value):
    if not value:
        return None
    try:
        seconds = float(value)
    except (ValueError, TypeError):
        try:
            seconds = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return None
    return max(0, seconds) if math.isfinite(seconds) else None


def classify(exc):
    if isinstance(exc, InferenceError):
        return exc
    if isinstance(exc, UncertainOutcomeError):
        return InferenceError(Failure.UNCERTAIN)
    cause = exc
    visited = set()
    while cause is not None and id(cause) not in visited:
        visited.add(id(cause))
        if isinstance(cause, ssl.SSLCertVerificationError):
            return InferenceError(Failure.CONFIG)
        cause = cause.__cause__
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)) or type(exc).__name__ in {"APITimeoutError", "Timeout"}:
        return InferenceError(Failure.TIMEOUT, temporary=True)
    if isinstance(exc, httpx.NetworkError) or type(exc).__name__ in {"APIConnectionError", "ServiceUnavailableError"}:
        return InferenceError(Failure.UNAVAILABLE, temporary=True)
    response = getattr(exc, "response", None)
    status = getattr(exc, "status_code", None) or getattr(response, "status_code", None)
    body = getattr(exc, "body", None)
    if not isinstance(body, dict) and isinstance(response, httpx.Response):
        try:
            body = response.json()
        except (ValueError, httpx.ResponseNotRead):
            body = None
    details = body.get("error", body) if isinstance(body, dict) else {}
    code = details.get("code") if isinstance(details, dict) else None
    if code in ("insufficient_quota", "billing_hard_limit_reached", "usage_limit_reached"):
        return InferenceError(Failure.QUOTA)
    if code in ("context_length_exceeded", "context_window_exceeded") or type(exc).__name__ == "ContextWindowExceededError":
        return InferenceError(Failure.CONTEXT)
    if code in ("unsupported_parameter", "model_not_found", "unsupported_value") or type(exc).__name__ == "UnsupportedParamsError":
        return InferenceError(Failure.UNSUPPORTED)
    fixed = {400: Failure.INVALID, 401: Failure.AUTH, 403: Failure.AUTH, 404: Failure.UNSUPPORTED,
             413: Failure.CONTEXT, 422: Failure.INVALID, 499: Failure.CANCELLED}
    if status in fixed:
        return InferenceError(fixed[status])
    transient = {408: Failure.TIMEOUT, 429: Failure.RATE, 500: Failure.UNAVAILABLE,
                 502: Failure.UNAVAILABLE, 503: Failure.UNAVAILABLE, 504: Failure.TIMEOUT}
    if status in transient:
        headers = getattr(response, "headers", {})
        wait = retry_delay(headers.get("retry-after"))
        milliseconds = retry_delay(headers.get("retry-after-ms"))
        if milliseconds is not None:
            wait = max(wait or 0, milliseconds / 1000)
        return InferenceError(transient[status], temporary=headers.get("x-should-retry", "").lower() != "false",
                              retry_after=wait)
    if isinstance(exc, (ValueError, TypeError, IndexError, AttributeError)):
        return InferenceError(Failure.INVALID_RESPONSE)
    return InferenceError(Failure.UNAVAILABLE)


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InferenceError(Failure.MALFORMED)
    return result


def reject_constant(_value):
    raise InferenceError(Failure.MALFORMED)


def arguments(value):
    try:
        result = json.loads(value, object_pairs_hook=unique_fields, parse_constant=reject_constant) if isinstance(value, str) else value
    except (ValueError, RecursionError):
        raise InferenceError(Failure.MALFORMED) from None
    if not isinstance(result, dict):
        raise InferenceError(Failure.MALFORMED)
    return result
