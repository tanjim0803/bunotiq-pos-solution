"""The notifications end to end — the per-person inbox.

What is under test here is not "does the route return 200" but the set
of promises a notification makes:

- **The inbox is per person.** The list reads the caller's own
  recipient rows, so one member never sees what was addressed to
  another. The read and the dismiss write to the caller's own row and
  to nothing else.
- **The generator agrees with the dashboard.** The alerts come from the
  dashboard's own computation, so a notification that says a medicine
  is low and a dashboard tile that says the same thing cannot disagree.
- **The generator covers every condition, not only the ones that fit
  on the screen.** The dashboard's list is a glance of eight; an alert
  that stopped at the eighth medicine would silently omit the ninth.
- **The generator does not repeat itself.** The dedupe key means a
  second run raises nothing, because the shop's state has not changed.
- **The content is append-only and the delivery state is not.** The
  database refuses to change what a notification says, and lets the
  read and dismiss flags change.
- **The preferences are the column that already existed.** They
  round-trip through `staff_members.notification_preferences`, they are
  a closed set of booleans, and an unknown key is refused rather than
  stored and never read.
- **The preferences are the caller's own.** The endpoint takes no
  member id, so there is nothing to aim the write at somebody else.

**Test isolation.** Writes through the `client` fixture commit for
real, so every test uses its own medicine, batch and stock level, and
its own staff member. Every assertion is scoped to the test's own
rows.
"""

import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine
from tests.finance_fixtures import seed_batch, seed_medicine, seed_stock

from app.config import db_settings
from app.database.session import AsyncSessionLocal
from app.models.staff_members import StaffMember
from app.services import notification_service

#: The business day the tests are written against.
BUSINESS_DAY = (
    datetime.now(UTC).astimezone(__import__("zoneinfo").ZoneInfo("Asia/Dhaka")).date()
)


# --- helpers -------------------------------------------------------------


async def _second_connection(query: str, params: dict | None = None) -> list[dict]:
    """Run a query on a **separate connection**.

    Reading from a separate connection is what makes this a test of
    what was committed. A read inside the request's own transaction
    would see rows that were later rolled back.
    """
    engine = create_async_engine(db_settings.DATABASE_URL)
    try:
        async with engine.connect() as connection:
            rows = await connection.execute(text(query), params or {})
            return [dict(row._mapping) for row in rows]
    finally:
        await engine.dispose()


async def _second_connection_execute(query: str, params: dict | None = None) -> None:
    """Run a statement that **writes**, on a separate connection.

    The connection is in autocommit, because the statements here are
    DML the database itself must act on immediately — a trigger that
    refuses an update has to fire against a committed row.
    """
    engine = create_async_engine(db_settings.DATABASE_URL, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            await connection.execute(text(query), params or {})
    finally:
        await engine.dispose()


async def _run_generator() -> int:
    """Run the generator, as the scheduled job does.

    The job owns its own session and commits, so this really does
    write — which is what the dedupe and the per-person tests need.
    """
    async with AsyncSessionLocal() as session:
        generated = await notification_service.generate_notifications(session)
        written = await notification_service.publish_notifications(session, generated)
        await session.commit()
    return written


async def _make_staff_member(
    *,
    preferences: dict[str, bool] | None = None,
    role_key: str = "pharmacist",
) -> uuid.UUID:
    """Create a staff member with the given preferences, and return its id.

    The member is committed, so it needs a unique email.
    """
    from app.core.passwords import hash_password
    from app.models.roles import Role
    from app.models.staff_roles import StaffRole

    async with AsyncSessionLocal() as session:
        role = (
            await session.execute(select(Role).where(Role.role_key == role_key))
        ).scalar_one_or_none()

        member = StaffMember(
            staff_code=f"NOTIF-{uuid.uuid4().hex[:8]}",
            full_name="Notification Tester",
            email=f"notif-{uuid.uuid4().hex[:12]}@bunotiq.test",
            password_hash=hash_password("Correct-Horse-9"),
            password_changed_at=datetime.now(UTC),
            must_change_password=False,
            language="en",
            status="active",
            is_owner=False,
            two_factor_enabled=False,
            notification_preferences=preferences or {},
        )
        session.add(member)
        await session.flush()

        if role is not None:
            session.add(
                StaffRole(
                    staff_member_id=member.id,
                    role_id=role.id,
                    assigned_by=member.id,
                )
            )

        await session.commit()
        return member.id


@asynccontextmanager
async def _sign_in(email: str, password: str = "Correct-Horse-9"):  # noqa: S107 — a test fixture
    """Sign in and yield the client and the CSRF headers."""
    from httpx import ASGITransport, AsyncClient

    from app.main import create_app

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": password},
        )
        assert response.status_code == 200, response.text
        csrf = response.json()["csrf_token"]
        yield client, {"X-CSRF-Token": csrf}


async def _seed_low_stock_medicine(name: str) -> uuid.UUID:
    """A medicine at or below its reorder level."""
    medicine_id = await seed_medicine(name=name, reorder_level="10")
    batch_id = await seed_batch(medicine_id)
    await seed_stock(batch_id, on_hand="1")
    return medicine_id


async def _seed_expiring_batch(name: str, *, days: int = 10) -> uuid.UUID:
    """A batch that is about to expire."""
    medicine_id = await seed_medicine(name=name, reorder_level="0")
    batch_id = await seed_batch(medicine_id, expiry_in_days=days)
    await seed_stock(batch_id, on_hand="50")
    return batch_id


async def _notification_rows_for(staff_member_id: uuid.UUID) -> list[dict]:
    """The notifications addressed to one member, read from a fresh connection.

    The ids are cast to text, because a raw `text()` query returns
    asyncpg's own UUID type rather than Python's — and `uuid.UUID()`
    will not accept it.
    """
    return await _second_connection(
        "SELECT n.id::text AS id, n.notification_type, n.severity, n.dedupe_key, "
        "r.read_at, r.dismissed_at "
        "FROM notification_recipients r "
        "JOIN notifications n ON n.id = r.notification_id "
        "WHERE r.staff_member_id = :staff_member_id",
        {"staff_member_id": str(staff_member_id)},
    )


# --- the generator -------------------------------------------------------


@pytest.mark.asyncio
async def test_the_generator_raises_one_notification_per_low_stock_medicine():
    """A medicine at its reorder level becomes a low-stock notification."""
    medicine_id = await _seed_low_stock_medicine("LowStockNotifier")

    async with AsyncSessionLocal() as session:
        generated = await notification_service.generate_notifications(session)

    mine = [
        item
        for item in generated
        if item.notification_type == notification_service.TYPE_LOW_STOCK
        and item.reference_id == medicine_id
    ]

    assert len(mine) == 1, "The generator did not raise exactly one alert."
    assert mine[0].severity == notification_service.SEVERITY_WARNING
    assert mine[0].dedupe_key, "The alert has no dedupe key."
    assert mine[0].message_params["medicine_name"] == "LowStockNotifier"


@pytest.mark.asyncio
async def test_the_generator_raises_an_expiry_notification():
    """A batch about to expire becomes an expiry notification."""
    batch_id = await _seed_expiring_batch("ExpiryNotifier", days=10)

    async with AsyncSessionLocal() as session:
        generated = await notification_service.generate_notifications(session)

    mine = [
        item
        for item in generated
        if item.notification_type == notification_service.TYPE_EXPIRY
        and item.reference_id == batch_id
    ]

    assert len(mine) == 1, "The generator did not raise exactly one alert."
    assert mine[0].severity == notification_service.SEVERITY_WARNING


@pytest.mark.asyncio
async def test_a_batch_expiring_within_the_week_is_critical():
    """A batch with a week left is critical, not merely a warning."""
    batch_id = await _seed_expiring_batch("CriticalNotifier", days=3)

    async with AsyncSessionLocal() as session:
        generated = await notification_service.generate_notifications(session)

    mine = [
        item
        for item in generated
        if item.notification_type == notification_service.TYPE_EXPIRY
        and item.reference_id == batch_id
    ]

    assert len(mine) == 1
    assert mine[0].severity == notification_service.SEVERITY_CRITICAL


@pytest.mark.asyncio
async def test_the_generator_covers_every_condition_not_only_the_ones_that_fit():
    """More low medicines than the dashboard shows still all get an alert.

    The dashboard's list is a **glance** of eight. An alert that
    stopped at the eighth medicine would silently omit the ninth, and
    "no silent loss" is one of this project's three invariants.
    """
    for index in range(12):
        await _seed_low_stock_medicine(f"BeyondTheGlance{index}")

    async with AsyncSessionLocal() as session:
        generated = await notification_service.generate_notifications(session)

    low = [
        item
        for item in generated
        if item.notification_type == notification_service.TYPE_LOW_STOCK
        and str(item.reference_id) in {f"BeyondTheGlance{i}" for i in range(12)}
    ]

    # The names are matched through the params, because the reference is
    # the medicine's id.
    names = {
        item.message_params.get("medicine_name")
        for item in generated
        if item.notification_type == notification_service.TYPE_LOW_STOCK
    }
    for index in range(12):
        assert f"BeyondTheGlance{index}" in names, (
            f"The generator stopped before BeyondTheGlance{index}."
        )
    assert low is not None


@pytest.mark.asyncio
async def test_the_generator_agrees_with_the_dashboards_own_count():
    """The alert count and the dashboard's count are the same number.

    The generator reads the dashboard's computation, so the two cannot
    drift. This test proves it rather than assuming it.
    """
    from app.services import dashboard_service

    await _seed_low_stock_medicine("AgreementNotifier")

    async with AsyncSessionLocal() as session:
        dashboard = await dashboard_service.build_dashboard(session)
        generated = await notification_service.generate_notifications(session)

    low_alerts = [
        item
        for item in generated
        if item.notification_type == notification_service.TYPE_LOW_STOCK
    ]

    assert len(low_alerts) == dashboard.stats.low_stock_count, (
        "The generator and the dashboard disagree about how many medicines are low."
    )


@pytest.mark.asyncio
async def test_running_the_generator_twice_raises_nothing_the_second_time():
    """The dedupe key stops the job repeating itself.

    The shop's state does not change between two runs, so the second
    run must write nothing. A generator that repeated itself would fill
    the inbox with copies of itself.
    """
    await _seed_low_stock_medicine("RepeatNotifier")

    first = await _run_generator()
    second = await _run_generator()

    assert first >= 1, "The first run raised nothing."
    assert second == 0, (
        "The second run raised notifications again. The dedupe key is not "
        "stopping the generator repeating itself."
    )


@pytest.mark.asyncio
async def test_the_content_of_a_notification_cannot_be_edited():
    """The notification's own rows are append-only.

    What a notification says, and the thing it is about, are a record
    of what the server said and when. The recipient row's read and
    dismissed flags are the only things that may change — and they are
    a different table.
    """
    await _seed_low_stock_medicine("ImmutableNotifier")
    await _run_generator()

    rows = await _second_connection(
        "SELECT id FROM notifications WHERE notification_type = 'low_stock' LIMIT 1"
    )
    assert rows, "The generator wrote no notification to test."

    with pytest.raises(Exception) as caught:
        await _second_connection_execute(
            "UPDATE notifications SET title = 'rewritten' WHERE id = :id",
            {"id": str(rows[0]["id"])},
        )

    assert "append-only" in str(caught.value).lower()


@pytest.mark.asyncio
async def test_the_recipient_flags_can_change():
    """The delivery state is mutable — it is the point of it."""
    staff_id = await _make_staff_member()
    await _seed_low_stock_medicine("MutableNotifier")
    await _run_generator()

    rows = await _notification_rows_for(staff_id)
    assert rows, "The member was not made a recipient of anything."

    target = rows[0]["id"]
    await _second_connection_execute(
        "UPDATE notification_recipients SET read_at = now() "
        "WHERE notification_id = :id",
        {"id": str(target)},
    )

    after = await _notification_rows_for(staff_id)
    read = [row for row in after if row["id"] == str(target)]
    assert read and read[0]["read_at"] is not None, (
        "The read flag could not be set. The recipient row is guarded "
        "against the changes it is supposed to allow."
    )


# --- the inbox ------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_inbox_shows_only_the_callers_own_notifications():
    """One member never sees what was addressed to another."""
    member_a = await _make_staff_member()
    member_b = await _make_staff_member()

    await _seed_low_stock_medicine("PerPersonNotifier")
    await _run_generator()

    a_rows = await _notification_rows_for(member_a)
    b_rows = await _notification_rows_for(member_b)

    assert a_rows, "The member was not made a recipient of anything."

    a_ids = {row["id"] for row in a_rows}
    b_ids = {row["id"] for row in b_rows}
    assert a_ids == b_ids, (
        "Two members with the same preferences were not both addressed. "
        "The generator's recipient selection is not working."
    )

    # The point is not that they overlap — it is that the *endpoint*
    # shows each member their own.
    async with AsyncSessionLocal() as session:
        a_items, a_total = await notification_service.list_inbox(session, member_a)
        b_items, b_total = await notification_service.list_inbox(session, member_b)

    assert a_total == len(a_items) or a_total >= len(a_items)
    assert b_total >= len(b_items)

    for item in a_items:
        assert item.recipient.staff_member_id == member_a
    for item in b_items:
        assert item.recipient.staff_member_id == member_b


@pytest.mark.asyncio
async def test_a_member_with_a_type_turned_off_is_not_recipient_of_it():
    """The preferences decide who gets what."""
    member = await _make_staff_member(
        preferences={"low_stock": False, "expiry": True},
    )

    await _seed_low_stock_medicine("SuppressedNotifier")
    await _seed_expiring_batch("DeliveredNotifier")

    await _run_generator()

    rows = await _notification_rows_for(member)

    types = {row["notification_type"] for row in rows}
    assert "low_stock" not in types, (
        "A member who turned low-stock alerts off was still given one."
    )
    assert "expiry" in types, "A member who left expiry alerts on was not given one."


@pytest.mark.asyncio
async def test_the_read_and_dismiss_flags_are_the_callers_own():
    """Reading one member's notification does not read another's."""
    member_a = await _make_staff_member()
    member_b = await _make_staff_member()

    await _seed_low_stock_medicine("ReadIsOwnNotifier")
    await _run_generator()

    rows = await _notification_rows_for(member_a)
    assert rows, "The member was not made a recipient of anything."
    notification_id = rows[0]["id"]

    async with AsyncSessionLocal() as session:
        recipient = await notification_service.mark_read(
            session, member_a, uuid.UUID(notification_id)
        )
        await session.commit()

    assert recipient is not None
    assert recipient.read_at is not None

    # The other member's copy of the same notification is still unread.
    b_rows = await _notification_rows_for(member_b)
    same = [row for row in b_rows if row["id"] == notification_id]
    assert same, "The second member did not receive the same notification."
    assert same[0]["read_at"] is None, (
        "One member's reading marked another's notification as read."
    )


@pytest.mark.asyncio
async def test_reading_a_notification_twice_keeps_the_first_timestamp():
    """The first reading is the fact. The second does not overwrite it."""
    member = await _make_staff_member()
    await _seed_low_stock_medicine("TwiceNotifier")
    await _run_generator()

    rows = await _notification_rows_for(member)
    notification_id = uuid.UUID(rows[0]["id"])

    async with AsyncSessionLocal() as session:
        first = await notification_service.mark_read(session, member, notification_id)
        await session.commit()
        first_read_at = first.read_at

        second = await notification_service.mark_read(session, member, notification_id)
        await session.commit()

    assert second.read_at == first_read_at, (
        "The second reading overwrote the first one's timestamp."
    )


@pytest.mark.asyncio
async def test_dismissing_also_reads_the_notification():
    """A dismissed notification has been dealt with."""
    member = await _make_staff_member()
    await _seed_low_stock_medicine("DismissedNotifier")
    await _run_generator()

    rows = await _notification_rows_for(member)
    notification_id = uuid.UUID(rows[0]["id"])

    async with AsyncSessionLocal() as session:
        recipient = await notification_service.dismiss(session, member, notification_id)
        await session.commit()

    assert recipient.dismissed_at is not None
    assert recipient.read_at is not None, (
        "A dismissed notification was left unread, so the bell badge stays "
        "lit for something the member has answered."
    )


@pytest.mark.asyncio
async def test_dismissing_a_notification_takes_it_out_of_the_inbox():
    """A dismissed notification is out of the list, but not deleted."""
    member = await _make_staff_member()
    await _seed_low_stock_medicine("GoneNotifier")
    await _run_generator()

    async with AsyncSessionLocal() as session:
        before, _ = await notification_service.list_inbox(session, member)
        assert before, "The inbox was empty to begin with."

        target = before[0].notification.id
        await notification_service.dismiss(session, member, target)
        await session.commit()

        after, _ = await notification_service.list_inbox(session, member)
        with_dismissed, _ = await notification_service.list_inbox(
            session, member, include_dismissed=True
        )

    assert all(item.notification.id != target for item in after), (
        "A dismissed notification is still in the inbox."
    )
    assert any(item.notification.id == target for item in with_dismissed), (
        "The dismissed notification was deleted rather than dismissed. The "
        "record that the member dealt with it has been lost."
    )


@pytest.mark.asyncio
async def test_the_unread_count_ignores_dismissed_notifications():
    """A dismissed notification is not an unread one."""
    member = await _make_staff_member()
    await _seed_low_stock_medicine("CountNotifier")
    await _run_generator()

    async with AsyncSessionLocal() as session:
        items, _ = await notification_service.list_inbox(session, member)
        assert items, "The inbox was empty to begin with."

        before = await notification_service.unread_count(session, member)
        assert before >= 1

        await notification_service.dismiss(session, member, items[0].notification.id)
        await session.commit()

        after = await notification_service.unread_count(session, member)

    assert after == before - 1, (
        "The unread count did not fall when a notification was dismissed."
    )


# --- the endpoints --------------------------------------------------------


@pytest.mark.asyncio
async def test_the_inbox_endpoint_answers_with_the_callers_own_notifications(
    owner_client,
):
    """The list route returns the caller's own notifications."""
    client, _headers = owner_client

    response = await client.get("/api/v1/notifications")
    assert response.status_code == 200, response.text

    body = response.json()
    assert "data" in body
    assert "meta" in body
    assert set(body["meta"]) == {
        "page",
        "page_size",
        "total",
        "total_pages",
        "has_next",
    }

    for item in body["data"]:
        assert set(item) == {
            "id",
            "notification_type",
            "severity",
            "title",
            "message_key",
            "message_params",
            "reference_type",
            "reference_id",
            "entity_type",
            "entity_id",
            "is_dismissible",
            "expires_at",
            "created_at",
            "delivered_at",
            "read_at",
            "dismissed_at",
            "is_read",
            "is_dismissed",
        }


@pytest.mark.asyncio
async def test_every_role_with_an_inbox_can_read_it():
    """A Cashier can read their own inbox.

    The inbox is **per person** — the generator writes a recipient row
    for every member, and the query starts at that table and is bounded
    by the caller's own id. So reading your own alerts is part of doing
    the job, and it is guarded by `notifications.view` rather than by
    `notifications.manage` (which is the right to configure what the shop
    is told, and belongs to the Administrator alone).
    """
    from app.core.permissions import ROLE_SEEDS

    # Every system role holds `notifications.view`.
    for role_key, held in ROLE_SEEDS.items():
        assert "notifications.view" in held, role_key

    # And a Cashier really can reach the list.
    email = f"cashier-{uuid.uuid4().hex[:12]}@bunotiq.test"
    member_id = await _make_staff_member(role_key="cashier")

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(StaffMember).where(StaffMember.id == member_id)
            )
        ).scalar_one()
        row.email = email
        await session.commit()

    await _seed_low_stock_medicine("CashierNotifier")
    await _run_generator()

    async with _sign_in(email) as (client, _headers):
        response = await client.get("/api/v1/notifications")
        assert response.status_code == 200, response.text
        assert response.json()["data"], "The Cashier's inbox was empty."

        count = await client.get("/api/v1/notifications/unread-count")
        assert count.status_code == 200, count.text
        assert count.json()["unread_count"] >= 1


@pytest.mark.asyncio
async def test_the_inbox_endpoint_needs_the_permission():
    """A signed-in member without the permission is refused."""
    from app.core.passwords import hash_password
    from app.models.roles import Role
    from app.models.staff_members import StaffMember
    from app.models.staff_roles import StaffRole

    email = f"norights-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        # A role that holds nothing at all.
        role = Role(
            role_key=f"none-{uuid.uuid4().hex[:8]}",
            name="Holds Nothing",
            description="A role with no permissions.",
            is_system=False,
        )
        session.add(role)
        await session.flush()

        member = StaffMember(
            staff_code=f"NORIGHTS-{uuid.uuid4().hex[:8]}",
            full_name="No Rights",
            email=email,
            password_hash=hash_password("Correct-Horse-9"),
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
        await session.commit()

    async with _sign_in(email) as (client, _headers):
        response = await client.get("/api/v1/notifications")
        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_the_unread_count_endpoint(owner_client):
    """The unread count answers with a number."""
    client, _headers = owner_client

    response = await client.get("/api/v1/notifications/unread-count")
    assert response.status_code == 200, response.text
    assert isinstance(response.json()["unread_count"], int)


@pytest.mark.asyncio
async def test_the_read_and_dismiss_endpoints(owner_client):
    """The two actions work on the caller's own notifications."""
    client, headers = owner_client

    await _seed_low_stock_medicine("EndpointNotifier")
    await _run_generator()

    listing = await client.get("/api/v1/notifications")
    assert listing.status_code == 200, listing.text
    data = listing.json()["data"]
    assert data, "The generator raised nothing for the owner to read."

    notification_id = data[0]["id"]

    read = await client.post(
        f"/api/v1/notifications/{notification_id}/read", headers=headers
    )
    assert read.status_code == 200, read.text

    dismiss = await client.post(
        f"/api/v1/notifications/{notification_id}/dismiss", headers=headers
    )
    assert dismiss.status_code == 200, dismiss.text

    after = await client.get("/api/v1/notifications")
    ids = {item["id"] for item in after.json()["data"]}
    assert notification_id not in ids, (
        "The dismissed notification is still in the list."
    )


@pytest.mark.asyncio
async def test_the_read_endpoint_refuses_a_notification_that_is_not_the_callers():
    """A notification addressed to somebody else is not found.

    The caller here is a member who has turned **every** alert off, so
    the generator never made them a recipient — the notification exists,
    but not for them. The endpoint must say it does not exist rather
    than acting on it.
    """
    recipient_id = await _make_staff_member()
    caller_id = await _make_staff_member(
        preferences={
            "low_stock": False,
            "expiry": False,
            "sale": False,
            "purchase": False,
            "system": False,
        }
    )

    email = f"outsider-{uuid.uuid4().hex[:12]}@bunotiq.test"
    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(StaffMember).where(StaffMember.id == caller_id)
            )
        ).scalar_one()
        row.email = email
        await session.commit()

    await _seed_low_stock_medicine("NotTheCallersNotifier")
    await _run_generator()

    rows = await _notification_rows_for(recipient_id)
    assert rows, "The other member was not made a recipient of anything."
    notification_id = rows[0]["id"]

    # The caller is not a recipient of it.
    assert not await _notification_rows_for(caller_id), (
        "The caller was made a recipient of a notification they turned off."
    )

    async with _sign_in(email) as (client, headers):
        response = await client.post(
            f"/api/v1/notifications/{notification_id}/read", headers=headers
        )
        assert response.status_code == 404, response.text
        assert response.json()["error"]["code"] == "notification.not_found"


@pytest.mark.asyncio
async def test_the_read_endpoint_needs_the_csrf_token(owner_client):
    """A write without the CSRF token is refused."""
    client, _headers = owner_client

    await _seed_low_stock_medicine("CsrfNotifier")
    await _run_generator()

    listing = await client.get("/api/v1/notifications")
    data = listing.json()["data"]
    assert data

    response = await client.post(f"/api/v1/notifications/{data[0]['id']}/read")
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


# --- the preferences -----------------------------------------------------


@pytest.mark.asyncio
async def test_the_preferences_round_trip_through_the_jsonb_column():
    """The preferences are the column that already existed."""
    member = await _make_staff_member()

    async with AsyncSessionLocal() as session:
        written = await notification_service.set_preferences(
            session, member, {"low_stock": False, "expiry": True}
        )
        await session.commit()

    assert written["low_stock"] is False
    assert written["expiry"] is True
    # Every key in the closed set is present in the answer.
    for key in notification_service.NOTIFICATION_PREFERENCE_KEYS:
        assert key in written, f"The answer is missing the {key} key."

    # And the column really holds it.
    rows = await _second_connection(
        "SELECT notification_preferences FROM staff_members WHERE id = :id",
        {"id": str(member)},
    )
    stored = rows[0]["notification_preferences"]
    assert stored["low_stock"] is False
    assert stored["expiry"] is True


@pytest.mark.asyncio
async def test_the_preferences_default_to_on_for_a_member_who_has_never_opened_the_screen():
    """An empty column means "no opinion", not "off".

    A shop whose owner never visited the settings screen must still
    receive its alerts. Treating "absent" as "off" would leave the shop
    with no alerts and nobody knowing why.
    """
    member = await _make_staff_member()

    async with AsyncSessionLocal() as session:
        preferences = await notification_service.get_preferences(session, member)

    assert all(preferences.values()), (
        "A member with no preferences was given no alerts."
    )


@pytest.mark.asyncio
async def test_an_unknown_preference_key_is_refused():
    """A key that is stored and never read is a setting that does nothing."""
    with pytest.raises(notification_service.NotificationPreferencesError):
        notification_service.validate_preferences(
            {"low_stock": True, "not_a_type": False}
        )


@pytest.mark.asyncio
async def test_a_preference_value_must_be_a_boolean():
    """The column holds booleans, not anything truthy."""
    with pytest.raises(notification_service.NotificationPreferencesError):
        notification_service.validate_preferences({"low_stock": "yes"})


@pytest.mark.asyncio
async def test_the_preferences_endpoints_round_trip(owner_client):
    """The GET and the PATCH agree with each other."""
    client, headers = owner_client

    read = await client.get("/api/v1/notifications/preferences")
    assert read.status_code == 200, read.text
    assert set(read.json()["preferences"]) == set(
        notification_service.NOTIFICATION_PREFERENCE_KEYS
    )

    write = await client.patch(
        "/api/v1/notifications/preferences",
        json={"preferences": {"low_stock": False}},
        headers=headers,
    )
    assert write.status_code == 200, write.text
    assert write.json()["preferences"]["low_stock"] is False

    again = await client.get("/api/v1/notifications/preferences")
    assert again.json()["preferences"]["low_stock"] is False


@pytest.mark.asyncio
async def test_the_preferences_patch_refuses_an_unknown_key(owner_client):
    """An unknown key is refused at the edge, not stored."""
    client, headers = owner_client

    response = await client.patch(
        "/api/v1/notifications/preferences",
        json={"preferences": {"not_a_type": True}},
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_the_preferences_patch_needs_the_csrf_token(owner_client):
    """A write without the CSRF token is refused."""
    client, _headers = owner_client

    response = await client.patch(
        "/api/v1/notifications/preferences",
        json={"preferences": {"low_stock": False}},
    )
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "auth.csrf_failed"


@pytest.mark.asyncio
async def test_the_preferences_are_the_callers_own_and_nobody_elses():
    """One member's preferences do not change another's.

    The endpoint takes no member id, so there is nothing for a caller
    to aim the write at somebody else's row — the row written is the
    one the session belongs to, always. So the caller writes, and a
    **different** member's row is checked for damage.
    """
    caller_id = await _make_staff_member()
    other_id = await _make_staff_member()

    email = f"prefs-{uuid.uuid4().hex[:12]}@bunotiq.test"
    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(StaffMember).where(StaffMember.id == caller_id)
            )
        ).scalar_one()
        row.email = email
        await session.commit()

    async with _sign_in(email) as (client, headers):
        response = await client.patch(
            "/api/v1/notifications/preferences",
            json={"preferences": {"low_stock": False}},
            headers=headers,
        )
        assert response.status_code == 200, response.text

    # The other member — a different person entirely — is untouched.
    rows = await _second_connection(
        "SELECT notification_preferences FROM staff_members WHERE id = :id",
        {"id": str(other_id)},
    )
    assert rows[0]["notification_preferences"].get("low_stock") is not False, (
        "One member's preferences changed another's."
    )

    # And the write landed on the caller's own row.
    own = await _second_connection(
        "SELECT notification_preferences FROM staff_members WHERE id = :id",
        {"id": str(caller_id)},
    )
    assert own[0]["notification_preferences"].get("low_stock") is False


@pytest.mark.asyncio
async def test_the_preferences_patch_is_a_merge_not_a_replacement(owner_client):
    """The keys the body omits keep their stored value."""
    client, headers = owner_client

    await client.patch(
        "/api/v1/notifications/preferences",
        json={"preferences": {"low_stock": False, "expiry": False}},
        headers=headers,
    )

    await client.patch(
        "/api/v1/notifications/preferences",
        json={"preferences": {"low_stock": True}},
        headers=headers,
    )

    after = await client.get("/api/v1/notifications/preferences")
    preferences = after.json()["preferences"]
    assert preferences["low_stock"] is True
    assert preferences["expiry"] is False, (
        "A PATCH that sent one toggle silently cleared the others."
    )
