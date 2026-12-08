"""The bank accounts, the appearance and the tender switch.

Phase 9's Wave 7 closed the **last three gaps**: the shop's bank
account details, the shop's colour palette, and the switch that turns a
tender off.

The rules under test:

- **The bank account is soft-deleted, never removed.** The bank details
  appear on an invoice, and an invoice is paper that has already been
  handed to a customer. A hard delete would leave that paper pointing
  at an account that no longer exists.

- **One default at a time.** Setting a new default demotes the old one
  in the same transaction.

- **The account number is redacted from the logs.** `REDACTED_KEYS`
  carries `account_number` and `routing_number`, so a request body
  logged whole cannot carry the shop's banking detail into the log
  store. The account number is carried **whole** in the response —
  the owner typed it in and needs to read it back.

- **The palette is an override, not the palette.** The design system's
  colours stay compiled into `globals.css`; the table holds what the
  shop has changed, and an empty map is a valid answer.

- **A tender that has been used is deactivated, never deleted.** The
  sale's `payment_method_id` points at it and the receipt must keep its
  reference. Turning a tender off removes it from
  `GET /payment-methods`, so the till and the settings screen read the
  same answer.

- **The last tender cannot be turned off.** A shop with no tender at
  all cannot take money.
"""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.core.logging import REDACTED_KEYS, redact
from app.database.session import AsyncSessionLocal
from app.models.payment_methods import PaymentMethod

# --- helpers -----------------------------------------------------------------


async def _staff_with_permissions(permission_keys: list[str]) -> tuple[str, str]:
    """Create a staff member holding exactly these permissions.

    Returns the email and the password.
    """
    from app.core.passwords import hash_password
    from app.models.permissions import Permission
    from app.models.role_permissions import RolePermission
    from app.models.roles import Role
    from app.models.staff_members import StaffMember
    from app.models.staff_roles import StaffRole

    email = f"wave7-{uuid.uuid4().hex[:12]}@bunotiq.test"
    password = "Correct-Horse-9"  # noqa: S105 — a test fixture

    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=f"wave7-{uuid.uuid4().hex[:8]}",
            name="Wave 7",
            description="Holds exactly the permissions the test names.",
            is_system=False,
        )
        session.add(role)
        await session.flush()

        member = StaffMember(
            staff_code=f"W7-{uuid.uuid4().hex[:8]}",
            full_name="Wave Seven",
            email=email,
            password_hash=hash_password(password),
            password_changed_at=datetime.now(UTC),
            must_change_password=False,
            language="en",
            status="active",
            is_owner=False,
            two_factor_enabled=False,
            notification_preferences={},
        )
        session.add(member)
        await session.flush()

        session.add(
            StaffRole(
                staff_member_id=member.id,
                role_id=role.id,
                assigned_by=member.id,
            )
        )

        if permission_keys:
            permissions = (
                (
                    await session.execute(
                        select(Permission).where(
                            Permission.permission_key.in_(permission_keys)
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(permissions) == len(permission_keys), (
                "A permission the test names is not in the catalogue: "
                f"{set(permission_keys) - {p.permission_key for p in permissions}}"
            )
            for permission in permissions:
                session.add(
                    RolePermission(
                        role_id=role.id,
                        permission_id=permission.id,
                        granted_by=member.id,
                    )
                )

        await session.commit()

    return email, password


async def _sign_in(email: str, password: str):
    """A signed-in client and the headers a write needs.

    The client is **not** closed here: the caller uses it after this
    returns, and an `async with` that ends here would close it out
    from under them.
    """
    from httpx import ASGITransport, AsyncClient

    from app.main import create_app

    client = AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    )
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return client, {"X-CSRF-Token": response.json()["csrf_token"]}


async def _create_account(
    client,
    headers,
    *,
    bank_name: str = "Dutch-Bangla Bank",
    account_name: str = "BunotiQ Pharmacy",
    account_number: str = "0123456789",
    routing_number: str = "110205112",
    branch: str = "Dhanmondi",
    is_default: bool = False,
) -> dict:
    """Create a bank account through the API, and return its body."""
    response = await client.post(
        "/api/v1/settings/bank-accounts",
        json={
            "bank_name": bank_name,
            "account_name": account_name,
            "account_number": account_number,
            "routing_number": routing_number,
            "branch": branch,
            "is_default": is_default,
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


# --- the bank accounts' CRUD -------------------------------------------------


@pytest.mark.asyncio
async def test_the_accounts_are_listed_and_the_list_may_be_empty(owner_client):
    """The list is served, and it is a list even when it is empty.

    **An empty list is a valid answer.** It means the shop has not
    typed in its banking details, and the endpoint does not invent one:
    a bank account number is not something to guess at.
    """
    client, headers = owner_client

    response = await client.get("/api/v1/settings/bank-accounts", headers=headers)

    assert response.status_code == 200, response.text
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_an_account_is_created_and_read_back(owner_client):
    """An account is created, and the server gives it back whole."""
    client, headers = owner_client

    created = await _create_account(client, headers, account_number="0012345678")

    assert created["bank_name"] == "Dutch-Bangla Bank"
    assert created["account_name"] == "BunotiQ Pharmacy"
    # The account number is carried **whole** — the owner typed it in
    # and needs to read it back to check it against the bank's paper.
    assert created["account_number"] == "0012345678"
    assert created["routing_number"] == "110205112"
    assert created["is_default"] is False
    assert created["is_active"] is True

    listed = await client.get("/api/v1/settings/bank-accounts", headers=headers)
    assert listed.status_code == 200, listed.text
    assert any(row["id"] == created["id"] for row in listed.json()), (
        "The new account is missing from the list."
    )

    one = await client.get(
        f"/api/v1/settings/bank-accounts/{created['id']}", headers=headers
    )
    assert one.status_code == 200, one.text
    assert one.json()["data"]["account_number"] == "0012345678"


@pytest.mark.asyncio
async def test_an_account_is_changed_and_an_omitted_field_is_left_alone(
    owner_client,
):
    """A `PATCH` changes what it carries and nothing else."""
    client, headers = owner_client

    created = await _create_account(client, headers, account_number="0012345678")

    response = await client.patch(
        f"/api/v1/settings/bank-accounts/{created['id']}",
        json={"branch": "Gulshan"},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["branch"] == "Gulshan"
    # The account number was not sent, so it is left alone.
    assert body["account_number"] == "0012345678"
    assert body["bank_name"] == "Dutch-Bangla Bank"


@pytest.mark.asyncio
async def test_a_deleted_account_is_soft_deleted(owner_client):
    """A delete retires the account; the row survives.

    The bank details appear on an invoice, and an invoice is paper that
    has already been handed to a customer. A hard delete would leave
    that paper pointing at an account that no longer exists.
    """
    client, headers = owner_client

    created = await _create_account(client, headers)

    response = await client.delete(
        f"/api/v1/settings/bank-accounts/{created['id']}", headers=headers
    )
    assert response.status_code == 204, response.text

    # The account is gone from the list.
    listed = await client.get("/api/v1/settings/bank-accounts", headers=headers)
    assert not any(row["id"] == created["id"] for row in listed.json()), (
        "The retired account is still in the list."
    )

    # But the row survives, with `deleted_at` set.
    from app.models.bank_accounts import BankAccount

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(BankAccount).where(BankAccount.id == uuid.UUID(created["id"]))
            )
        ).scalar_one_or_none()

    assert row is not None, "The row was removed; a printed invoice would lose it."
    assert row.deleted_at is not None
    assert row.is_active is False

    # And it is not reachable through the endpoint any more.
    one = await client.get(
        f"/api/v1/settings/bank-accounts/{created['id']}", headers=headers
    )
    assert one.status_code == 404, one.text
    assert one.json()["error"]["code"] == "bank_account.not_found"


@pytest.mark.asyncio
async def test_only_one_account_is_the_default(owner_client):
    """A new default demotes the old one in the same transaction."""
    client, headers = owner_client

    first = await _create_account(client, headers, is_default=True)
    assert first["is_default"] is True

    second = await _create_account(
        client,
        headers,
        account_number="9999999999",
        is_default=True,
    )
    assert second["is_default"] is True

    listed = await client.get("/api/v1/settings/bank-accounts", headers=headers)
    defaults = [row for row in listed.json() if row["is_default"]]
    assert len(defaults) == 1, "There is more than one default account."
    assert defaults[0]["id"] == second["id"]


@pytest.mark.asyncio
async def test_an_unknown_field_is_refused(owner_client):
    """A field the server does not have is a `422`, not a silent drop.

    Pydantic ignores unknown fields by default, and a silently-dropped
    field is the worst outcome available: the caller is told the change
    was applied and it was not.
    """
    client, headers = owner_client

    response = await client.post(
        "/api/v1/settings/bank-accounts",
        json={
            "bank_name": "Bank",
            "account_name": "Name",
            "account_number": "1234",
            "routingNumber": "110205112",
        },
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_an_empty_string_clears_an_optional_field(owner_client):
    """A browser sends `""` for a field the operator emptied."""
    client, headers = owner_client

    created = await _create_account(client, headers)

    response = await client.patch(
        f"/api/v1/settings/bank-accounts/{created['id']}",
        json={"branch": ""},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["branch"] is None


@pytest.mark.asyncio
async def test_the_account_number_may_not_be_emptied(owner_client):
    """The account number is the account, so it cannot be blank."""
    client, headers = owner_client

    created = await _create_account(client, headers)

    response = await client.patch(
        f"/api/v1/settings/bank-accounts/{created['id']}",
        json={"account_number": ""},
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_the_account_number_is_redacted_from_a_log_payload():
    """The shop's account number must not reach the log store.

    `REDACTED_KEYS` carried `card_number` and `cvv` but **not**
    `account_number` or `routing_number`, so a request body logged
    whole would have carried the shop's banking detail into the log
    store.
    """
    assert "account_number" in REDACTED_KEYS
    assert "routing_number" in REDACTED_KEYS

    payload = {
        "bank_name": "Dutch-Bangla Bank",
        "account_name": "BunotiQ Pharmacy",
        "account_number": "0012345678",
        "routing_number": "110205112",
    }

    redacted = redact(payload)

    assert redacted["account_number"] == "[redacted]"
    assert redacted["routing_number"] == "[redacted]"
    # The rest of the body is untouched.
    assert redacted["bank_name"] == "Dutch-Bangla Bank"


@pytest.mark.asyncio
async def test_a_nested_account_number_is_redacted_too():
    """The redaction is recursive, so a nested dict cannot smuggle it out."""
    redacted = redact({"outer": {"account_number": "0012345678"}})

    assert redacted["outer"]["account_number"] == "[redacted]"


@pytest.mark.asyncio
async def test_the_account_number_never_reaches_the_audit_row(owner_client):
    """The audit trail names the account without carrying its number.

    The audit log is read back by whoever investigates a transaction and
    is retained for years. The shop's bank account number does not
    belong in it — and the **update** path is the one that could have
    leaked it, because an update's audit row carries the fields that
    actually moved.
    """
    from app.models.audit_logs import AuditLog

    client, headers = owner_client

    created = await _create_account(client, headers, account_number="0998877665")

    await client.patch(
        f"/api/v1/settings/bank-accounts/{created['id']}",
        json={"account_number": "1234567890", "branch": "Gulshan"},
        headers=headers,
    )

    async with AsyncSessionLocal() as session:
        rows = (
            (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.entity_id == uuid.UUID(created["id"]),
                        AuditLog.action == "bank_account.updated",
                    )
                )
            )
            .scalars()
            .all()
        )

    assert rows, "The update was not audited at all."

    for row in rows:
        # The number itself is not there, in any form.
        assert "account_number" not in row.after_data
        assert "routing_number" not in row.after_data
        assert "0998877665" not in str(row.after_data)
        assert "1234567890" not in str(row.after_data)
        assert "0998877665" not in str(row.before_data)
        assert "1234567890" not in str(row.before_data)

    # The row carries **what moved**, so the branch is there — the
    # branch is not a secret. The account's *name* is not, because it
    # did not change; the entity id already says which account this is.
    assert rows[-1].after_data.get("branch") == "Gulshan"
    assert "account_name" not in rows[-1].after_data


@pytest.mark.asyncio
async def test_the_bank_accounts_need_the_permission():
    """A staff member without `settings.payment_settings` is refused.

    The bank details are what the shop takes money into, and the
    account number is the shop's own secret.
    """
    email, password = await _staff_with_permissions(["sales.access"])
    client, _headers = await _sign_in(email, password)

    read = await client.get("/api/v1/settings/bank-accounts")
    write = await client.post(
        "/api/v1/settings/bank-accounts",
        json={
            "bank_name": "Bank",
            "account_name": "Name",
            "account_number": "1234",
        },
    )

    assert read.status_code == 403, read.text
    assert write.status_code == 403, write.text
    assert read.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_a_bank_account_write_without_the_csrf_token_is_refused(owner_client):
    """Every write needs the double-submit CSRF token."""
    client, _headers = owner_client

    response = await client.post(
        "/api/v1/settings/bank-accounts",
        json={
            "bank_name": "Bank",
            "account_name": "Name",
            "account_number": "1234",
        },
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


# --- the appearance ----------------------------------------------------------


@pytest.mark.asyncio
async def test_the_appearance_is_read_and_starts_empty(owner_client):
    """The palette is an override, and an empty one is a valid answer.

    The design system's colours stay compiled into `globals.css`; the
    table holds what the shop has **changed**.
    """
    client, headers = owner_client

    response = await client.get("/api/v1/settings/appearance", headers=headers)

    assert response.status_code == 200, response.text
    assert response.json()["data"]["palette"] == {}


@pytest.mark.asyncio
async def test_the_palette_is_written_and_read_back(owner_client):
    """A palette is written, and the server gives it back."""
    client, headers = owner_client

    palette = {"--brand": "#123456", "--signal": "#abcdef"}

    written = await client.put(
        "/api/v1/settings/appearance",
        json={"palette": palette},
        headers=headers,
    )
    assert written.status_code == 200, written.text
    assert written.json()["data"]["palette"] == palette

    read = await client.get("/api/v1/settings/appearance", headers=headers)
    assert read.json()["data"]["palette"] == palette


@pytest.mark.asyncio
async def test_the_whole_palette_is_replaced_and_not_merged(owner_client):
    """A `PUT` replaces the map, so a removed token is removed.

    A merge would leave a colour behind that the operator believes
    they have taken off — and the screen would disagree with the list
    beside it.
    """
    client, headers = owner_client

    await client.put(
        "/api/v1/settings/appearance",
        json={"palette": {"--brand": "#123456", "--signal": "#abcdef"}},
        headers=headers,
    )

    await client.put(
        "/api/v1/settings/appearance",
        json={"palette": {"--brand": "#654321"}},
        headers=headers,
    )

    read = await client.get("/api/v1/settings/appearance", headers=headers)
    assert read.json()["data"]["palette"] == {"--brand": "#654321"}


@pytest.mark.asyncio
async def test_an_empty_palette_takes_the_override_off(owner_client):
    """An empty map means "use the application's own colours"."""
    client, headers = owner_client

    await client.put(
        "/api/v1/settings/appearance",
        json={"palette": {"--brand": "#123456"}},
        headers=headers,
    )

    cleared = await client.put(
        "/api/v1/settings/appearance",
        json={"palette": {}},
        headers=headers,
    )

    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["data"]["palette"] == {}


@pytest.mark.asyncio
async def test_an_unknown_palette_token_is_refused(owner_client):
    """A token that is not a design-system colour is a typo.

    A typo that is silently dropped is a `200` that did not do what it
    said.
    """
    client, headers = owner_client

    response = await client.put(
        "/api/v1/settings/appearance",
        json={"palette": {"--brnd": "#123456"}},
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_a_colour_that_is_not_hex_is_refused(owner_client):
    """A custom property set to `chartreuse` renders nothing at all."""
    client, headers = owner_client

    response = await client.put(
        "/api/v1/settings/appearance",
        json={"palette": {"--brand": "chartreuse"}},
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_the_appearance_needs_the_permission():
    """A staff member without `settings.general_settings` is refused."""
    email, password = await _staff_with_permissions(["sales.access"])
    client, _headers = await _sign_in(email, password)

    read = await client.get("/api/v1/settings/appearance")
    write = await client.put(
        "/api/v1/settings/appearance", json={"palette": {"--brand": "#123456"}}
    )

    assert read.status_code == 403, read.text
    assert write.status_code == 403, write.text
    assert read.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_an_appearance_write_without_the_csrf_token_is_refused(owner_client):
    """Every write needs the double-submit CSRF token."""
    client, _headers = owner_client

    response = await client.put(
        "/api/v1/settings/appearance", json={"palette": {"--brand": "#123456"}}
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


# --- the tender switch -------------------------------------------------------


async def _a_tender_that_is_not_cash() -> dict:
    """A tender that is not the cash one, so cash can stay on."""
    async with AsyncSessionLocal() as session:
        method = (
            (
                await session.execute(
                    select(PaymentMethod).where(
                        PaymentMethod.code != "cash",
                        PaymentMethod.is_active.is_(True),
                    )
                )
            )
            .scalars()
            .first()
        )
        assert method is not None, "No active tender other than cash was seeded."
        return {
            "id": str(method.id),
            "code": method.code,
            "name": method.name,
        }


@pytest.mark.asyncio
async def test_a_tender_is_turned_off_and_leaves_the_tills_list(owner_client):
    """A tender the shop no longer accepts stops being accepted.

    **The list the till reads and the list the settings screen reads
    are the same list.** `GET /payment-methods` filters on `is_active`,
    so the two cannot disagree.
    """
    client, headers = owner_client

    tender = await _a_tender_that_is_not_cash()

    before = await client.get("/api/v1/payment-methods", headers=headers)
    assert before.status_code == 200, before.text
    assert any(row["id"] == tender["id"] for row in before.json())

    response = await client.patch(
        f"/api/v1/payment-methods/{tender['id']}",
        json={"is_active": False},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["is_active"] is False

    after = await client.get("/api/v1/payment-methods", headers=headers)
    assert not any(row["id"] == tender["id"] for row in after.json()), (
        "The deactivated tender is still in the till's list."
    )

    # Put it back, so the test leaves the shop as it found it.
    await client.patch(
        f"/api/v1/payment-methods/{tender['id']}",
        json={"is_active": True},
        headers=headers,
    )


@pytest.mark.asyncio
async def test_a_deactivated_tender_can_be_turned_back_on(owner_client):
    """A tender the shop took temporarily is still the shop's tender."""
    client, headers = owner_client

    tender = await _a_tender_that_is_not_cash()

    await client.patch(
        f"/api/v1/payment-methods/{tender['id']}",
        json={"is_active": False},
        headers=headers,
    )
    response = await client.patch(
        f"/api/v1/payment-methods/{tender['id']}",
        json={"is_active": True},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["is_active"] is True


@pytest.mark.asyncio
async def test_a_tender_used_on_a_sale_is_deactivated_and_never_deleted(owner_client):
    """A tender a sale points at keeps its row.

    The sale's `payment_method_id` points at it and the receipt must
    keep its reference, so it is deactivated rather than removed.
    """
    client, headers = owner_client

    tender = await _a_tender_that_is_not_cash()

    # Give the tender a sale that points at it, the way the till does.
    async with AsyncSessionLocal() as session:
        from app.models.locations import Location
        from app.models.sale_payments import SalePayment
        from app.models.sales import Sale
        from app.models.staff_members import StaffMember

        method = (
            await session.execute(
                select(PaymentMethod).where(PaymentMethod.id == uuid.UUID(tender["id"]))
            )
        ).scalar_one()

        location = (
            await session.execute(select(Location).where(Location.is_default.is_(True)))
        ).scalar_one()

        # Any active staff member can be the sale's author. The sale
        # needs one, because a sale is somebody's act.
        author = (
            (
                await session.execute(
                    select(StaffMember)
                    .where(
                        StaffMember.status == "active", StaffMember.deleted_at.is_(None)
                    )
                    .limit(1)
                )
            )
            .scalars()
            .first()
        )
        assert author is not None, "No active staff member exists."

        sale = Sale(
            sale_number=f"W7-{uuid.uuid4().hex[:8].upper()}",
            location_id=location.id,
            created_by=author.id,
            status="posted",
            payment_status="paid",
            source="online",
            grand_total=10,
            paid_amount=10,
        )
        session.add(sale)
        await session.flush()

        session.add(
            SalePayment(
                sale_id=sale.id,
                payment_method_id=method.id,
                amount=10,
                applied_amount=10,
            )
        )
        await session.commit()

    response = await client.patch(
        f"/api/v1/payment-methods/{tender['id']}",
        json={"is_active": False},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    # The row survives.
    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(PaymentMethod).where(PaymentMethod.id == uuid.UUID(tender["id"]))
            )
        ).scalar_one_or_none()

    assert row is not None, "The tender was deleted; the receipt would lose it."
    assert row.is_active is False


@pytest.mark.asyncio
async def test_the_last_tender_cannot_be_turned_off(owner_client):
    """A shop with no tender at all cannot take money."""
    client, headers = owner_client

    # Turn every tender but one off, then try to turn the last one off.
    listed = await client.get("/api/v1/payment-methods", headers=headers)
    tenders = listed.json()
    assert len(tenders) >= 2, "The seed did not provide two tenders."

    for tender in tenders[:-1]:
        await client.patch(
            f"/api/v1/payment-methods/{tender['id']}",
            json={"is_active": False},
            headers=headers,
        )

    last = tenders[-1]
    response = await client.patch(
        f"/api/v1/payment-methods/{last['id']}",
        json={"is_active": False},
        headers=headers,
    )

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "payment_method.last_tender"

    # Put them all back.
    for tender in tenders:
        await client.patch(
            f"/api/v1/payment-methods/{tender['id']}",
            json={"is_active": True},
            headers=headers,
        )


@pytest.mark.asyncio
async def test_an_unknown_tender_is_not_found(owner_client):
    """A tender that does not exist is a `404`, not a silent no-op."""
    client, headers = owner_client

    response = await client.patch(
        f"/api/v1/payment-methods/{uuid.uuid4()}",
        json={"is_active": False},
        headers=headers,
    )

    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "payment_method.not_found"


@pytest.mark.asyncio
async def test_a_tender_field_other_than_is_active_is_refused(owner_client):
    """Only `is_active` is changeable.

    The traits the till reads are the shape of the tender itself, and
    changing one underneath the history would make a receipt printed
    last month disagree with the tender it was taken against.
    """
    client, headers = owner_client

    tender = await _a_tender_that_is_not_cash()

    response = await client.patch(
        f"/api/v1/payment-methods/{tender['id']}",
        json={"is_active": False, "name": "Something Else"},
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_the_tender_switch_needs_the_payment_permission():
    """Changing how the shop takes money is the owner's decision.

    A cashier can work the till and cannot reconfigure it.
    """
    email, password = await _staff_with_permissions(["sales.access"])
    client, _headers = await _sign_in(email, password)

    tender = await _a_tender_that_is_not_cash()

    response = await client.patch(
        f"/api/v1/payment-methods/{tender['id']}", json={"is_active": False}
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_a_cashier_may_still_read_the_tender_list():
    """The read is `sales.access`, because the till needs it.

    The write is `settings.payment_settings`, so the two are gated
    differently — deliberately.
    """
    email, password = await _staff_with_permissions(["sales.access"])
    client, _headers = await _sign_in(email, password)

    response = await client.get("/api/v1/payment-methods")

    assert response.status_code == 200, response.text
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_a_tender_write_without_the_csrf_token_is_refused(owner_client):
    """Every write needs the double-submit CSRF token."""
    client, _headers = owner_client

    tender = await _a_tender_that_is_not_cash()

    response = await client.patch(
        f"/api/v1/payment-methods/{tender['id']}", json={"is_active": False}
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"
