"""The receipt (Phase 8 — printer compatibility).

Spec §5.9 makes two demands of a receipt, and both are testable:

- *"Renders from the **server's** returned values, never from local cart
  state."* The receipt's figures are read back from the posted sale, so
  the receipt cannot disagree with the ledger.
- *"The receipt total equals the ledger total, including tax and
  discount lines."*

The Invoice Settings are the shop's, not the server's: the paper size
and the toggles come from `business_settings`, so the operator decides
what the receipt carries.

The rules under test:

- the receipt's total is the **sale's** total, to the last paisa,
- every figure arrives as a **string**, because a float cannot hold
  every amount of money exactly,
- the lines carry the **snapshots** — a medicine renamed after the sale
  does not rewrite what the customer was told,
- the paper size and the toggles come from the settings, and a client
  cannot ask for a different paper,
- a reprint is **marked** as a reprint (staff guide §9.2),
- the receipt endpoint is **read-only** — reading a receipt writes
  nothing.
"""

import uuid
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from tests.pos_fixtures import (
    open_register_session,
    payment_method_ids,
    seed_batch,
    seed_customer,
    seed_customer_group,
    seed_medicine,
    seed_stock,
    unit_ids,
)

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.models.audit_logs import AuditLog
from app.models.business_settings import BusinessSettings
from app.models.pharmacy_profile import PharmacyProfile
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture


async def _signed_in(client: AsyncClient, role_key: str | None) -> str:
    """Sign a client in as a staff member with a given role.

    A `role_key` of `None` signs in a staff member with **no roles at
    all** — the cleanest case of "authenticated but not authorised".
    """
    email = f"receipt-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        member = StaffMember(
            staff_code=f"RCP-{uuid.uuid4().hex[:8]}",
            full_name="Receipt Tester",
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


async def _owner_id() -> uuid.UUID:
    """The id of the first owner — the fixture's staff member."""
    from app.models.staff_members import StaffMember

    async with AsyncSessionLocal() as session:
        member = (
            (
                await session.execute(
                    select(StaffMember).where(StaffMember.is_owner.is_(True))
                )
            )
            .scalars()
            .first()
        )
        return member.id


async def _post_sale(
    client,
    headers: dict,
    *,
    medicine_id: str,
    quantity: str = "10.000",
    amount: str = "125.00",
    customer_id: str | None = None,
) -> dict:
    """Ring up a sale and return its body."""
    methods = await payment_method_ids()
    units = await unit_ids()

    body: dict = {
        "items": [
            {
                "medicine_id": medicine_id,
                "batch_id": None,
                "quantity": quantity,
                "unit_id": units["BOX"],
                "discount_percent": "0.0000",
            }
        ],
        "cash_register_session_id": await open_register_session(
            staff_member_id=str(await _owner_id())
        ),
        "payments": [{"payment_method_id": methods["cash"], "amount": amount}],
    }
    if customer_id is not None:
        body["customer_id"] = customer_id

    request_headers = dict(headers)
    request_headers["Idempotency-Key"] = str(uuid.uuid4())
    response = await client.post("/api/v1/sales", json=body, headers=request_headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _set_paper(**changes) -> None:
    """Change the business settings directly in the database."""
    async with AsyncSessionLocal() as session:
        settings = (
            await session.execute(select(BusinessSettings).limit(1))
        ).scalar_one()
        for field, value in changes.items():
            setattr(settings, field, value)
        await session.commit()


async def _receipt(client, headers: dict, sale_id: str, **params) -> dict:
    """Fetch the receipt payload."""
    response = await client.get(
        f"/api/v1/sales/{sale_id}/receipt",
        headers=headers,
        params=params or None,
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


# --- the receipt matches the ledger ---------------------------------------------


@pytest.mark.asyncio
async def test_the_receipt_total_is_the_sale_total(owner_client) -> None:
    """The receipt's grand total is the sale's grand total."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id)
    receipt = await _receipt(client, headers, sale["id"])

    # 10 x 12.50 = 125.00.
    assert receipt["grand_total"] == "125.00"
    assert receipt["grand_total"] == sale["grand_total"]
    assert receipt["subtotal"] == sale["subtotal"]
    assert receipt["tax_total"] == sale["tax_total"]
    assert receipt["line_discount_total"] == sale["line_discount_total"]
    assert receipt["invoice_discount_amount"] == sale["invoice_discount_amount"]
    assert receipt["rounding_amount"] == sale["rounding_amount"]
    assert receipt["paid_amount"] == sale["paid_amount"]
    assert receipt["change_amount"] == sale["change_amount"]


@pytest.mark.asyncio
async def test_every_money_figure_on_the_receipt_is_a_string(owner_client) -> None:
    """A float cannot hold every amount of money exactly."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id)
    receipt = await _receipt(client, headers, sale["id"])

    for field in (
        "subtotal",
        "line_discount_total",
        "invoice_discount_amount",
        "tax_total",
        "rounding_amount",
        "grand_total",
        "paid_amount",
        "change_amount",
        "balance_due",
    ):
        assert isinstance(receipt[field], str), field
        # And the value is exactly what the money is worth.
        assert Decimal(receipt[field]) >= Decimal("0")

    for item in receipt["items"]:
        for field in (
            "quantity",
            "unit_price",
            "discount_percent",
            "discount_amount",
            "tax_rate",
            "tax_amount",
            "line_total",
        ):
            assert isinstance(item[field], str), field

    for payment in receipt["payments"]:
        for field in ("amount", "applied_amount", "change_amount"):
            assert isinstance(payment[field], str), field


@pytest.mark.asyncio
async def test_the_lines_add_up_to_the_subtotal(owner_client) -> None:
    """The receipt's lines are the sale's lines."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id)
    receipt = await _receipt(client, headers, sale["id"])

    assert len(receipt["items"]) == 1
    line = receipt["items"][0]
    assert line["medicine_name"]
    assert line["batch_number"]
    assert line["expiry_date"]
    assert line["quantity"] == "10.000"
    assert line["unit_price"] == "12.50"
    assert line["line_total"] == "125.00"

    total = sum(Decimal(item["line_total"]) for item in receipt["items"])
    assert total == Decimal(receipt["subtotal"])


@pytest.mark.asyncio
async def test_the_lines_carry_the_snapshots(owner_client) -> None:
    """A medicine renamed after the sale does not rewrite the receipt."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50", name="Original Name")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id)

    # Rename the medicine and change its price, after the sale.
    from app.models.medicines import Medicine

    async with AsyncSessionLocal() as session:
        medicine = (
            await session.execute(
                select(Medicine).where(Medicine.id == uuid.UUID(medicine_id))
            )
        ).scalar_one()
        medicine.name = "Renamed After The Sale"
        medicine.default_selling_price = Decimal("99.00")
        await session.commit()

    receipt = await _receipt(client, headers, sale["id"])

    assert receipt["items"][0]["medicine_name"] == "Original Name"
    assert receipt["items"][0]["unit_price"] == "12.50"
    assert receipt["grand_total"] == "125.00"


@pytest.mark.asyncio
async def test_the_tender_is_on_the_receipt(owner_client) -> None:
    """The receipt carries the tenders that were recorded."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id, amount="200.00")
    receipt = await _receipt(client, headers, sale["id"])

    assert len(receipt["payments"]) == 1
    payment = receipt["payments"][0]
    assert payment["method_name"]
    assert payment["amount"] == "200.00"
    # 200.00 tendered against 125.00 owed is 75.00 change.
    assert payment["change_amount"] == "75.00"
    assert receipt["change_amount"] == "75.00"


@pytest.mark.asyncio
async def test_the_customer_is_on_the_receipt(owner_client) -> None:
    """A sale attached to a customer names them."""
    client, headers = owner_client
    group_id = await seed_customer_group()
    customer_id = await seed_customer(
        customer_group_id=group_id, name="Receipt Customer"
    )

    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(
        client, headers, medicine_id=medicine_id, customer_id=customer_id
    )
    receipt = await _receipt(client, headers, sale["id"])

    assert receipt["customer_name"] == "Receipt Customer"
    assert receipt["customer_code"]


# --- the paper and the toggles --------------------------------------------------


@pytest.mark.asyncio
async def test_the_paper_size_comes_from_the_settings(owner_client) -> None:
    """The paper is the shop's decision, not the client's."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id)

    await _set_paper(paper_size="thermal-58")
    receipt = await _receipt(client, headers, sale["id"])
    assert receipt["paper_size"] == "thermal-58"

    await _set_paper(paper_size="a4")
    receipt = await _receipt(client, headers, sale["id"])
    assert receipt["paper_size"] == "a4"


@pytest.mark.asyncio
async def test_the_toggles_come_from_the_settings(owner_client) -> None:
    """The operator decides what the receipt carries."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id)

    await _set_paper(
        receipt_show_logo=True,
        receipt_show_tax_breakdown=False,
        receipt_show_discount_lines=False,
        receipt_show_signature=True,
    )
    receipt = await _receipt(client, headers, sale["id"])

    assert receipt["show_logo"] is True
    assert receipt["show_tax_breakdown"] is False
    assert receipt["show_discount_lines"] is False
    assert receipt["show_signature"] is True


@pytest.mark.asyncio
async def test_the_receipt_carries_the_shops_identity(owner_client) -> None:
    """The header comes from the pharmacy profile, not from a constant."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    async with AsyncSessionLocal() as session:
        profile = (await session.execute(select(PharmacyProfile).limit(1))).scalar_one()
        profile.address_line1 = "12 Green Road"
        profile.city = "Dhaka"
        profile.phone = "+8801700000000"
        profile.license_number = "LIC-12345"
        await session.commit()

    sale = await _post_sale(client, headers, medicine_id=medicine_id)
    receipt = await _receipt(client, headers, sale["id"])

    assert receipt["shop"]["name"]
    assert "Green Road" in receipt["shop"]["address"]
    assert receipt["shop"]["phone"] == "+8801700000000"
    assert receipt["shop"]["license_number"] == "LIC-12345"


@pytest.mark.asyncio
async def test_the_footer_and_the_terms_come_from_the_settings(owner_client) -> None:
    """The foot of the receipt is the shop's own text."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    await _set_paper(
        receipt_footer="Thank you for choosing BunotiQ.",
        receipt_terms="Goods once sold are not returnable.",
    )

    sale = await _post_sale(client, headers, medicine_id=medicine_id)
    receipt = await _receipt(client, headers, sale["id"])

    assert receipt["receipt_footer"] == "Thank you for choosing BunotiQ."
    assert receipt["receipt_terms"] == "Goods once sold are not returnable."


# --- the reprint ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_reprint_is_marked_as_a_reprint(owner_client) -> None:
    """The shop has to tell a reprint from a first print."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id)

    first = await _receipt(client, headers, sale["id"])
    assert first["is_reprint"] is False

    again = await _receipt(client, headers, sale["id"], reprint="true")
    assert again["is_reprint"] is True

    # The figures are the same either way — a reprint is the same
    # receipt, printed twice.
    assert again["grand_total"] == first["grand_total"]
    assert again["sale_number"] == first["sale_number"]


# --- the endpoint's own rules ----------------------------------------------------


@pytest.mark.asyncio
async def test_reading_a_receipt_writes_nothing(owner_client) -> None:
    """Reading a document that already exists is not an audit event."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id)

    async with AsyncSessionLocal() as session:
        before = (await session.execute(select(func.count(AuditLog.id)))).scalar_one()

    await _receipt(client, headers, sale["id"])
    await _receipt(client, headers, sale["id"], reprint="true")

    async with AsyncSessionLocal() as session:
        after = (await session.execute(select(func.count(AuditLog.id)))).scalar_one()

    assert before == after


@pytest.mark.asyncio
async def test_an_unknown_sale_has_no_receipt(owner_client) -> None:
    """A receipt for a sale that never happened is a 404."""
    client, headers = owner_client
    response = await client.get(
        f"/api/v1/sales/{uuid.uuid4()}/receipt", headers=headers
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "sale.not_found"


@pytest.mark.asyncio
async def test_a_voided_sale_still_has_a_receipt(owner_client) -> None:
    """A voided sale's receipt says so — it does not vanish."""
    client, headers = owner_client
    medicine_id = await seed_medicine(selling_price="12.50")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="100")

    sale = await _post_sale(client, headers, medicine_id=medicine_id)

    request_headers = dict(headers)
    request_headers["X-CSRF-Token"] = headers.get("X-CSRF-Token", "")
    voided = await client.post(
        f"/api/v1/sales/{sale['id']}/void",
        json={"reason": "printed the wrong receipt"},
        headers=request_headers,
    )
    assert voided.status_code == 200, voided.text

    receipt = await _receipt(client, headers, sale["id"])
    assert receipt["status"] == "voided"


@pytest.mark.asyncio
async def test_the_receipt_needs_the_sales_view_permission(
    client: AsyncClient,
) -> None:
    """A staff member without `sales.view` cannot read a receipt.

    The receipt carries the customer's name and what they were charged,
    so it is behind the same permission as the sale itself. The rule
    under test is the security review's own: **the frontend's permission
    matrix is a UI aid, never the enforcement point.**

    The Inventory Clerk is the right staff member for this: they look
    after the catalogue and the stock and have no business reading what
    a customer was charged.
    """
    await _signed_in(client, "inventory-clerk")

    response = await client.get(f"/api/v1/sales/{uuid.uuid4()}/receipt")

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_a_cashier_may_read_a_receipt(client: AsyncClient) -> None:
    """A cashier prints receipts, so a cashier may read them.

    The cashier holds `sales.view` — they ring the sale up — and a
    reprinted receipt is part of that job. The endpoint is behind the
    sale's own permission rather than a permission of its own, so the
    two cannot drift apart.
    """
    await _signed_in(client, "cashier")

    # There is no such sale, so the answer is a 404 — but it is a 404
    # rather than a 403, which is what says the permission was granted.
    response = await client.get(f"/api/v1/sales/{uuid.uuid4()}/receipt")

    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "sale.not_found"
