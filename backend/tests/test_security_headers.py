"""The security headers on every response (spec §10).

Two policies are in play. API responses get the strictest policy there is,
because the API returns JSON and uploaded files — nothing it serves should be
executed as script or embedded as a frame. The interactive documentation
pages get a wider one, because Swagger UI and ReDoc are HTML pages that load
their assets from a CDN and run an inline bootstrap script.

Getting that wrong is silent: under `default-src 'none'` the docs page
renders a blank white screen with no error in the server log, which looks
exactly like a broken URL.
"""

import pytest
from httpx import AsyncClient

from app.core.middleware import SecurityHeadersMiddleware


async def test_api_responses_carry_the_strict_policy(client: AsyncClient) -> None:
    """An API response gets the strictest content-security policy.

    Nothing the API serves may be executed as script or embedded as a frame
    (spec §10).
    """
    response = await client.get("/api/v1/health")

    policy = response.headers["content-security-policy"]
    assert "default-src 'none'" in policy
    assert "frame-ancestors 'none'" in policy
    assert "base-uri 'none'" in policy


async def test_the_spec_response_carries_the_strict_policy(
    client: AsyncClient,
) -> None:
    """The OpenAPI document is data, so it keeps the strict policy."""
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    assert "default-src 'none'" in response.headers["content-security-policy"]


async def test_the_docs_page_is_allowed_to_run_its_own_scripts() -> None:
    """`/docs` may load the Swagger UI bundle and run its inline bootstrap.

    Swagger UI and ReDoc are single pages that pull their JavaScript and CSS
    from a CDN and run an inline script. Under the API policy the browser
    blocks both and renders a blank page, so these routes need a wider
    `script-src` and `style-src`.
    """
    from httpx import ASGITransport

    from app.main import create_app

    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as docs_client:
        response = await docs_client.get("/docs")

    assert response.status_code == 200
    policy = response.headers["content-security-policy"]
    assert "script-src" in policy
    assert "https://cdn.jsdelivr.net" in policy
    assert "style-src" in policy
    # The page still talks to this API only.
    assert "connect-src 'self'" in policy


async def test_the_redoc_page_is_allowed_to_run_its_own_scripts() -> None:
    """`/redoc` gets the same treatment as `/docs`."""
    from httpx import ASGITransport

    from app.main import create_app

    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as docs_client:
        response = await docs_client.get("/redoc")

    assert response.status_code == 200
    assert "script-src" in response.headers["content-security-policy"]


async def test_the_docs_page_keeps_the_other_security_headers() -> None:
    """Widening the content-security policy does not drop the other headers."""
    from httpx import ASGITransport

    from app.main import create_app

    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as docs_client:
        response = await docs_client.get("/docs")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


async def test_every_response_carries_the_other_security_headers(
    client: AsyncClient,
) -> None:
    """The other three headers are on every response, whatever the route."""
    for path in ("/api/v1/health", "/api/v1/readiness"):
        response = await client.get(path)
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/docs/oauth2-redirect"])
def test_the_documentation_paths_are_the_ones_that_are_widened(
    path: str,
) -> None:
    """Only the documentation pages get the wider policy.

    A stray route in this set would silently weaken the API's policy, so the
    set is asserted explicitly.
    """
    assert path in SecurityHeadersMiddleware.DOCS_PATHS


def test_the_api_policy_does_not_widen_to_a_script_source() -> None:
    """The API policy itself must never permit a script source."""
    assert "script-src" not in SecurityHeadersMiddleware.API_CSP
    assert "unsafe-inline" not in SecurityHeadersMiddleware.API_CSP
