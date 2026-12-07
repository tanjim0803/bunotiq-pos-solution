"""The audit trail's integrity — Phase 8.

Two things are under test here, and they are the two halves of "evidence
that cannot be edited is evidence":

1. **The money ledger is guarded at the database level.** A posted sale's
   money cannot be rewritten, a payment cannot be edited, and the
   legitimate lifecycle transitions — a void, a return, a payment — still
   work. The trigger has to allow the second and forbid the first, and
   only a real sale proves both.

2. **The audit trail is tamper-evident.** Each row carries a hash of its
   own contents together with the previous row's hash. An edit or a
   removal breaks the chain, and the verifier says where.

The tamper tests need to get past the append-only trigger to prove the
chain catches what the trigger misses — so they disable the trigger the
way an attacker with database access would, and then check that the
chain still reports the break.

**Test isolation.** These tests write through the `session` fixture, which
rolls back. The `client` fixture commits for real, so anything written
through it must be scoped to the test's own rows.
"""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import audit_integrity_service, audit_service


async def _write_audit_row(session: AsyncSession, action: str = "test.event"):
    """Write one audit row and return it."""
    return await audit_service.record_audit(
        session,
        action=action,
        entity_type="test_entity",
        after_data={"value": 1},
        reason="a test reason",
    )


async def _staff_member(session: AsyncSession):
    """A staff member for `sales.created_by`.

    The `staff_members` table is seeded empty — the owner account is
    created through a runtime bootstrap, not by a migration — so a test
    that needs one creates its own. It is written through the `session`
    fixture, so it rolls back with the test.
    """
    from app.core.passwords import hash_password
    from app.models.staff_members import StaffMember

    member = StaffMember(
        staff_code=f"AUD-{uuid.uuid4().hex[:8]}",
        full_name="Audit Integrity Tester",
        email=f"audit-{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Str0ngPass!2026"),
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
    return member


async def _sale_row(session: AsyncSession, **overrides):
    """Insert a posted sale directly, bypassing the service.

    The sale service needs a catalogue, a batch and a location, and this
    test is about the trigger, not about the checkout. The row is built
    to the shape the trigger cares about: a posted sale with money on it.
    """
    from app.models.sales import Sale

    location = (
        await session.execute(text("SELECT id FROM locations LIMIT 1"))
    ).scalar_one()
    staff = await _staff_member(session)

    values = {
        "sale_number": f"TEST-{uuid.uuid4().hex[:12]}",
        "location_id": location,
        "created_by": staff.id,
        "status": "posted",
        "payment_status": "paid",
        "subtotal": "100.00",
        "line_discount_total": "0.00",
        "invoice_discount_amount": "0.00",
        "tax_total": "10.00",
        "rounding_amount": "0.00",
        "grand_total": "110.00",
        "paid_amount": "110.00",
        "change_amount": "0.00",
        "balance_due": "0.00",
        "currency_code": "BDT",
    }
    values.update(overrides)

    sale = Sale(**values)
    session.add(sale)
    await session.flush()
    return sale


# --- the money ledger ----------------------------------------------------------


class TestTheSaleLedgerIsGuarded:
    """The money on a posted sale is a database-level guarantee."""

    async def test_the_money_on_a_sale_cannot_be_rewritten(self, session: AsyncSession):
        """A direct UPDATE of `grand_total` is refused by the database."""
        sale = await _sale_row(session)

        with pytest.raises(Exception) as caught:
            await session.execute(
                text("UPDATE sales SET grand_total = 1.00 WHERE id = :id"),
                {"id": sale.id},
            )

        assert "immutable" in str(caught.value).lower()

    async def test_the_subtotal_cannot_be_rewritten(self, engine):
        """Every money column is guarded, not just the total.

        Each column is tried on its own connection, because a refused
        UPDATE aborts the PostgreSQL transaction — the columns cannot be
        tried in sequence on one connection, or the second attempt would
        fail on the aborted transaction rather than on the trigger, and
        the test would pass for the wrong reason.

        The `engine` fixture is used rather than `session`, because the
        probe connections are separate and cannot see the `session`
        fixture's uncommitted row.
        """
        async with AsyncSession(engine, expire_on_commit=False) as setup:
            sale = await _sale_row(setup)
            await setup.commit()

        for column in ("subtotal", "tax_total", "invoice_discount_amount"):
            async with AsyncSession(engine) as probe:
                try:
                    with pytest.raises(Exception) as caught:
                        await probe.execute(
                            text(f"UPDATE sales SET {column} = 1.00 WHERE id = :id"),  # noqa: S608 — the column names are literals above
                            {"id": sale.id},
                        )
                        await probe.commit()
                    assert "immutable" in str(caught.value).lower()
                finally:
                    await probe.rollback()

    async def test_a_sale_cannot_be_deleted(self, session: AsyncSession):
        """A posted sale is not deletable."""
        sale = await _sale_row(session)

        with pytest.raises(Exception) as caught:
            await session.execute(
                text("DELETE FROM sales WHERE id = :id"), {"id": sale.id}
            )

        assert "append-only" in str(caught.value).lower()

    async def test_a_lifecycle_transition_is_still_allowed(self, session: AsyncSession):
        """The void changes the sale's status — and the trigger permits it.

        This is the case that stops the guard from being theatre. A sale
        that cannot be voided is a shop that cannot correct itself, and
        the void is how the stock comes back.
        """
        sale = await _sale_row(session)

        await session.execute(
            text(
                "UPDATE sales SET status = 'voided', voided_at = now(), "
                "void_reason = 'a test void' WHERE id = :id"
            ),
            {"id": sale.id},
        )

        refreshed = (
            await session.execute(
                text("SELECT status, void_reason FROM sales WHERE id = :id"),
                {"id": sale.id},
            )
        ).one()
        assert refreshed.status == "voided"
        assert refreshed.void_reason == "a test void"

    async def test_a_payment_transition_is_still_allowed(self, session: AsyncSession):
        """A payment recomputes `paid_amount` — and the trigger permits it."""
        sale = await _sale_row(session, paid_amount="0.00", payment_status="unpaid")

        await session.execute(
            text(
                "UPDATE sales SET paid_amount = 110.00, balance_due = 0.00, "
                "payment_status = 'paid' WHERE id = :id"
            ),
            {"id": sale.id},
        )

        refreshed = (
            await session.execute(
                text("SELECT paid_amount, payment_status FROM sales WHERE id = :id"),
                {"id": sale.id},
            )
        ).one()
        assert refreshed.payment_status == "paid"

    async def test_a_no_op_update_is_refused(self, session: AsyncSession):
        """An update that changes no status is refused.

        Without this, a repeated no-op UPDATE would be a legal way to
        touch the row, and the guard would be theatre.
        """
        sale = await _sale_row(session)

        with pytest.raises(Exception) as caught:
            await session.execute(
                text("UPDATE sales SET updated_at = now() WHERE id = :id"),
                {"id": sale.id},
            )

        assert "lifecycle transition" in str(caught.value).lower()

    async def test_a_payment_row_cannot_be_edited(self, session: AsyncSession):
        """A payment is a money fact and cannot be edited."""
        sale = await _sale_row(session)
        from app.models.sale_payments import SalePayment

        method = (
            await session.execute(text("SELECT id FROM payment_methods LIMIT 1"))
        ).scalar_one()

        payment = SalePayment(
            sale_id=sale.id,
            payment_method_id=method,
            amount="110.00",
            applied_amount="110.00",
            change_amount="0.00",
            is_store_credit=False,
            credit_amount="0.00",
            status="captured",
            created_by=sale.created_by,
        )
        session.add(payment)
        await session.flush()

        with pytest.raises(Exception) as caught:
            await session.execute(
                text("UPDATE sale_payments SET amount = 1.00 WHERE id = :id"),
                {"id": payment.id},
            )

        assert "append-only" in str(caught.value).lower()

    async def test_a_payment_row_cannot_be_deleted(self, session: AsyncSession):
        """A payment cannot be deleted either."""
        sale = await _sale_row(session)
        from app.models.sale_payments import SalePayment

        method = (
            await session.execute(text("SELECT id FROM payment_methods LIMIT 1"))
        ).scalar_one()
        payment = SalePayment(
            sale_id=sale.id,
            payment_method_id=method,
            amount="110.00",
            applied_amount="110.00",
            change_amount="0.00",
            is_store_credit=False,
            credit_amount="0.00",
            status="captured",
            created_by=sale.created_by,
        )
        session.add(payment)
        await session.flush()

        with pytest.raises(Exception) as caught:
            await session.execute(
                text("DELETE FROM sale_payments WHERE id = :id"), {"id": payment.id}
            )

        assert "append-only" in str(caught.value).lower()


# --- the audit hash chain ------------------------------------------------------


class TestTheAuditChain:
    """The chain catches what the append-only trigger misses."""

    async def test_a_written_row_carries_a_hash(self, session: AsyncSession):
        """Every audit row is hashed by the database trigger."""
        row = await _write_audit_row(session)

        assert row.row_hash is not None
        assert len(row.row_hash) == 64

    async def test_the_application_recomputes_the_hash_the_database_stored(
        self, session: AsyncSession
    ):
        """The verifier's canonical payload matches the trigger's, byte for byte.

        This is the test that keeps the two implementations honest. The
        trigger hashes in PostgreSQL; the verifier hashes in Python. If
        they disagree, every row looks tampered.
        """
        row = await _write_audit_row(session)
        await session.flush()

        from sqlalchemy import Text, func, select

        from app.models.audit_logs import AuditLog

        result = await session.execute(
            select(
                AuditLog.id,
                AuditLog.actor_id,
                AuditLog.actor_role,
                AuditLog.action,
                AuditLog.entity_type,
                AuditLog.entity_id,
                AuditLog.reason,
                AuditLog.device_id,
                AuditLog.correlation_id,
                AuditLog.occurred_at,
                AuditLog.prev_hash,
                AuditLog.row_hash,
                func.cast(AuditLog.before_data, Text).label("before_data_text"),
                func.cast(AuditLog.after_data, Text).label("after_data_text"),
                func.cast(AuditLog.ip_address, Text).label("ip_address"),
            ).where(AuditLog.id == row.id)
        )
        stored = dict(result.one()._mapping)

        computed = audit_integrity_service.hash_payload(
            audit_integrity_service.canonical_payload(
                prev_hash=stored["prev_hash"],
                row_id=stored["id"],
                actor_id=stored["actor_id"],
                actor_role=stored["actor_role"],
                action=stored["action"],
                entity_type=stored["entity_type"],
                entity_id=stored["entity_id"],
                before_data_text=stored["before_data_text"],
                after_data_text=stored["after_data_text"],
                reason=stored["reason"],
                device_id=stored["device_id"],
                correlation_id=stored["correlation_id"],
                ip_address=stored["ip_address"],
                occurred_at=stored["occurred_at"],
            )
        )

        assert computed == stored["row_hash"]

    async def test_a_fresh_chain_verifies_as_intact(self, session: AsyncSession):
        """A chain nobody has touched is intact."""
        await _write_audit_row(session)
        await session.flush()

        result = await audit_integrity_service.verify_chain(session)

        assert result.intact is True
        assert result.break_count == 0

    async def test_an_edited_row_is_detected(self, session: AsyncSession):
        """Changing a row's contents breaks its hash, and the chain says so.

        The append-only trigger is disabled for the edit — that is what an
        attacker with database access would do, and it is precisely the
        case the trigger cannot catch on its own.
        """
        row = await _write_audit_row(session)
        await session.flush()

        await session.execute(
            text("ALTER TABLE audit_logs DISABLE TRIGGER trg_audit_logs_append_only")
        )
        try:
            await session.execute(
                text("UPDATE audit_logs SET action = 'tampered.event' WHERE id = :id"),
                {"id": row.id},
            )
        finally:
            await session.execute(
                text("ALTER TABLE audit_logs ENABLE TRIGGER trg_audit_logs_append_only")
            )

        result = await audit_integrity_service.verify_chain(session)

        assert result.intact is False
        assert result.break_count >= 1
        assert result.first_break is not None
        assert result.first_break.reason == "row_hash_mismatch"
        assert result.first_break.row_id == row.id

    async def test_a_removed_row_is_detected(self, session: AsyncSession):
        """Removing a row breaks the chain at the next row."""
        first = await _write_audit_row(session)
        await session.flush()
        second = await _write_audit_row(session)
        await session.flush()

        await session.execute(
            text("ALTER TABLE audit_logs DISABLE TRIGGER trg_audit_logs_append_only")
        )
        try:
            await session.execute(
                text("DELETE FROM audit_logs WHERE id = :id"), {"id": first.id}
            )
        finally:
            await session.execute(
                text("ALTER TABLE audit_logs ENABLE TRIGGER trg_audit_logs_append_only")
            )

        result = await audit_integrity_service.verify_chain(session)

        assert result.intact is False
        assert result.first_break is not None
        assert result.first_break.reason == "chain_discontinuity"
        assert result.first_break.row_id == second.id

    async def test_a_rebuild_restores_the_chain(self, session: AsyncSession):
        """An operator who has investigated a break can rebuild the chain.

        The rebuild is audited, and it needs a reason — an operator who
        rebuilds a chain without saying why cannot.
        """
        row = await _write_audit_row(session)
        await session.flush()

        await session.execute(
            text("ALTER TABLE audit_logs DISABLE TRIGGER trg_audit_logs_append_only")
        )
        try:
            await session.execute(
                text("UPDATE audit_logs SET action = 'tampered.event' WHERE id = :id"),
                {"id": row.id},
            )
        finally:
            await session.execute(
                text("ALTER TABLE audit_logs ENABLE TRIGGER trg_audit_logs_append_only")
            )

        before = await audit_integrity_service.verify_chain(session)
        assert before.intact is False

        after = await audit_integrity_service.rebuild_chain(
            session, reason="a test rebuild after investigating the break"
        )

        assert after.intact is True
        assert after.break_count == 0

    async def test_a_rebuild_is_itself_audited(self, session: AsyncSession):
        """The rebuild leaves a record of itself in the trail."""
        await _write_audit_row(session)
        await session.flush()

        await audit_integrity_service.rebuild_chain(
            session, reason="a test rebuild that must be recorded"
        )

        from sqlalchemy import select

        from app.models.audit_logs import AuditLog

        result = await session.execute(
            select(AuditLog).where(AuditLog.action == "audit.chain_rebuilt")
        )
        row = result.scalar_one()
        assert row.reason == "a test rebuild that must be recorded"
        assert row.after_data is not None


# --- the API -------------------------------------------------------------------


class TestTheVerificationEndpoint:
    """`GET /audit-logs/verify` and `POST /audit-logs/verify/rebuild`."""

    async def test_the_owner_can_verify_the_chain(self, owner_client):
        """The endpoint reports the chain's health."""
        http_client, _ = owner_client

        response = await http_client.get("/api/v1/audit-logs/verify")

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["intact"] is True
        assert body["rows_checked"] >= 0

    async def test_the_verify_route_is_not_shadowed_by_the_row_route(
        self, owner_client
    ):
        """`/audit-logs/verify` is the verify route, not a row lookup.

        The router declares `/{audit_log_id}`, which would match `verify`
        if the static route came after it. This test pins the ordering.
        """
        http_client, _ = owner_client

        response = await http_client.get("/api/v1/audit-logs/verify")

        assert response.status_code == 200
        assert "intact" in response.json()

    async def test_a_staff_member_without_the_permission_is_refused(
        self, client, owner
    ):
        """`audit_logs.verify` is a permission of its own.

        A staff member who may read the trail does not thereby gain the
        ability to re-hash it.
        """
        from app.core.passwords import hash_password
        from app.database.session import AsyncSessionLocal
        from app.models.staff_members import StaffMember
        from app.models.staff_roles import StaffRole

        email = f"nosync-{uuid.uuid4().hex[:8]}@example.com"
        async with AsyncSessionLocal() as session:
            role = (
                await session.execute(
                    text("SELECT id FROM roles WHERE role_key = 'cashier'")
                )
            ).scalar_one()
            member = StaffMember(
                staff_code=f"NS-{uuid.uuid4().hex[:8]}",
                full_name="No Verify",
                email=email,
                password_hash=hash_password("Str0ngPass!2026"),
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
                    role_id=role,
                    assigned_by=member.id,
                )
            )
            await session.commit()

        login = await client.post(
            "/api/v1/auth/login",
            json={"identifier": email, "password": "Str0ngPass!2026"},
        )
        assert login.status_code == 200, login.text
        csrf = login.json()["csrf_token"]

        response = await client.get(
            "/api/v1/audit-logs/verify", headers={"X-CSRF-Token": csrf}
        )

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "permission.denied"

    async def test_the_rebuild_needs_a_reason(self, owner_client):
        """A rebuild without a reason is refused."""
        http_client, headers = owner_client

        response = await http_client.post(
            "/api/v1/audit-logs/verify/rebuild",
            json={"reason": "no"},
            headers=headers,
        )

        assert response.status_code == 422

    async def test_the_rebuild_needs_the_csrf_token(self, owner_client):
        """The rebuild is a write, so it is CSRF-protected."""
        http_client, _ = owner_client

        response = await http_client.post(
            "/api/v1/audit-logs/verify/rebuild",
            json={"reason": "a long enough reason to pass validation"},
        )

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "auth.csrf_failed"

    async def test_the_rebuild_runs_and_reports(self, owner_client):
        """A rebuild with a reason runs and reports the chain's health."""
        http_client, headers = owner_client

        response = await http_client.post(
            "/api/v1/audit-logs/verify/rebuild",
            json={"reason": "a routine integrity check during the pilot"},
            headers=headers,
        )

        assert response.status_code == 200, response.text
        assert response.json()["intact"] is True

    async def test_the_rebuild_is_persisted(self, owner_client):
        """The rebuild survives the request that made it.

        This is the regression test for the Phase 8 review's critical
        finding: the rebuild route used to run the rewrite inside the
        request's transaction and never commit it. The response said
        "intact" and the rows kept their old hashes — because the whole
        rewrite was rolled back when the session closed.

        The check reads the chain back from a **separate connection**,
        after the request has finished. Reading within the request's own
        transaction would pass even with the bug, which is exactly why
        the original test did not catch it.
        """
        from sqlalchemy.ext.asyncio import create_async_engine

        from app.config import db_settings

        http_client, headers = owner_client

        before = await http_client.get("/api/v1/audit-logs/verify", headers=headers)
        assert before.status_code == 200, before.text

        response = await http_client.post(
            "/api/v1/audit-logs/verify/rebuild",
            json={"reason": "a routine integrity check during the pilot"},
            headers=headers,
        )

        assert response.status_code == 200, response.text

        # A separate engine, a separate connection, a fresh transaction.
        engine = create_async_engine(db_settings.DATABASE_URL)
        try:
            async with engine.connect() as connection:
                rows = await connection.execute(
                    text(
                        "SELECT count(*) FROM audit_logs "
                        "WHERE action = 'audit.chain_rebuilt'"
                    )
                )
                rebuilt_rows = int(rows.scalar_one())
        finally:
            await engine.dispose()

        assert rebuilt_rows > 0, (
            "the rebuild wrote no `audit.chain_rebuilt` row, so the rewrite "
            "was rolled back when the request's session closed"
        )

    async def test_the_rebuild_writes_a_row_that_names_the_operator(self, owner_client):
        """The rebuild leaves a trace naming who did it and why.

        Rebuilding the chain is the one action that rewrites the
        evidence's own hashes, so it is the one action that must leave
        a trace of its own.
        """
        from sqlalchemy.ext.asyncio import create_async_engine

        from app.config import db_settings

        http_client, headers = owner_client

        reason = f"a rebuild for the pilot, {uuid.uuid4().hex[:8]}"

        response = await http_client.post(
            "/api/v1/audit-logs/verify/rebuild",
            json={"reason": reason},
            headers=headers,
        )

        assert response.status_code == 200, response.text

        engine = create_async_engine(db_settings.DATABASE_URL)
        try:
            async with engine.connect() as connection:
                row = (
                    await connection.execute(
                        text(
                            "SELECT actor_id, reason FROM audit_logs "
                            "WHERE action = 'audit.chain_rebuilt' "
                            "AND reason = :reason ORDER BY occurred_at DESC LIMIT 1"
                        ),
                        {"reason": reason},
                    )
                ).one_or_none()
        finally:
            await engine.dispose()

        assert row is not None, "the rebuild left no trace"
        assert row.actor_id is not None, "the rebuild left no actor"
