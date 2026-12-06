"""Structured logging and the correlation ID.

The correlation ID is the spine of the log: it arrives in a request header,
is bound to the logging context for the duration of the request, and is
echoed back so the caller can quote it.

**No PHI goes into a log line** (spec §10). The redaction test below is the
one that matters here.
"""

import json
import logging

import pytest
from httpx import AsyncClient

from app.core.logging import (
    REDACTED_PLACEHOLDER,
    configure_logging,
    get_correlation_id,
    get_logger,
    new_correlation_id,
    redact,
    reset_correlation_id,
    set_correlation_id,
)


class TestCorrelationId:
    def test_a_correlation_id_is_generated_when_none_is_supplied(self) -> None:
        assert len(new_correlation_id()) == 32

    def test_the_id_is_bound_to_the_context(self) -> None:
        token = set_correlation_id("abc123")
        try:
            assert get_correlation_id() == "abc123"
        finally:
            reset_correlation_id(token)

    def test_resetting_restores_the_previous_value(self) -> None:
        outer = set_correlation_id("outer")
        try:
            inner = set_correlation_id("inner")
            try:
                assert get_correlation_id() == "inner"
            finally:
                reset_correlation_id(inner)
            assert get_correlation_id() == "outer"
        finally:
            reset_correlation_id(outer)

        assert get_correlation_id() is None


class TestRedaction:
    """Sensitive values must never reach a log line."""

    @pytest.mark.parametrize(
        "key",
        [
            "password",
            "password_hash",
            "secret",
            "token",
            "csrf_token",
            "clinical_notes",
            "patient_name",
            "nid_number",
            "card_number",
            "cvv",
        ],
    )
    def test_a_sensitive_key_is_redacted(self, key: str) -> None:
        redacted = redact({key: "sensitive-value"})

        assert redacted[key] == REDACTED_PLACEHOLDER

    def test_redaction_reaches_nested_structures(self) -> None:
        """A nested dict cannot smuggle a value out."""
        redacted = redact({"outer": {"inner": {"password": "hunter2"}}})

        assert redacted["outer"]["inner"]["password"] == REDACTED_PLACEHOLDER

    def test_redaction_reaches_lists(self) -> None:
        redacted = redact({"items": [{"token": "abc"}, {"safe": "value"}]})

        assert redacted["items"][0]["token"] == REDACTED_PLACEHOLDER
        assert redacted["items"][1]["safe"] == "value"

    def test_ordinary_values_are_untouched(self) -> None:
        payload = {"sale_id": "123", "total": "100.50"}

        assert redact(payload) == payload


class TestJsonRendering:
    def test_a_log_line_is_one_json_object(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """`LOG_JSON=true` emits one JSON object per line.

        This is what the container's log collector wants: a line is a record,
        not a sentence to be parsed.
        """
        from app.config import logging_settings

        monkeypatch.setattr(logging_settings, "LOG_JSON", True)

        root = logging.getLogger()
        original_handlers = root.handlers
        original_level = root.level
        try:
            configure_logging()
            get_logger("test").info("something.happened", count=3)
        finally:
            root.handlers = original_handlers
            root.setLevel(original_level)

        line = capsys.readouterr().out.strip()
        record = json.loads(line)

        assert record["event"] == "something.happened"
        assert record["count"] == 3
        assert record["level"] == "info"
        assert "timestamp" in record

    def test_a_sensitive_value_never_reaches_the_output(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The redaction runs on the way out, not only at the call site."""
        from app.config import logging_settings

        monkeypatch.setattr(logging_settings, "LOG_JSON", True)

        root = logging.getLogger()
        original_handlers = root.handlers
        original_level = root.level
        try:
            configure_logging()
            get_logger("test").info("login.attempt", password="hunter2")
        finally:
            root.handlers = original_handlers
            root.setLevel(original_level)

        output = capsys.readouterr().out

        assert "hunter2" not in output
        assert REDACTED_PLACEHOLDER in output

    def test_the_correlation_id_is_stamped_onto_the_line(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The correlation ID ties the log line to the request."""
        from app.config import logging_settings

        monkeypatch.setattr(logging_settings, "LOG_JSON", True)

        root = logging.getLogger()
        original_handlers = root.handlers
        original_level = root.level
        token = set_correlation_id("trace-xyz")
        try:
            configure_logging()
            get_logger("test").info("something.happened")
        finally:
            reset_correlation_id(token)
            root.handlers = original_handlers
            root.setLevel(original_level)

        record = json.loads(capsys.readouterr().out.strip())

        assert record["correlation_id"] == "trace-xyz"


class TestRequestScoping:
    async def test_the_supplied_correlation_id_is_used_and_echoed(
        self, client: AsyncClient
    ) -> None:
        """A trace spans the frontend, the API and the proxy."""
        response = await client.get(
            "/api/v1/health", headers={"X-Correlation-ID": "trace-abc-123"}
        )

        assert response.status_code == 200
        assert response.headers["X-Correlation-ID"] == "trace-abc-123"

    async def test_a_correlation_id_is_generated_when_none_is_supplied(
        self, client: AsyncClient
    ) -> None:
        """The caller always gets an ID back, even without sending one."""
        response = await client.get("/api/v1/health")

        assert response.status_code == 200
        assert response.headers["X-Correlation-ID"]

    async def test_the_correlation_id_is_reported_on_the_response(
        self, client: AsyncClient
    ) -> None:
        """The header is exposed to the browser, so the frontend can quote it."""
        response = await client.get("/api/v1/health")

        assert "x-correlation-id" in {header.lower() for header in response.headers}
