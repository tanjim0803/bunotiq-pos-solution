"""The customers, the customer groups and the customer ledger.

Nine rules are under test beyond the plumbing:

- **The customer code is server-minted**, and it increments. The client
  never sends one, so two clients creating a customer at the same moment
  cannot collide on a code they both picked.
- **`current_balance` and `total_purchases` are derived, never stored.**
  The test asserts that `information_schema.columns` shows **no**
  `current_balance` column — a stored balance is a balance that can drift
  away from the ledger that produced it (F-58, F-60).
- **A ledger row changes the balance.** A debit raises it; a credit
  lowers it.
- **The ledger is newest-first** and carries `CTX-` numbers.
- **Exactly one default group exists.** A second default is
  `409 customer.group_default_exists`; setting a new default clears the old
  one in the same transaction.
- **The ceiling must cover the discount.** `max_discount_percent <
  discount_percent` is `422 validation.failed`, checked against the
  *resulting* values.
- **`GET /customer-groups` is gated on `customers.view_customers`,** not
  `customers.manage_groups` — the POS reads the groups to price a line.
- **The permission matrix** is enforced on every route.
- **The CSRF token is required** on every write.
"""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.models.permissions import Permission
from app.models.role_permissions import RolePermission
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


# --- helpers -----------------------------------------------------------------


async def _sign_in(client: AsyncClient, email: str) -> str:
    """Sign in and return the CSRF token."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


async def _make_staff_with_permissions(permission_keys: list[str]) -> str:
    """Create a staff account holding exactly these permissions.

    A **custom** role, created for one test. The seeded roles are shared
    state that outlives a test, so a permission changed in one test would
    leak into the next.
    """
    email = f"cust-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=f"cust-{uuid.uuid4().hex[:8]}",
            name="Customer Test Role",
            description="A role created by the customer test suite.",
            is_system=False,
            is_active=True,
        )
        session.add(role)
        await session.flush()

        result = await session.execute(
            select(Permission).where(Permission.permission_key.in_(permission_keys))
        )
        for permission in result.scalars().all():
            session.add(
                RolePermission(
                    role_id=role.id,
                    permission_id=permission.id,
                    granted_by=None,
                )
            )

        member = StaffMember(
            staff_code=f"C-{uuid.uuid4().hex[:8]}",
            full_name="Customer Test Staff",
            email=email,
            password_hash=hash_password(PASSWORD),
            language="en",
            status="active",
            is_owner=False,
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
        await session.commit()

    return email


async def _create_customer(client, headers, **overrides) -> dict:
    """Create a customer and return the response body."""
    body = {"name": "Test Customer"}
    body.update(overrides)
    response = await client.post("/api/v1/customers", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _create_group(client, headers, **overrides) -> dict:
    """Create a customer group and return the response body."""
    body = {
        "code": f"GRP{uuid.uuid4().hex[:8].upper()}",
        "name": "Test Group",
        "discount_percent": "0.0000",
        "max_discount_percent": "5.0000",
        "credit_limit": "0",
    }
    body.update(overrides)
    response = await client.post("/api/v1/customer-groups", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _insert_ledger_row(
    customer_id: str,
    *,
    debit: str = "0.00",
    credit: str = "0.00",
    balance_after: str = "0.00",
    minutes_ago: int = 0,
) -> None:
    """Write one row into the customer ledger."""
    async with AsyncSessionLocal() as session:
        await session.execute(
            text(
                """
                INSERT INTO customer_transactions (
                    transaction_number, customer_id, transaction_type,
                    debit_amount, credit_amount, balance_after,
                    reference_type, business_date, occurred_at
                ) VALUES (
                    :number, :cid, 'sale',
                    CAST(:debit AS numeric), CAST(:credit AS numeric),
                    CAST(:balance_after AS numeric),
                    'sale', CURRENT_DATE,
                    now() - make_interval(mins => :minutes_ago)
                )
                """
            ),
            {
                "number": f"CTX-TEST-{uuid.uuid4().hex[:8].upper()}",
                "cid": customer_id,
                "debit": debit,
                "credit": credit,
                "balance_after": balance_after,
                "minutes_ago": minutes_ago,
            },
        )
        await session.commit()


# --- the server-minted code --------------------------------------------------


async def test_customer_code_is_server_minted(owner_client):
    """The client cannot choose a code, and the code increments."""
    client, headers = owner_client

    first = await _create_customer(client, headers, name="First")
    second = await _create_customer(client, headers, name="Second")

    assert first["customer_code"].startswith("CUS-")
    assert second["customer_code"].startswith("CUS-")
    assert first["customer_code"] != second["customer_code"]

    # The sequence advances, so the second number is the higher one.
    first_value = int(first["customer_code"].split("-")[-1])
    second_value = int(second["customer_code"].split("-")[-1])
    assert second_value == first_value + 1


async def test_client_sent_customer_code_is_ignored(owner_client):
    """A client-sent code is not accepted — the field is not in the DTO."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/customers",
        json={"name": "Ignored Code", "customer_code": "CUS-HACKED"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["customer_code"] != "CUS-HACKED"


# --- the derived figures -----------------------------------------------------


async def test_current_balance_is_not_a_column(owner_client):
    """`current_balance` is derived — the schema has no such column.

    This is the assertion that pins the design. If a column ever appears,
    a stored balance has crept in and can drift away from the ledger.
    """
    client, headers = owner_client
    await _create_customer(client, headers)

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            text(
                """
                SELECT column_name FROM information_schema.columns
                WHERE table_name = 'customers'
                  AND column_name IN ('current_balance', 'total_purchases')
                """
            )
        )
        rows = result.fetchall()

    assert rows == [], (
        "customers must not store a derived balance — it is computed from "
        f"customer_transactions at read time. Found: {rows}"
    )


async def test_list_carries_the_derived_figures(owner_client):
    """The list response carries both derived figures."""
    client, headers = owner_client
    created = await _create_customer(client, headers, name="Derived Figures")

    response = await client.get("/api/v1/customers", headers=headers)
    assert response.status_code == 200, response.text

    row = next(item for item in response.json() if item["id"] == created["id"])
    assert row["current_balance"] == "0.00"
    assert row["total_purchases"] == "0.00"


async def test_a_ledger_row_changes_the_balance(owner_client):
    """A debit raises the balance."""
    client, headers = owner_client
    created = await _create_customer(client, headers, name="Balance Mover")

    await _insert_ledger_row(created["id"], debit="250.00", balance_after="250.00")

    response = await client.get("/api/v1/customers", headers=headers)
    row = next(item for item in response.json() if item["id"] == created["id"])
    assert row["current_balance"] == "250.00"
    assert row["total_purchases"] == "250.00"


async def test_credit_lowers_the_balance(owner_client):
    """A credit lowers the outstanding balance but not the total purchases."""
    client, headers = owner_client
    created = await _create_customer(client, headers, name="Credited")

    await _insert_ledger_row(created["id"], debit="100.00", balance_after="100.00")
    await _insert_ledger_row(created["id"], credit="40.00", balance_after="60.00")

    response = await client.get("/api/v1/customers", headers=headers)
    row = next(item for item in response.json() if item["id"] == created["id"])
    assert row["current_balance"] == "60.00"
    assert row["total_purchases"] == "100.00"


# --- the ledger --------------------------------------------------------------


async def test_ledger_is_newest_first_with_ctx_numbers(owner_client):
    """The ledger reads newest-first and carries `CTX-` numbers."""
    client, headers = owner_client
    created = await _create_customer(client, headers, name="Ledger Reader")

    await _insert_ledger_row(
        created["id"], debit="10.00", balance_after="10.00", minutes_ago=2
    )
    await _insert_ledger_row(
        created["id"], debit="20.00", balance_after="30.00", minutes_ago=1
    )
    await _insert_ledger_row(
        created["id"], debit="30.00", balance_after="60.00", minutes_ago=0
    )

    response = await client.get(
        f"/api/v1/customers/{created['id']}/transactions", headers=headers
    )
    assert response.status_code == 200, response.text
    rows = response.json()

    assert len(rows) == 3
    assert all(row["transaction_number"].startswith("CTX-") for row in rows)
    # The newest row is first — it carries the largest debit.
    assert rows[0]["debit_amount"] == "30.00"
    assert rows[-1]["debit_amount"] == "10.00"


async def test_ledger_endpoint_lists_every_customer(owner_client):
    """The ledger is readable across every customer."""
    client, headers = owner_client

    response = await client.get("/api/v1/customer-transactions", headers=headers)
    assert response.status_code == 200, response.text
    assert isinstance(response.json(), list)


async def test_the_ledger_is_append_only(owner_client):
    """The database refuses an edit to a ledger row.

    The trigger attached in Phase 6 makes the ledger append-only, so a
    stored balance cannot be edited into agreeing with itself.
    """
    client, headers = owner_client
    created = await _create_customer(client, headers, name="Append Only")

    await _insert_ledger_row(created["id"], debit="75.00", balance_after="75.00")

    async with AsyncSessionLocal() as session:
        # The trigger raises a plpgsql error, which asyncpg surfaces as an
        # `InternalError` — the statement is refused by the database.
        with pytest.raises(DBAPIError):
            await session.execute(
                text(
                    """
                    UPDATE customer_transactions
                    SET debit_amount = 0.01
                    WHERE customer_id = :cid
                    """
                ),
                {"cid": created["id"]},
            )
            await session.commit()
        await session.rollback()


# --- the customer groups -----------------------------------------------------


async def test_a_second_default_group_is_refused(owner_client):
    """Exactly one default group exists at a time."""
    client, headers = owner_client

    # The seeded GENERAL group is the default.
    groups = await client.get("/api/v1/customer-groups", headers=headers)
    assert groups.status_code == 200, groups.text
    defaults = [g for g in groups.json() if g["is_default"]]
    assert len(defaults) == 1

    response = await client.post(
        "/api/v1/customer-groups",
        json={
            "code": f"DEF{uuid.uuid4().hex[:8].upper()}",
            "name": "Second Default",
            "discount_percent": "0.0000",
            "max_discount_percent": "5.0000",
            "credit_limit": "0",
            "is_default": True,
        },
        headers=headers,
    )
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "customer.group_default_exists"


async def test_setting_a_new_default_clears_the_old_one(owner_client):
    """The previous default is cleared in the same transaction.

    Moving the default is an explicit `PATCH` — creating a group does not
    silently demote the existing default.
    """
    client, headers = owner_client

    candidate = await _create_group(
        client, headers, code=f"DEF{uuid.uuid4().hex[:8].upper()}"
    )

    response = await client.patch(
        f"/api/v1/customer-groups/{candidate['id']}",
        json={"is_default": True},
        headers=headers,
    )
    assert response.status_code == 200, response.text

    groups = await client.get("/api/v1/customer-groups", headers=headers)
    defaults = [g for g in groups.json() if g["is_default"]]
    assert len(defaults) == 1
    assert defaults[0]["id"] == candidate["id"]


async def test_the_ceiling_must_cover_the_discount(owner_client):
    """`max_discount_percent >= discount_percent`."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/customer-groups",
        json={
            "code": f"BAD{uuid.uuid4().hex[:8].upper()}",
            "name": "Bad Ceiling",
            "discount_percent": "20.0000",
            "max_discount_percent": "10.0000",
            "credit_limit": "0",
        },
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


async def test_raising_the_discount_above_the_ceiling_is_refused(owner_client):
    """The rule is checked against the **resulting** values."""
    client, headers = owner_client

    group = await _create_group(
        client,
        headers,
        discount_percent="5.0000",
        max_discount_percent="10.0000",
    )

    response = await client.patch(
        f"/api/v1/customer-groups/{group['id']}",
        json={"discount_percent": "15.0000"},
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


async def test_a_group_can_be_updated(owner_client):
    """A group's name and discount can be changed."""
    client, headers = owner_client

    group = await _create_group(client, headers)
    response = await client.patch(
        f"/api/v1/customer-groups/{group['id']}",
        json={"name": "Renamed", "discount_percent": "3.0000"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["name"] == "Renamed"
    assert data["discount_percent"] == "3.0000"


async def test_the_six_seeded_groups_are_served(owner_client):
    """The API serves every group — the frontend shows a subset."""
    client, headers = owner_client

    response = await client.get("/api/v1/customer-groups", headers=headers)
    assert response.status_code == 200, response.text
    codes = {group["code"] for group in response.json()}
    assert {
        "GENERAL",
        "SENIOR",
        "REGULAR",
        "STAFF",
        "STUDENT",
        "HEALTH_CARE",
    } <= codes


# --- customers CRUD ----------------------------------------------------------


async def test_a_customer_can_be_read_back(owner_client):
    """One customer, with the derived figures."""
    client, headers = owner_client
    created = await _create_customer(client, headers, name="Readable")

    response = await client.get(f"/api/v1/customers/{created['id']}", headers=headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["name"] == "Readable"
    assert data["current_balance"] == "0.00"


async def test_a_customer_can_be_edited(owner_client):
    """PATCH changes the details."""
    client, headers = owner_client
    created = await _create_customer(client, headers, name="Before")

    response = await client.patch(
        f"/api/v1/customers/{created['id']}",
        json={"name": "After", "phone": "01700000000"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["name"] == "After"
    assert data["phone"] == "01700000000"


async def test_a_customer_carries_no_date_of_birth(owner_client):
    """The customer DTO does not carry a date of birth.

    An age is collected on a prescription; a birth date is never stored
    on a customer record (DEC-8).
    """
    client, headers = owner_client
    created = await _create_customer(client, headers)

    response = await client.get(f"/api/v1/customers/{created['id']}", headers=headers)
    assert response.status_code == 200, response.text
    assert "date_of_birth" not in response.json()["data"]


async def test_a_missing_customer_is_404(owner_client):
    """An unknown id is `404 customer.not_found`."""
    client, headers = owner_client

    response = await client.get(f"/api/v1/customers/{uuid.uuid4()}", headers=headers)
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "customer.not_found"


async def test_an_unknown_group_is_404(owner_client):
    """An unknown group id is `404 customer.group_not_found`.

    The contract has no `GET /customer-groups/{id}` — the group list is the
    read — so the unknown id is exercised through the PATCH.
    """
    client, headers = owner_client

    response = await client.patch(
        f"/api/v1/customer-groups/{uuid.uuid4()}",
        json={"name": "No Such Group"},
        headers=headers,
    )
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "customer.group_not_found"


async def test_a_customer_with_an_unknown_group_is_refused(owner_client):
    """A customer cannot be attached to a group that does not exist."""
    client, headers = owner_client

    response = await client.post(
        "/api/v1/customers",
        json={"name": "Bad Group", "customer_group_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "customer.group_not_found"


async def test_a_customer_can_be_attached_to_a_group(owner_client):
    """The group is resolved, and the POS reads it to price a line."""
    client, headers = owner_client
    group = await _create_group(
        client, headers, discount_percent="10.0000", max_discount_percent="15.0000"
    )

    created = await _create_customer(
        client, headers, customer_group_id=group["id"], name="Grouped"
    )
    assert created["customer_group_id"] == group["id"]


# --- the permission matrix ---------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "permission"),
    [
        ("get", "/api/v1/customers", "customers.view_customers"),
        ("post", "/api/v1/customers", "customers.add_customer"),
        ("get", "/api/v1/customer-groups", "customers.view_customers"),
        ("post", "/api/v1/customer-groups", "customers.manage_groups"),
        ("get", "/api/v1/customer-transactions", "customers.view_transactions"),
    ],
)
async def test_the_permission_is_enforced(
    client: AsyncClient, method: str, path: str, permission: str
) -> None:
    """Each route demands its own permission.

    A member holding **no** permissions is refused on every route.
    """
    email = await _make_staff_with_permissions([])
    csrf = await _sign_in(client, email)

    response = await getattr(client, method)(path, headers={"X-CSRF-Token": csrf})

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


async def test_customer_groups_are_readable_without_manage_groups(
    client: AsyncClient,
) -> None:
    """The POS reads the groups to price a line.

    `GET /customer-groups` is gated on `customers.view_customers`, not
    `customers.manage_groups` — a read the till needs is not a privileged
    write.
    """
    email = await _make_staff_with_permissions(["customers.view_customers"])
    csrf = await _sign_in(client, email)

    response = await client.get(
        "/api/v1/customer-groups", headers={"X-CSRF-Token": csrf}
    )

    assert response.status_code == 200, response.text
    assert isinstance(response.json(), list)


async def test_managing_a_group_needs_the_manage_permission(
    client: AsyncClient,
) -> None:
    """Writing a group is `customers.manage_groups`."""
    email = await _make_staff_with_permissions(["customers.view_customers"])
    csrf = await _sign_in(client, email)

    response = await client.post(
        "/api/v1/customer-groups",
        json={"code": f"NOPE{uuid.uuid4().hex[:6].upper()}", "name": "Nope"},
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


async def test_the_ledger_needs_the_transactions_permission(
    client: AsyncClient,
) -> None:
    """The ledger is `customers.view_transactions`, not `view_customers`."""
    email = await _make_staff_with_permissions(["customers.view_customers"])
    csrf = await _sign_in(client, email)

    response = await client.get(
        "/api/v1/customer-transactions", headers={"X-CSRF-Token": csrf}
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


# --- CSRF --------------------------------------------------------------------


async def test_a_write_without_the_csrf_token_is_refused(owner_client):
    """Every mutation needs the double-submit token."""
    client, _headers = owner_client

    response = await client.post(
        "/api/v1/customers", json={"name": "No CSRF"}, headers={}
    )
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


async def test_a_group_write_without_the_csrf_token_is_refused(owner_client):
    """The group routes enforce the CSRF token too."""
    client, _headers = owner_client

    response = await client.post(
        "/api/v1/customer-groups",
        json={"code": f"NOC{uuid.uuid4().hex[:6].upper()}", "name": "No CSRF"},
        headers={},
    )
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"
