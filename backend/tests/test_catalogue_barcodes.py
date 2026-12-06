"""Barcodes and unit conversions.

The rules under test:

- a barcode is **unique server-wide**, so a scan can never be ambiguous
  (api-contracts §3.6),
- the POS scanner's lookup is **exact** — an unknown barcode is
  `404 barcode.not_found`, not a partial match that would sell the wrong
  thing,
- a medicine has at most one **primary** barcode; a new primary demotes
  the previous one,
- removing a barcode is a soft delete that **releases the value**,
- conversions are **per medicine, never global** (api-contracts §3.8),
- a conversion factor must be greater than zero, and a unit cannot be
  converted into itself.
"""

import uuid

import pytest


async def _unit_ids(client) -> dict[str, str]:
    """The id of every unit, by code."""
    response = await client.get("/api/v1/units")
    assert response.status_code == 200, response.text
    return {row["code"]: row["id"] for row in response.json()}


async def _create_medicine(client, headers) -> dict:
    """Create a medicine and return its body."""
    units = await _unit_ids(client)

    response = await client.post(
        "/api/v1/medicines",
        json={
            "name": f"Brand{uuid.uuid4().hex[:8]} 500mg",
            "generic_name": "Paracetamol",
            "base_unit_id": units["PCS"],
            "sale_unit_id": units["BOX"],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


# --- attaching ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_attaching_a_barcode(owner_client) -> None:
    """A barcode can be attached to a medicine."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)
    barcode = f"880{uuid.uuid4().hex[:9]}"

    response = await client.post(
        f"/api/v1/medicines/{medicine['id']}/barcodes",
        json={"barcode": barcode, "barcode_type": "ean13", "is_primary": True},
        headers=headers,
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["barcode"] == barcode
    assert body["barcode_type"] == "ean13"
    assert body["is_primary"] is True
    assert body["medicine_id"] == medicine["id"]
    assert body["medicine_code"] == medicine["medicine_code"]


@pytest.mark.asyncio
async def test_a_duplicate_barcode_is_a_conflict(owner_client) -> None:
    """A barcode is unique server-wide — a duplicate is `409 barcode.duplicate`."""
    client, headers = owner_client
    first = await _create_medicine(client, headers)
    second = await _create_medicine(client, headers)
    barcode = f"881{uuid.uuid4().hex[:9]}"

    attached = await client.post(
        f"/api/v1/medicines/{first['id']}/barcodes",
        json={"barcode": barcode},
        headers=headers,
    )
    assert attached.status_code == 201, attached.text

    duplicate = await client.post(
        f"/api/v1/medicines/{second['id']}/barcodes",
        json={"barcode": barcode},
        headers=headers,
    )

    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["error"]["code"] == "barcode.duplicate"


@pytest.mark.asyncio
async def test_a_new_primary_demotes_the_previous_one(owner_client) -> None:
    """A medicine has at most one primary barcode."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)

    first = await client.post(
        f"/api/v1/medicines/{medicine['id']}/barcodes",
        json={"barcode": f"882{uuid.uuid4().hex[:9]}", "is_primary": True},
        headers=headers,
    )
    assert first.status_code == 201, first.text
    first_id = first.json()["id"]

    second = await client.post(
        f"/api/v1/medicines/{medicine['id']}/barcodes",
        json={"barcode": f"883{uuid.uuid4().hex[:9]}", "is_primary": True},
        headers=headers,
    )
    assert second.status_code == 201, second.text

    listed = await client.get(
        "/api/v1/barcodes", params={"medicine_id": medicine["id"]}
    )
    assert listed.status_code == 200, listed.text

    by_id = {row["id"]: row for row in listed.json()}
    assert by_id[first_id]["is_primary"] is False
    assert by_id[second.json()["id"]]["is_primary"] is True


@pytest.mark.asyncio
async def test_removing_a_barcode_releases_the_value(owner_client) -> None:
    """A removed barcode can be attached to a different medicine later."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)
    other = await _create_medicine(client, headers)
    barcode = f"884{uuid.uuid4().hex[:9]}"

    attached = await client.post(
        f"/api/v1/medicines/{medicine['id']}/barcodes",
        json={"barcode": barcode},
        headers=headers,
    )
    assert attached.status_code == 201, attached.text

    removed = await client.delete(
        f"/api/v1/barcodes/{attached.json()['id']}", headers=headers
    )
    assert removed.status_code == 204, removed.text

    reused = await client.post(
        f"/api/v1/medicines/{other['id']}/barcodes",
        json={"barcode": barcode},
        headers=headers,
    )
    assert reused.status_code == 201, reused.text


# --- looking up ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_exact_lookup_resolves_one_medicine(owner_client) -> None:
    """The POS scanner's lookup: one barcode, one medicine."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)
    barcode = f"885{uuid.uuid4().hex[:9]}"

    await client.post(
        f"/api/v1/medicines/{medicine['id']}/barcodes",
        json={"barcode": barcode, "is_primary": True},
        headers=headers,
    )

    response = await client.get("/api/v1/barcodes/lookup", params={"barcode": barcode})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["medicine_id"] == medicine["id"]
    assert body["medicine_code"] == medicine["medicine_code"]
    assert body["barcode"] == barcode
    assert body["is_primary"] is True


@pytest.mark.asyncio
async def test_an_unknown_barcode_is_not_found(owner_client) -> None:
    """An unknown barcode is `404 barcode.not_found` — never a partial match."""
    client, _headers = owner_client

    response = await client.get(
        "/api/v1/barcodes/lookup", params={"barcode": f"886{uuid.uuid4().hex[:9]}"}
    )

    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "barcode.not_found"


@pytest.mark.asyncio
async def test_the_barcode_list_filters_by_medicine_and_by_code(owner_client) -> None:
    """The list narrows to one medicine or to one exact code."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)
    barcode = f"887{uuid.uuid4().hex[:9]}"

    await client.post(
        f"/api/v1/medicines/{medicine['id']}/barcodes",
        json={"barcode": barcode},
        headers=headers,
    )

    by_medicine = await client.get(
        "/api/v1/barcodes", params={"medicine_id": medicine["id"]}
    )
    assert by_medicine.status_code == 200, by_medicine.text
    assert [row["barcode"] for row in by_medicine.json()] == [barcode]

    by_code = await client.get("/api/v1/barcodes", params={"barcode": barcode})
    assert by_code.status_code == 200, by_code.text
    assert [row["barcode"] for row in by_code.json()] == [barcode]


@pytest.mark.asyncio
async def test_reading_the_barcode_list_without_the_permission_is_denied() -> None:
    """The barcode list needs `inventory.barcode_management`."""
    from tests.test_catalogue_reference_data import _client_with_permissions

    client, _headers = await _client_with_permissions(["inventory.view_medicines"])

    response = await client.get("/api/v1/barcodes")

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


# --- unit conversions ---------------------------------------------------------


@pytest.mark.asyncio
async def test_defining_a_conversion(owner_client) -> None:
    """A conversion belongs to one medicine."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)
    units = await _unit_ids(client)

    response = await client.post(
        f"/api/v1/medicines/{medicine['id']}/unit-conversions",
        json={
            "from_unit_id": units["BOX"],
            "to_unit_id": units["PCS"],
            "factor": "20",
            "is_sale_unit": True,
        },
        headers=headers,
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["factor"] == "20.000"
    assert body["from_unit"]["code"] == "BOX"
    assert body["to_unit"]["code"] == "PCS"
    assert body["is_sale_unit"] is True


@pytest.mark.asyncio
async def test_a_unit_cannot_be_converted_into_itself(owner_client) -> None:
    """A conversion to the same unit is rejected."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)
    units = await _unit_ids(client)

    response = await client.post(
        f"/api/v1/medicines/{medicine['id']}/unit-conversions",
        json={
            "from_unit_id": units["BOX"],
            "to_unit_id": units["BOX"],
            "factor": "1",
        },
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_a_factor_must_be_greater_than_zero(owner_client) -> None:
    """A conversion factor of zero or less is rejected."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)
    units = await _unit_ids(client)

    response = await client.post(
        f"/api/v1/medicines/{medicine['id']}/unit-conversions",
        json={
            "from_unit_id": units["BOX"],
            "to_unit_id": units["PCS"],
            "factor": "0",
        },
        headers=headers,
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation.failed"


@pytest.mark.asyncio
async def test_a_duplicate_conversion_is_a_conflict(owner_client) -> None:
    """The same conversion cannot be defined twice for one medicine."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)
    units = await _unit_ids(client)

    payload = {
        "from_unit_id": units["BOX"],
        "to_unit_id": units["PCS"],
        "factor": "20",
    }

    first = await client.post(
        f"/api/v1/medicines/{medicine['id']}/unit-conversions",
        json=payload,
        headers=headers,
    )
    assert first.status_code == 201, first.text

    second = await client.post(
        f"/api/v1/medicines/{medicine['id']}/unit-conversions",
        json=payload,
        headers=headers,
    )

    assert second.status_code == 409, second.text
    assert second.json()["error"]["code"] == "conflict.duplicate"


@pytest.mark.asyncio
async def test_conversions_are_per_medicine(owner_client) -> None:
    """A conversion never leaks from one medicine to another."""
    client, headers = owner_client
    first = await _create_medicine(client, headers)
    second = await _create_medicine(client, headers)
    units = await _unit_ids(client)

    await client.post(
        f"/api/v1/medicines/{first['id']}/unit-conversions",
        json={
            "from_unit_id": units["BOX"],
            "to_unit_id": units["PCS"],
            "factor": "20",
        },
        headers=headers,
    )

    listed = await client.get(f"/api/v1/medicines/{second['id']}/unit-conversions")
    assert listed.status_code == 200, listed.text
    assert listed.json() == []


@pytest.mark.asyncio
async def test_removing_a_conversion(owner_client) -> None:
    """A conversion can be removed."""
    client, headers = owner_client
    medicine = await _create_medicine(client, headers)
    units = await _unit_ids(client)

    created = await client.post(
        f"/api/v1/medicines/{medicine['id']}/unit-conversions",
        json={
            "from_unit_id": units["BOX"],
            "to_unit_id": units["PCS"],
            "factor": "20",
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text

    removed = await client.delete(
        f"/api/v1/unit-conversions/{created.json()['id']}", headers=headers
    )
    assert removed.status_code == 204, removed.text

    listed = await client.get(f"/api/v1/medicines/{medicine['id']}/unit-conversions")
    assert listed.json() == []
