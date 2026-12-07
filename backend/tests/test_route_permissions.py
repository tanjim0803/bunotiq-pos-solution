"""The routes the Phase 8 security review closed.

The review found a class of route that was **authenticated but not
authorised**: the route required a session, so it was not open to the
world, but it declared no permission, so it was open to *every signed-in
staff member*. A cashier could read the shop's terminals, the shop's
tenders and the shop's map of who may do what.

Each test here says the same thing about one of those routes: a
staff member without the right is refused, and a staff member with the
right is not.

The rule under test is the review's own: **the frontend's permission
matrix is a UI aid, never the enforcement point.** A button that is
hidden in the browser is not a control; the server is.
"""

import uuid

from httpx import AsyncClient
from sqlalchemy import select

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _signed_in(client: AsyncClient, role_key: str | None) -> str:
    """Sign a client in as a staff member with a given role.

    A `role_key` of `None` signs in a staff member with **no roles at
    all** — which is the cleanest case of "authenticated but not
    authorised": the session is perfectly valid, and the member holds
    nothing.

    Returns the member's email, so a test can sign the same person in
    again under a different role.
    """
    email = f"perm-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        member = StaffMember(
            staff_code=f"PRM-{uuid.uuid4().hex[:8]}",
            full_name="Permission Tester",
            email=email,
            password_hash=hash_password(PASSWORD),
            language="en",
            status="active",
            is_owner=False,
            notification_preferences={},
        )
        session.add(member)
        await session.flush()

        if role_key is not None:
            role = (
                await session.execute(select(Role).where(Role.role_key == role_key))
            ).scalar_one()
            session.add(StaffRole(staff_member_id=member.id, role_id=role.id))

        await session.commit()

    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return email


async def _sign_in(client: AsyncClient, email: str) -> None:
    """Sign a client in as an existing account."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text


def _csrf(client: AsyncClient) -> str:
    """The CSRF token the client is holding.

    A write on a cookie-authenticated route needs the double-submit
    token: the header value must match the cookie.
    """
    for cookie in client.cookies.jar:
        if cookie.name == "bunotiq_csrf":
            return cookie.value or ""
    return ""


async def _denied(response) -> None:
    """Assert the response is a permission refusal."""
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


class TestTheDeviceList:
    """`GET /api/v1/devices` — the shop's terminals.

    The list carries the terminals' names, their serial numbers and who
    approved them: the shape of the shop's hardware and who is
    accountable for it. A cashier has no business reading it.
    """

    async def test_a_cashier_may_not_list_the_terminals(
        self, client: AsyncClient
    ) -> None:
        """The list is a management view."""
        await _signed_in(client, "cashier")

        response = await client.get("/api/v1/devices")

        await _denied(response)

    async def test_a_manager_may_list_the_terminals(self, client: AsyncClient) -> None:
        """A Manager supervises the shop's terminals."""
        await _signed_in(client, "manager")

        response = await client.get("/api/v1/devices")

        assert response.status_code == 200, response.text

    async def test_a_cashier_may_not_read_one_terminal(
        self, client: AsyncClient
    ) -> None:
        """Reading one terminal is the same view as listing them."""
        await _signed_in(client, "cashier")

        response = await client.get(f"/api/v1/devices/{uuid.uuid4()}")

        await _denied(response)


class TestTheDeviceRegistration:
    """`POST /api/v1/devices` — minting a credential for a terminal.

    Registration is the step that creates a credential, so it needs the
    same right as approving one.
    """

    async def test_a_cashier_may_not_register_a_terminal(
        self, client: AsyncClient
    ) -> None:
        """A cashier cannot mint a terminal's credential."""
        await _signed_in(client, "cashier")

        response = await client.post(
            "/api/v1/devices",
            json={"device_name": "Till 09", "device_type": "pos"},
        )

        await _denied(response)

    async def test_an_administrator_may_register_a_terminal(
        self, client: AsyncClient
    ) -> None:
        """An Administrator may."""
        await _signed_in(client, "administrator")

        response = await client.post(
            "/api/v1/devices",
            json={"device_name": "Till 09", "device_type": "pos"},
            headers={"X-CSRF-Token": _csrf(client)},
        )

        assert response.status_code == 201, response.text


class TestTheTenders:
    """`GET /api/v1/payment-methods` — the tenders the till accepts.

    The till needs this to ring up a sale, so it is gated by the right
    to **open the till**, not by a management permission.
    """

    async def test_a_cashier_may_read_the_tenders(self, client: AsyncClient) -> None:
        """A cashier runs the till, so a cashier may read the tenders."""
        await _signed_in(client, "cashier")

        response = await client.get("/api/v1/payment-methods")

        assert response.status_code == 200, response.text

    async def test_an_inventory_clerk_may_not_read_the_tenders(
        self, client: AsyncClient
    ) -> None:
        """The Inventory Clerk does not run the till."""
        await _signed_in(client, "inventory-clerk")

        response = await client.get("/api/v1/payment-methods")

        await _denied(response)


class TestTheRoleCatalogue:
    """`GET /api/v1/roles` and `GET /api/v1/permissions`.

    The catalogue is the map of who may do what in this pharmacy.
    Reading it is not changing it, but it is still management's view.
    """

    async def test_a_cashier_may_not_read_the_roles(self, client: AsyncClient) -> None:
        """The roles are not a till view."""
        await _signed_in(client, "cashier")

        response = await client.get("/api/v1/roles")

        await _denied(response)

    async def test_a_cashier_may_not_read_the_permission_catalogue(
        self, client: AsyncClient
    ) -> None:
        """The permission catalogue is the same view."""
        await _signed_in(client, "cashier")

        response = await client.get("/api/v1/permissions")

        await _denied(response)

    async def test_a_manager_may_read_the_roles(self, client: AsyncClient) -> None:
        """A Manager supervises the staff and what they may do."""
        await _signed_in(client, "manager")

        response = await client.get("/api/v1/roles")

        assert response.status_code == 200, response.text

    async def test_a_manager_may_not_change_a_role(self, client: AsyncClient) -> None:
        """Reading the catalogue does not come with the right to change it.

        This is the distinction the two permissions exist to draw: a
        Manager may see what each role may do, but changing what a role
        may do is the Administrator's alone.
        """
        await _signed_in(client, "manager")

        response = await client.post(
            "/api/v1/roles",
            json={"name": "A new role", "description": "should be refused"},
        )

        await _denied(response)


class TestTheSyncStatus:
    """`GET /sync/status` — the calling device's own sync state.

    The status is the device's own cursors and counts, so it is gated
    by the same right as a pull: a staff member who may not sync has no
    business asking what the sync is doing.
    """

    async def test_a_cashier_may_read_the_sync_status(
        self, client: AsyncClient
    ) -> None:
        """A cashier syncs, so a cashier passes the permission gate.

        The request still fails at the **device** door — there is no
        device credential on it — but the refusal is the device's, not
        a permission's. That distinction is what this test is about: a
        member who may sync is not stopped by the permission.
        """
        await _signed_in(client, "cashier")

        response = await client.get("/api/v1/sync/status")

        assert response.status_code in (401, 403, 404), response.text
        assert response.json()["error"]["code"] != "permission.denied"

    async def test_a_member_without_the_sync_right_may_not_read_the_status(
        self, client: AsyncClient
    ) -> None:
        """A staff member who may not sync may not ask about the sync."""
        await _signed_in(client, None)

        response = await client.get("/api/v1/sync/status")

        await _denied(response)
