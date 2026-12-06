"""The medicine master.

The rules under test:

- the **code is minted server-side** — the client never sends one
  (api-contracts §3.3),
- `search` matches the name, the generic name, the SKU, the brand, the
  category **and the barcode** (F-10) — the last of which the frontend
  search omits today,
- a barcode is matched **exactly**: a scanner sends a code, not a word,
- `generic_name` (the INN name) and the dosage form are **different
  things** and never share a field (F-29),
- the code is not editable, and a deleted medicine keeps its code.
"""

import uuid

import pytest


def _prefix() -> str:
    """A name prefix unique to one call.

    The API writes are **committed for real** (the conftest's rollback
    covers only the `session` fixture), so the rows outlive the test.
    Every test therefore needs its own prefix — a shared one would let
    one test's rows answer another test's search.
    """
    return f"Napa{uuid.uuid4().hex[:6]}"


async def _unit_ids(client) -> tuple[str, str]:
    """The id of the base unit and of a packaging unit."""
    response = await client.get("/api/v1/units")
    assert response.status_code == 200, response.text

    units = {row["code"]: row["id"] for row in response.json()}
    return units["PCS"], units["BOX"]


async def _create_medicine(client, headers, **overrides) -> dict:
    """Create a medicine and return its body."""
    base_unit_id, sale_unit_id = await _unit_ids(client)

    payload = {
        "name": f"{_prefix()} Extra 500mg",
        "generic_name": "Paracetamol",
        "strength": "500mg",
        "base_unit_id": base_unit_id,
        "sale_unit_id": sale_unit_id,
        "pack_size": "20",
        "default_selling_price": "12.50",
        "default_mrp": "15.00",
        "reorder_level": "10",
    }
    payload.update(overrides)

    response = await client.post("/api/v1/medicines", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


# --- creating ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_the_code_is_minted_server_side(owner_client) -> None:
    """The client never sends a code; the server does."""
    client, headers = owner_client
    body = await _create_medicine(client, headers)

    assert body["medicine_code"].startswith("MED-")


@pytest.mark.asyncio
async def test_the_generic_name_and_the_form_are_separate(owner_client) -> None:
    """`generic_name` is the INN name; `form` is the dosage form (F-29)."""
    client, headers = owner_client

    forms = await client.get("/api/v1/medicine-forms")
    tablet = next(row for row in forms.json() if row["code"] == "TAB")

    body = await _create_medicine(client, headers, form_id=tablet["id"])

    assert body["generic_name"] == "Paracetamol"
    assert body["form"]["name"] == "Tablet"
    assert body["form"]["code"] == "TAB"


@pytest.mark.asyncio
async def test_money_and_quantities_travel_as_strings(owner_client) -> None:
    """`12.50` is not `12.5` — a float would round what the customer pays."""
    client, headers = owner_client
    body = await _create_medicine(client, headers)

    # Money is `NUMERIC(14,2)` — two places, always.
    assert body["default_selling_price"] == "12.50"
    assert body["default_mrp"] == "15.00"
    # Quantities are `NUMERIC(14,3)` — the shelf holds fractions of a unit.
    assert body["pack_size"] == "20.000"
    assert body["reorder_level"] == "10.000"


@pytest.mark.asyncio
async def test_a_unit_that_does_not_exist_is_refused(owner_client) -> None:
    """A medicine with a missing unit would break every later read."""
    client, headers = owner_client
    base_unit_id, _sale_unit_id = await _unit_ids(client)

    response = await client.post(
        "/api/v1/medicines",
        json={
            "name": "Broken",
            "base_unit_id": base_unit_id,
            "sale_unit_id": str(uuid.uuid4()),
        },
        headers=headers,
    )

    # A domain rule rejected the request, not a missing resource — the
    # contract puts `unit_conversion.missing` at 422 (api-contracts §1.2).
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "unit_conversion.missing"


# --- reading ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_reading_one_medicine(owner_client) -> None:
    """One medicine, in full."""
    client, headers = owner_client
    created = await _create_medicine(client, headers)

    response = await client.get(f"/api/v1/medicines/{created['id']}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == created["id"]
    assert body["default_purchase_price"] == "0.00"
    assert body["created_at"]
    assert body["updated_at"]


@pytest.mark.asyncio
async def test_an_unknown_medicine_is_not_found(owner_client) -> None:
    """A missing medicine is `404 medicine.not_found`."""
    client, _headers = owner_client

    response = await client.get(f"/api/v1/medicines/{uuid.uuid4()}")

    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "medicine.not_found"


@pytest.mark.asyncio
async def test_editing_a_medicine_leaves_the_code_alone(owner_client) -> None:
    """The code identifies the medicine; it is not editable."""
    client, headers = owner_client
    created = await _create_medicine(client, headers)

    response = await client.patch(
        f"/api/v1/medicines/{created['id']}",
        json={"name": "Renamed", "strength": "250mg"},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["name"] == "Renamed"
    assert body["strength"] == "250mg"
    assert body["medicine_code"] == created["medicine_code"]


@pytest.mark.asyncio
async def test_deleting_a_medicine_is_a_soft_delete(owner_client) -> None:
    """The row stays, because a historical sale line points at it."""
    client, headers = owner_client
    created = await _create_medicine(client, headers)

    response = await client.delete(
        f"/api/v1/medicines/{created['id']}", headers=headers
    )
    assert response.status_code == 204, response.text

    listed = await client.get("/api/v1/medicines", params={"page_size": 100})
    assert all(row["id"] != created["id"] for row in listed.json())

    read = await client.get(f"/api/v1/medicines/{created['id']}")
    assert read.status_code == 404, read.text


# --- search -------------------------------------------------------------------


@pytest.mark.asyncio
async def test_search_matches_the_name(owner_client) -> None:
    """The name is searched."""
    client, headers = owner_client
    prefix = _prefix()
    await _create_medicine(client, headers, name=f"{prefix} Extra 500mg")

    response = await client.get("/api/v1/medicines", params={"search": prefix})

    assert response.status_code == 200, response.text
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["name"].startswith(prefix)


@pytest.mark.asyncio
async def test_search_matches_the_generic_name(owner_client) -> None:
    """The INN name is searched too."""
    client, headers = owner_client
    prefix = _prefix()
    await _create_medicine(client, headers, name=f"{prefix} One")

    response = await client.get("/api/v1/medicines", params={"search": "Paracetamol"})

    assert response.status_code == 200, response.text
    assert any(row["name"].startswith(prefix) for row in response.json())


@pytest.mark.asyncio
async def test_search_matches_the_barcode(owner_client) -> None:
    """The barcode is searched (F-10) — the frontend omits it today."""
    client, headers = owner_client
    created = await _create_medicine(client, headers)
    barcode = f"998{uuid.uuid4().hex[:9]}"

    attached = await client.post(
        f"/api/v1/medicines/{created['id']}/barcodes",
        json={"barcode": barcode, "barcode_type": "ean13", "is_primary": True},
        headers=headers,
    )
    assert attached.status_code == 201, attached.text

    response = await client.get("/api/v1/medicines", params={"search": barcode})

    assert response.status_code == 200, response.text
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["id"] == created["id"]


@pytest.mark.asyncio
async def test_search_does_not_match_a_partial_barcode(owner_client) -> None:
    """A barcode is matched **exactly** — a scanner sends a code, not a word."""
    client, headers = owner_client
    created = await _create_medicine(client, headers)
    barcode = f"997{uuid.uuid4().hex[:9]}"

    await client.post(
        f"/api/v1/medicines/{created['id']}/barcodes",
        json={"barcode": barcode},
        headers=headers,
    )

    response = await client.get("/api/v1/medicines", params={"search": barcode[:-3]})

    assert response.status_code == 200, response.text
    assert all(row["id"] != created["id"] for row in response.json())


@pytest.mark.asyncio
async def test_search_matches_the_brand_and_the_category(owner_client) -> None:
    """The brand and the category are searched."""
    client, headers = owner_client
    prefix = _prefix()

    brands = await client.get("/api/v1/brands")
    brand = brands.json()[0]
    categories = await client.get("/api/v1/categories")
    category = categories.json()[0]

    await _create_medicine(
        client,
        headers,
        name=f"{prefix} Branded",
        brand_id=brand["id"],
        category_id=category["id"],
    )

    by_brand = await client.get("/api/v1/medicines", params={"search": brand["name"]})
    assert any(row["name"] == f"{prefix} Branded" for row in by_brand.json())

    by_category = await client.get(
        "/api/v1/medicines", params={"search": category["name"]}
    )
    assert any(row["name"] == f"{prefix} Branded" for row in by_category.json())


@pytest.mark.asyncio
async def test_the_list_can_be_filtered(owner_client) -> None:
    """The list filters by category and by the prescription flag."""
    client, headers = owner_client
    prefix = _prefix()

    categories = await client.get("/api/v1/categories")
    category = categories.json()[0]
    await _create_medicine(
        client,
        headers,
        name=f"{prefix} Filtered",
        category_id=category["id"],
        requires_prescription=True,
    )

    response = await client.get(
        "/api/v1/medicines", params={"category_id": category["id"]}
    )
    assert response.status_code == 200, response.text
    assert any(row["name"] == f"{prefix} Filtered" for row in response.json())

    response = await client.get(
        "/api/v1/medicines", params={"requires_prescription": True}
    )
    assert any(row["name"] == f"{prefix} Filtered" for row in response.json())

    response = await client.get(
        "/api/v1/medicines", params={"requires_prescription": False}
    )
    assert all(row["name"] != f"{prefix} Filtered" for row in response.json())


@pytest.mark.asyncio
async def test_the_list_is_paginated(owner_client) -> None:
    """The list serves a page at a time."""
    client, headers = owner_client
    await _create_medicine(client, headers)

    response = await client.get("/api/v1/medicines", params={"page_size": 1})

    assert response.status_code == 200, response.text
    assert len(response.json()) == 1


# --- permissions --------------------------------------------------------------


@pytest.mark.asyncio
async def test_creating_a_medicine_without_the_permission_is_denied() -> None:
    """Creating a medicine needs `inventory.add_medicine`."""
    from tests.test_catalogue_reference_data import _client_with_permissions

    client, headers = await _client_with_permissions(["inventory.view_medicines"])

    response = await client.post(
        "/api/v1/medicines",
        json={
            "name": "Nope",
            "base_unit_id": str(uuid.uuid4()),
            "sale_unit_id": str(uuid.uuid4()),
        },
        headers=headers,
    )

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"


@pytest.mark.asyncio
async def test_reading_the_catalogue_without_the_permission_is_denied() -> None:
    """Reading the catalogue needs `inventory.view_medicines`."""
    from tests.test_catalogue_reference_data import _client_with_permissions

    client, _headers = await _client_with_permissions(["stock.view"])

    response = await client.get("/api/v1/medicines")

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "permission.denied"
