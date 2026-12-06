"""The API error shape and the error-code registry.

Every non-2xx response carries the same body (api-contracts §1.3):

```json
{ "error": { "code": "…", "message": "…", "params": {}, "details": [] } }
```

The API never sends display strings and never echoes user input back.
"""

import pytest
from httpx import AsyncClient

from app.core.errors import ERROR_CODES, ApiError, ErrorDetail


class TestErrorCodeRegistry:
    def test_every_code_is_lowercase_and_dotted(self) -> None:
        """Codes are stable lowercase dotted identifiers."""
        for code in ERROR_CODES:
            assert code == code.lower()
            assert " " not in code

    def test_every_code_maps_to_a_sane_status(self) -> None:
        """A code's status is one of the statuses the contract defines."""
        allowed = {200, 201, 202, 204, 400, 401, 403, 404, 409, 422, 429, 500}
        for code, status in ERROR_CODES.items():
            assert status in allowed, f"{code} has status {status}"

    def test_the_generic_codes_are_present(self) -> None:
        """The codes every module can raise."""
        assert ERROR_CODES["validation.failed"] == 422
        assert ERROR_CODES["not_found"] == 404
        assert ERROR_CODES["conflict.duplicate"] == 409
        assert ERROR_CODES["internal.error"] == 500

    def test_an_unknown_code_is_rejected_at_construction(self) -> None:
        """A typo in an error code is a programming error, caught early.

        Without this, a misspelled code would ship as a 500 and the frontend
        would have no catalogue entry to render.
        """
        with pytest.raises(ValueError, match="Unknown error code"):
            ApiError("batch.expiredd", "The batch expired.")


class TestApiError:
    def test_the_status_comes_from_the_registry(self) -> None:
        error = ApiError("not_found", "The resource was not found.")

        assert error.status_code == 404

    def test_the_status_can_be_overridden(self) -> None:
        error = ApiError("not_found", "The resource was not found.", status_code=410)

        assert error.status_code == 410

    def test_the_body_has_the_contract_shape(self) -> None:
        error = ApiError(
            "stock.insufficient",
            "Not enough stock.",
            params={"requested": 10, "available": 4},
        )

        body = error.to_response().model_dump()

        assert set(body) == {"error"}
        assert set(body["error"]) == {"code", "message", "params", "details"}
        assert body["error"]["code"] == "stock.insufficient"
        assert body["error"]["params"] == {"requested": 10, "available": 4}
        assert body["error"]["details"] == []

    def test_a_detail_carries_its_line_index(self) -> None:
        """A cart failure points at the offending line."""
        error = ApiError(
            "stock.insufficient",
            "Not enough stock.",
            details=[
                ErrorDetail(
                    line_index=2,
                    code="stock.insufficient",
                    params={"requested": 10, "available": 4},
                )
            ],
        )

        detail = error.to_response().model_dump()["error"]["details"][0]

        assert detail["line_index"] == 2
        assert detail["code"] == "stock.insufficient"


class TestErrorResponses:
    async def test_a_404_uses_the_error_shape(self, client: AsyncClient) -> None:
        """A missing route returns the standard envelope."""
        response = await client.get("/api/v1/does-not-exist")

        assert response.status_code == 404
        body = response.json()
        assert set(body) == {"error"}
        assert set(body["error"]) == {"code", "message", "params", "details"}
        assert body["error"]["code"] == "not_found"

    async def test_a_404_does_not_leak_a_traceback(self, client: AsyncClient) -> None:
        """No stack traces in an error response (api-contracts §1.3)."""
        response = await client.get("/api/v1/does-not-exist")

        text = response.text.lower()
        for leak in ("traceback", 'file "', "site-packages", "app/api/"):
            assert leak not in text

    async def test_a_405_uses_the_error_shape(self, client: AsyncClient) -> None:
        """A wrong method on a real route returns the standard envelope."""
        response = await client.post("/api/v1/health")

        assert response.status_code == 405
        assert response.json()["error"]["code"] == "not_found"

    async def test_a_validation_failure_lists_the_offending_fields(
        self, client: AsyncClient
    ) -> None:
        """Pydantic errors are converted to `details` (api-contracts §1.3)."""
        from fastapi import APIRouter, Query
        from httpx import ASGITransport

        from app.main import create_app

        router = APIRouter()

        @router.get("/api/v1/_test/echo")
        def echo(value: int = Query(...)) -> dict[str, int]:
            return {"value": value}

        app = create_app()
        app.include_router(router)

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as test_client:
            response = await test_client.get("/api/v1/_test/echo?value=not-a-number")

        assert response.status_code == 422
        body = response.json()
        assert body["error"]["code"] == "validation.failed"
        assert body["error"]["details"]
        # The field is named with its location, so the frontend can point at
        # the right input.
        assert body["error"]["details"][0]["params"]["field"] == "query.value"

    async def test_a_validation_failure_does_not_echo_the_input(
        self, client: AsyncClient
    ) -> None:
        """The API does not echo user input back (spec §10)."""
        from fastapi import APIRouter, Query
        from httpx import ASGITransport

        from app.main import create_app

        router = APIRouter()

        @router.get("/api/v1/_test/secret")
        def secret(value: int = Query(...)) -> dict[str, int]:
            return {"value": value}

        app = create_app()
        app.include_router(router)

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as test_client:
            response = await test_client.get(
                "/api/v1/_test/secret?value=sensitive-user-input"
            )

        assert response.status_code == 422
        assert "sensitive-user-input" not in response.text
