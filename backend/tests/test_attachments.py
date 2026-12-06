"""The attachment tests — the bytes, and the rules about them.

Three things can go wrong with an attachment, and each has a test:

- **A refused upload must leave nothing behind.** A disallowed type, a
  file whose bytes do not match its declared type, and an oversized file
  each write **no file** — not a partial one, not an empty one.
- **Every read is audited.** The audit row is written *before* the bytes
  are returned, so a read that is not recorded is a read that cannot be
  accounted for (F-53).
- **There is no static mount.** `GET /media/<path>` is a `404`. The bytes
  are reachable only through the authorising endpoint (DEC-9).
"""

import hashlib
import uuid

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.pos_fixtures import seed_medicine, unit_ids

from app.core.passwords import hash_password
from app.database.session import AsyncSessionLocal
from app.main import create_app
from app.models.audit_logs import AuditLog
from app.models.permissions import Permission
from app.models.prescription_attachments import PrescriptionAttachment
from app.models.role_permissions import RolePermission
from app.models.roles import Role
from app.models.staff_members import StaffMember
from app.models.staff_roles import StaffRole

#: A password that satisfies the default policy.
PASSWORD = "Correct-Horse-9"  # noqa: S105 — a test fixture

#: The smallest valid PNG. The magic bytes are what the service checks.
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"\x00" * 32

#: A file that claims to be a PNG but is not.
FAKE_PNG_BYTES = b"MZ\x90\x00" + b"\x00" * 64


async def _make_staff_with_permissions(permission_keys: list[str]) -> str:
    """Create a staff account holding exactly these permissions."""
    email = f"att-{uuid.uuid4().hex[:12]}@bunotiq.test"

    async with AsyncSessionLocal() as session:
        role = Role(
            role_key=f"att-{uuid.uuid4().hex[:8]}",
            name="Attachment Test Role",
            description="A role created by the attachment test suite.",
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
            staff_code=f"ATT-{uuid.uuid4().hex[:8]}",
            full_name="Attachment Test Staff",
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


async def _sign_in(client: AsyncClient, email: str) -> str:
    """Sign in and return the CSRF token."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": PASSWORD},
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


async def _create_prescription(client: AsyncClient, headers: dict) -> dict:
    """Record a prescription to attach to."""
    medicine_id = await seed_medicine()
    units = await unit_ids()

    response = await client.post(
        "/api/v1/prescriptions",
        json={
            "patient_name": "Attachment Patient",
            "items": [
                {
                    "medicine_id": medicine_id,
                    "quantity": "20",
                    "unit_id": units["PCS"],
                }
            ],
        },
        headers={**headers, "Idempotency-Key": f"att-{uuid.uuid4().hex}"},
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _stored_files() -> list[str]:
    """Every file currently under the attachment root."""
    from app.services import attachment_service

    root = attachment_service.attachment_root()
    if not root.exists():
        return []
    return [str(p) for p in root.rglob("*") if p.is_file()]


# --- the upload ----------------------------------------------------------------


async def test_a_png_is_stored_under_a_generated_name(owner_client):
    """The uploaded name is metadata; the path is generated."""
    client, headers = owner_client
    created = await _create_prescription(client, headers)

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/attachments",
        files={"file": ("prescription.png", PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert response.status_code == 201, response.text

    body = response.json()["data"]
    assert body["file_name"] == "prescription.png"
    assert body["content_type"] == "image/png"
    assert body["file_size"] == len(PNG_BYTES)
    assert body["file_hash"] == hashlib.sha256(PNG_BYTES).hexdigest()

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(PrescriptionAttachment).where(
                    PrescriptionAttachment.id == uuid.UUID(body["id"])
                )
            )
        ).scalar_one()
        stored_path = row.stored_path

    # The original name is nowhere in the path.
    assert "prescription.png" not in stored_path
    assert stored_path.startswith(f"{created['id']}/")
    # The name is generated, not derived from the upload.
    assert stored_path.rsplit("/", 1)[-1] != "prescription.png"


async def test_an_oversized_upload_writes_no_file(owner_client):
    """The size is enforced while the body streams, so nothing lands."""
    client, headers = owner_client
    created = await _create_prescription(client, headers)

    before = set(_stored_files())
    oversized = PNG_BYTES + b"\x00" * (10 * 1024 * 1024 + 1024)

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/attachments",
        files={"file": ("big.png", oversized, "image/png")},
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "prescription.attachment_too_large", (
        response.text
    )

    assert set(_stored_files()) == before

    async with AsyncSessionLocal() as session:
        rows = (
            (
                await session.execute(
                    select(PrescriptionAttachment).where(
                        PrescriptionAttachment.prescription_id
                        == uuid.UUID(created["id"])
                    )
                )
            )
            .scalars()
            .all()
        )
    assert rows == []


async def test_a_disallowed_content_type_is_refused(owner_client):
    """An executable is not a prescription image."""
    client, headers = owner_client
    created = await _create_prescription(client, headers)

    before = set(_stored_files())

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/attachments",
        files={
            "file": (
                "payload.exe",
                b"MZ\x90\x00" + b"\x00" * 64,
                "application/x-msdownload",
            )
        },
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert (
        response.json()["error"]["code"] == "prescription.attachment_type_rejected"
    ), response.text

    assert set(_stored_files()) == before


async def test_a_file_whose_bytes_contradict_its_type_is_refused(owner_client):
    """The **magic bytes** are checked, not the extension.

    A `.png` that is really a Windows executable is refused, because the
    declared type is a claim and the bytes are the proof.
    """
    client, headers = owner_client
    created = await _create_prescription(client, headers)

    before = set(_stored_files())

    response = await client.post(
        f"/api/v1/prescriptions/{created['id']}/attachments",
        files={"file": ("innocent.png", FAKE_PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert response.status_code == 422, response.text
    assert (
        response.json()["error"]["code"] == "prescription.attachment_type_rejected"
    ), response.text

    assert set(_stored_files()) == before


# --- the read -----------------------------------------------------------------


async def test_reading_the_content_is_audited(owner_client):
    """Every read writes an audit row."""
    client, headers = owner_client
    created = await _create_prescription(client, headers)

    uploaded = await client.post(
        f"/api/v1/prescriptions/{created['id']}/attachments",
        files={"file": ("prescription.png", PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert uploaded.status_code == 201, uploaded.text
    attachment_id = uploaded.json()["data"]["id"]

    response = await client.get(f"/api/v1/attachments/{attachment_id}/content")
    assert response.status_code == 200, response.text
    assert response.content == PNG_BYTES
    assert response.headers["cache-control"] == "no-store, private"

    async with AsyncSessionLocal() as session:
        audit = (
            (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.entity_id == uuid.UUID(attachment_id),
                        AuditLog.action == "prescription.attachment.read",
                    )
                )
            )
            .scalars()
            .all()
        )
    assert len(audit) == 1


async def test_reading_the_content_needs_the_permission():
    """A reader without `prescriptions.view` is refused."""
    email = await _make_staff_with_permissions(["prescriptions.create"])
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        csrf = await _sign_in(client, email)
        response = await client.get(
            f"/api/v1/attachments/{uuid.uuid4()}/content",
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 403, response.text
        assert response.json()["error"]["code"] == "permission.denied"


async def test_reading_a_missing_attachment_is_a_404(owner_client):
    """A missing row is a `404`, not a `500`."""
    client, _headers = owner_client
    response = await client.get(f"/api/v1/attachments/{uuid.uuid4()}/content")
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "prescription.attachment_not_found", (
        response.text
    )


# --- the static mount ----------------------------------------------------------


async def test_there_is_no_static_media_mount(owner_client):
    """`/media` is not served. The bytes are behind the endpoint."""
    client, _headers = owner_client
    response = await client.get("/media/anything.png")
    assert response.status_code == 404, response.text


# --- the delete ---------------------------------------------------------------


async def test_deleting_an_attachment_removes_the_bytes(owner_client):
    """The row and the file both go."""
    client, headers = owner_client
    created = await _create_prescription(client, headers)

    uploaded = await client.post(
        f"/api/v1/prescriptions/{created['id']}/attachments",
        files={"file": ("prescription.png", PNG_BYTES, "image/png")},
        headers=headers,
    )
    assert uploaded.status_code == 201, uploaded.text
    attachment_id = uploaded.json()["data"]["id"]

    async with AsyncSessionLocal() as session:
        row = (
            await session.execute(
                select(PrescriptionAttachment).where(
                    PrescriptionAttachment.id == uuid.UUID(attachment_id)
                )
            )
        ).scalar_one()
        path = row.stored_path

    from app.services import attachment_service

    absolute = attachment_service.attachment_root() / path
    assert absolute.exists()

    deleted = await client.delete(
        f"/api/v1/attachments/{attachment_id}", headers=headers
    )
    assert deleted.status_code == 204, deleted.text
    assert not absolute.exists()

    async with AsyncSessionLocal() as session:
        rows = (
            (
                await session.execute(
                    select(PrescriptionAttachment).where(
                        PrescriptionAttachment.id == uuid.UUID(attachment_id)
                    )
                )
            )
            .scalars()
            .all()
        )
    assert rows == []
