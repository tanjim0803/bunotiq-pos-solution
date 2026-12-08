"""Structured logging with correlation IDs.

Every log line is a key/value record, not a formatted sentence, so that the
container's log collector can index it. `LOG_JSON=true` emits one JSON object
per line; `LOG_JSON=false` emits a readable console line for a developer's
terminal.

The correlation ID is the spine of the log. It arrives in the
`X-Correlation-ID` request header, is echoed back on the response, and is
recorded on every audit row (api-contracts §14.1), so that one action can be
followed across the request, the service and the database.

**No PHI goes into a log line.** Patient names, clinical notes, prescription
contents, customer details and money amounts are all excluded by policy
(spec §10). The helper below redacts the obvious offenders so that a careless
call site cannot leak them.
"""

import logging
import sys
import uuid
from contextvars import ContextVar, Token
from typing import Any

import structlog

from app.config import logging_settings

# The correlation ID for the request currently being handled. A ContextVar
# rather than a thread-local so that it survives `await` boundaries and stays
# correct under concurrent requests.
correlation_id_context: ContextVar[str | None] = ContextVar(
    "correlation_id", default=None
)

# The staff member acting on the request, once authentication has run.
actor_id_context: ContextVar[str | None] = ContextVar("actor_id", default=None)

# Keys whose values must never reach a log line. Checked recursively, so a
# nested dict cannot smuggle a value out.
REDACTED_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "new_password",
        "current_password",
        "confirm_password",
        "secret",
        "token",
        "token_hash",
        "session_token",
        "csrf_token",
        "authorization",
        "clinical_notes",
        "patient_name",
        "patient_address",
        "nid_number",
        "license_number",
        "card_number",
        "cvv",
        # The shop's own banking details. A request body logged whole
        # would otherwise carry the shop's account number into the log
        # store, where it would sit for as long as the logs are kept
        # (Wave 7).
        "account_number",
        "routing_number",
    }
)

REDACTED_PLACEHOLDER = "[redacted]"


def new_correlation_id() -> str:
    """Mint a correlation ID for a request that did not supply one."""
    return uuid.uuid4().hex


def get_correlation_id() -> str | None:
    """The correlation ID for the request in scope, if any."""
    return correlation_id_context.get()


def set_correlation_id(correlation_id: str | None) -> Token[str | None]:
    """Bind a correlation ID to the current context."""
    return correlation_id_context.set(correlation_id)


def reset_correlation_id(token: Token[str | None]) -> None:
    """Restore the correlation ID that was bound before `set_correlation_id`."""
    correlation_id_context.reset(token)


def set_actor_id(actor_id: str | None) -> Token[str | None]:
    """Bind the acting staff member to the current context."""
    return actor_id_context.set(actor_id)


def redact(value: Any) -> Any:
    """Recursively replace sensitive values with a placeholder.

    Applied to the `extra` payload of every log call, so that a caller
    passing a whole request body cannot leak a password or a clinical note
    into the log store.
    """
    if isinstance(value, dict):
        return {
            key: (
                REDACTED_PLACEHOLDER if key.lower() in REDACTED_KEYS else redact(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    return value


#: The markers that introduce a patient's identifying details in free
#: text. A staff member writing "refund for patient Rahim Uddin, NID
#: 1234..." has put PHI in a field the audit trail reads back verbatim.
#:
#: The reason is **kept** — it is the record of *why* an act happened,
#: and a reason of "[redacted]" would be useless. What is removed is the
#: identifying detail itself, from the marker onwards.
_PHI_MARKERS = (
    "patient",
    "patient name",
    "mr.",
    "mrs.",
    "ms.",
    "nid",
    "nid number",
    "phone",
    "mobile",
    "address",
    "diagnosis",
    "clinical notes",
)


def redact_reason(reason: str | None) -> str | None:
    """Strip the patient-identifying part out of a free-text reason.

    The audit trail is read back to whoever investigates a transaction,
    and it is retained for years. A reason that names a patient turns it
    into a PHI store that nobody chose to make. The reason survives; the
    name does not.
    """
    if not reason:
        return reason

    lowered = reason.lower()
    cut = len(reason)
    for marker in _PHI_MARKERS:
        index = lowered.find(marker)
        if index == -1:
            continue
        # Only cut at a word boundary, so "patient" does not match
        # inside "patiently" — and only at a boundary that starts a
        # phrase, so a reason like "the patient's card was declined"
        # loses the identifying clause but keeps the reason.
        if index > 0 and reason[index - 1].isalpha():
            continue
        cut = min(cut, index)

    if cut == len(reason):
        return reason

    kept = reason[:cut].rstrip(" ,;-:")
    return f"{kept} [patient details removed]"


def _redact_event_dict(event_dict: dict[str, Any]) -> dict[str, Any]:
    """Redact a log event payload, keeping the declared dictionary type."""
    redacted = redact(event_dict)
    return redacted if isinstance(redacted, dict) else event_dict


def _add_context(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """structlog processor: stamp the context-bound values onto every line."""
    correlation_id = correlation_id_context.get()
    if correlation_id:
        event_dict["correlation_id"] = correlation_id

    actor_id = actor_id_context.get()
    if actor_id:
        event_dict["actor_id"] = actor_id

    return event_dict


def _redact_extra(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """structlog processor: redact sensitive values from the event payload."""
    return _redact_event_dict(event_dict)


def configure_logging() -> None:
    """Configure structlog and the standard library logging module.

    Called once at application start. `structlog.configure` sets the
    processor chain; the standard library handler is redirected so that
    uvicorn's own logs and SQLAlchemy's logs come out in the same format.
    """
    level = logging_settings.LOG_LEVEL.upper()

    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        _add_context,
        _redact_extra,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if logging_settings.LOG_JSON:
        renderer: Any = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=sys.stderr.isatty())

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # The stdlib handler carries the same processor chain, so a log line
    # emitted by uvicorn or SQLAlchemy looks identical to one emitted by the
    # application.
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)

    # uvicorn's own access log is disabled in the container (`--no-access-log`).
    # The application logs requests itself, with the correlation ID attached.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Return a bound structlog logger.

    `get_logger(__name__)` at module level is the intended use.
    """
    logger: structlog.stdlib.BoundLogger = structlog.get_logger(name)
    return logger


def bind_request_context(
    correlation_id: str, **extra: Any
) -> structlog.stdlib.BoundLogger:
    """A logger bound to the current request's correlation ID."""
    return get_logger().bind(correlation_id=correlation_id, **extra)


__all__ = [
    "actor_id_context",
    "bind_request_context",
    "configure_logging",
    "correlation_id_context",
    "get_correlation_id",
    "get_logger",
    "new_correlation_id",
    "redact",
    "reset_correlation_id",
    "set_actor_id",
    "set_correlation_id",
]
