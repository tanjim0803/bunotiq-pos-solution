"""The catalogue: reference data, medicines, barcodes and unit conversions.

The endpoints here are read-heavy, and the rules they enforce are the ones
the frontend currently breaks:

- `GET /categories`, `/brands`, `/units`, `/medicine-forms` and
  `/manufacturers` return **every** row. The frontend shows 6 of the 10
  categories, 5 of the 6 brands and 5 of the 8 units — the API serves the
  full set (api-contracts §3.7).
- `GET /medicines?search=…` matches the name, the generic name, the SKU,
  the **barcode**, the brand and the category (F-10). Today it matches
  three fields and not the barcode, while the UI tells the cashier that a
  USB scanner sends the code straight into the field.
- `generic_name` (the INN name) and `form` (the dosage form) never share
  a field (F-29).

Every mutation is audited, and every mutation requires the CSRF token —
these routes are cookie-authenticated (spec §10).
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.errors import ApiError
from app.database.session import SessionDep
from app.dependencies.auth import CurrentUser, RequirePermission, require_csrf
from app.schemas.catalogue import (
    BarcodeCreate,
    BarcodeLookup,
    BarcodeSummary,
    BatchSummary,
    BrandCreate,
    BrandSummary,
    BrandUpdate,
    CategoryCreate,
    CategorySummary,
    CategoryUpdate,
    ManufacturerCreate,
    ManufacturerSummary,
    ManufacturerUpdate,
    MedicineCreate,
    MedicineDetail,
    MedicineFormCreate,
    MedicineFormSummary,
    MedicineFormUpdate,
    MedicineSummary,
    MedicineUpdate,
    UnitConversionCreate,
    UnitConversionSummary,
    UnitCreate,
    UnitSummary,
    UnitUpdate,
)
from app.services import audit_service, catalogue_service
from app.services.stock_status_service import StockStatus

router = APIRouter(tags=["catalogue"])

_view_medicines = RequirePermission("inventory.view_medicines")
_add_medicine = RequirePermission("inventory.add_medicine")
_edit_medicine = RequirePermission("inventory.edit_medicine")
_delete_medicine = RequirePermission("inventory.delete_medicine")
_manage_categories = RequirePermission("inventory.manage_categories")
_manage_batches = RequirePermission("inventory.manage_batches")
_manage_barcodes = RequirePermission("inventory.barcode_management")


def _reference_payload(row: Any) -> dict[str, Any]:
    """A reference row as the response body."""
    payload: dict[str, Any] = {
        "id": row.id,
        "code": row.code,
        "name": row.name,
        "is_active": row.is_active,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }
    for field in (
        "parent_id",
        "sort_order",
        "description",
        "country",
        "base_unit",
        "is_packaging",
        "is_unit_dispensed",
    ):
        if hasattr(row, field):
            payload[field] = getattr(row, field)
    return payload


# --- reference data -----------------------------------------------------------


@router.get(
    "/categories",
    response_model=list[CategorySummary],
    dependencies=[Depends(_manage_categories)],
    summary="Every medicine category",
)
async def list_categories(
    session: SessionDep,
    user: CurrentUser,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[CategorySummary]:
    """Every category.

    The **full** set — all ten, not the truncated six the frontend ships.
    """
    rows = await catalogue_service.list_reference_rows(
        session, "categories", include_inactive=include_inactive
    )
    return [CategorySummary(**_reference_payload(row)) for row in rows]


@router.post(
    "/categories",
    response_model=CategorySummary,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_categories)],
    summary="Create a category",
)
async def create_category(
    payload: CategoryCreate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> CategorySummary:
    """Create a category."""
    row = await catalogue_service.create_reference_row(
        session,
        "categories",
        code=payload.code,
        name=payload.name,
        parent_id=payload.parent_id,
        description=payload.description,
        sort_order=payload.sort_order,
    )
    await audit_service.record_audit(
        session,
        action="category.created",
        entity_type="category",
        entity_id=row.id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return CategorySummary(**_reference_payload(row))


@router.patch(
    "/categories/{category_id}",
    response_model=CategorySummary,
    dependencies=[Depends(_manage_categories)],
    summary="Edit a category",
)
async def update_category(
    category_id: uuid.UUID,
    payload: CategoryUpdate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> CategorySummary:
    """Edit a category."""
    row = await catalogue_service.update_reference_row(
        session,
        "categories",
        category_id,
        code=payload.code,
        name=payload.name,
        parent_id=payload.parent_id,
        description=payload.description,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    if row is None:
        raise ApiError("not_found", "The category was not found.")

    await audit_service.record_audit(
        session,
        action="category.updated",
        entity_type="category",
        entity_id=category_id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return CategorySummary(**_reference_payload(row))


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_manage_categories)],
    summary="Delete a category",
)
async def delete_category(
    category_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Soft-delete a category.

    A soft delete: the row stays, because a historical sale line points at
    it.
    """
    deleted = await catalogue_service.soft_delete_reference_row(
        session, "categories", category_id
    )
    if not deleted:
        raise ApiError("not_found", "The category was not found.")

    await audit_service.record_audit(
        session,
        action="category.deleted",
        entity_type="category",
        entity_id=category_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/brands",
    response_model=list[BrandSummary],
    dependencies=[Depends(_manage_categories)],
    summary="Every brand",
)
async def list_brands(
    session: SessionDep,
    user: CurrentUser,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[BrandSummary]:
    """Every brand — all six, not the truncated five."""
    rows = await catalogue_service.list_reference_rows(
        session, "brands", include_inactive=include_inactive
    )
    return [BrandSummary(**_reference_payload(row)) for row in rows]


@router.post(
    "/brands",
    response_model=BrandSummary,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_categories)],
    summary="Create a brand",
)
async def create_brand(
    payload: BrandCreate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> BrandSummary:
    """Create a brand."""
    row = await catalogue_service.create_reference_row(
        session, "brands", code=payload.code, name=payload.name, country=payload.country
    )
    await audit_service.record_audit(
        session,
        action="brand.created",
        entity_type="brand",
        entity_id=row.id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return BrandSummary(**_reference_payload(row))


@router.patch(
    "/brands/{brand_id}",
    response_model=BrandSummary,
    dependencies=[Depends(_manage_categories)],
    summary="Edit a brand",
)
async def update_brand(
    brand_id: uuid.UUID,
    payload: BrandUpdate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> BrandSummary:
    """Edit a brand."""
    row = await catalogue_service.update_reference_row(
        session,
        "brands",
        brand_id,
        code=payload.code,
        name=payload.name,
        country=payload.country,
        is_active=payload.is_active,
    )
    if row is None:
        raise ApiError("not_found", "The brand was not found.")

    await audit_service.record_audit(
        session,
        action="brand.updated",
        entity_type="brand",
        entity_id=brand_id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return BrandSummary(**_reference_payload(row))


@router.delete(
    "/brands/{brand_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_manage_categories)],
    summary="Delete a brand",
)
async def delete_brand(
    brand_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Soft-delete a brand."""
    deleted = await catalogue_service.soft_delete_reference_row(
        session, "brands", brand_id
    )
    if not deleted:
        raise ApiError("not_found", "The brand was not found.")

    await audit_service.record_audit(
        session,
        action="brand.deleted",
        entity_type="brand",
        entity_id=brand_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/units",
    response_model=list[UnitSummary],
    dependencies=[Depends(_manage_categories)],
    summary="Every unit",
)
async def list_units(
    session: SessionDep,
    user: CurrentUser,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[UnitSummary]:
    """Every unit — all eight, not the truncated five."""
    rows = await catalogue_service.list_reference_rows(
        session, "units", include_inactive=include_inactive
    )
    return [UnitSummary(**_reference_payload(row)) for row in rows]


@router.post(
    "/units",
    response_model=UnitSummary,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_categories)],
    summary="Create a unit",
)
async def create_unit(
    payload: UnitCreate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> UnitSummary:
    """Create a unit."""
    row = await catalogue_service.create_reference_row(
        session,
        "units",
        code=payload.code,
        name=payload.name,
        base_unit=payload.base_unit,
        is_packaging=payload.is_packaging,
        sort_order=payload.sort_order,
    )
    await audit_service.record_audit(
        session,
        action="unit.created",
        entity_type="unit",
        entity_id=row.id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return UnitSummary(**_reference_payload(row))


@router.patch(
    "/units/{unit_id}",
    response_model=UnitSummary,
    dependencies=[Depends(_manage_categories)],
    summary="Edit a unit",
)
async def update_unit(
    unit_id: uuid.UUID,
    payload: UnitUpdate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> UnitSummary:
    """Edit a unit."""
    row = await catalogue_service.update_reference_row(
        session,
        "units",
        unit_id,
        code=payload.code,
        name=payload.name,
        base_unit=payload.base_unit,
        is_packaging=payload.is_packaging,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    if row is None:
        raise ApiError("not_found", "The unit was not found.")

    await audit_service.record_audit(
        session,
        action="unit.updated",
        entity_type="unit",
        entity_id=unit_id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return UnitSummary(**_reference_payload(row))


@router.delete(
    "/units/{unit_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_manage_categories)],
    summary="Delete a unit",
)
async def delete_unit(
    unit_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Soft-delete a unit."""
    deleted = await catalogue_service.soft_delete_reference_row(
        session, "units", unit_id
    )
    if not deleted:
        raise ApiError("not_found", "The unit was not found.")

    await audit_service.record_audit(
        session,
        action="unit.deleted",
        entity_type="unit",
        entity_id=unit_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/medicine-forms",
    response_model=list[MedicineFormSummary],
    dependencies=[Depends(_manage_categories)],
    summary="Every dosage form",
)
async def list_medicine_forms(
    session: SessionDep,
    user: CurrentUser,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[MedicineFormSummary]:
    """Every dosage form."""
    rows = await catalogue_service.list_reference_rows(
        session, "medicine_forms", include_inactive=include_inactive
    )
    return [MedicineFormSummary(**_reference_payload(row)) for row in rows]


@router.post(
    "/medicine-forms",
    response_model=MedicineFormSummary,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_categories)],
    summary="Create a dosage form",
)
async def create_medicine_form(
    payload: MedicineFormCreate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> MedicineFormSummary:
    """Create a dosage form."""
    row = await catalogue_service.create_reference_row(
        session,
        "medicine_forms",
        code=payload.code,
        name=payload.name,
        is_unit_dispensed=payload.is_unit_dispensed,
        sort_order=payload.sort_order,
    )
    await audit_service.record_audit(
        session,
        action="medicine_form.created",
        entity_type="medicine_form",
        entity_id=row.id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return MedicineFormSummary(**_reference_payload(row))


@router.patch(
    "/medicine-forms/{form_id}",
    response_model=MedicineFormSummary,
    dependencies=[Depends(_manage_categories)],
    summary="Edit a dosage form",
)
async def update_medicine_form(
    form_id: uuid.UUID,
    payload: MedicineFormUpdate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> MedicineFormSummary:
    """Edit a dosage form."""
    row = await catalogue_service.update_reference_row(
        session,
        "medicine_forms",
        form_id,
        code=payload.code,
        name=payload.name,
        is_unit_dispensed=payload.is_unit_dispensed,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    if row is None:
        raise ApiError("not_found", "The dosage form was not found.")

    await audit_service.record_audit(
        session,
        action="medicine_form.updated",
        entity_type="medicine_form",
        entity_id=form_id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return MedicineFormSummary(**_reference_payload(row))


@router.delete(
    "/medicine-forms/{form_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_manage_categories)],
    summary="Delete a dosage form",
)
async def delete_medicine_form(
    form_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Soft-delete a dosage form."""
    deleted = await catalogue_service.soft_delete_reference_row(
        session, "medicine_forms", form_id
    )
    if not deleted:
        raise ApiError("not_found", "The dosage form was not found.")

    await audit_service.record_audit(
        session,
        action="medicine_form.deleted",
        entity_type="medicine_form",
        entity_id=form_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/manufacturers",
    response_model=list[ManufacturerSummary],
    dependencies=[Depends(_manage_categories)],
    summary="Every manufacturer",
)
async def list_manufacturers(
    session: SessionDep,
    user: CurrentUser,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[ManufacturerSummary]:
    """Every manufacturer."""
    rows = await catalogue_service.list_reference_rows(
        session, "manufacturers", include_inactive=include_inactive
    )
    return [ManufacturerSummary(**_reference_payload(row)) for row in rows]


@router.post(
    "/manufacturers",
    response_model=ManufacturerSummary,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_manage_categories)],
    summary="Create a manufacturer",
)
async def create_manufacturer(
    payload: ManufacturerCreate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> ManufacturerSummary:
    """Create a manufacturer."""
    row = await catalogue_service.create_reference_row(
        session,
        "manufacturers",
        code=payload.code,
        name=payload.name,
        country=payload.country,
    )
    await audit_service.record_audit(
        session,
        action="manufacturer.created",
        entity_type="manufacturer",
        entity_id=row.id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return ManufacturerSummary(**_reference_payload(row))


@router.patch(
    "/manufacturers/{manufacturer_id}",
    response_model=ManufacturerSummary,
    dependencies=[Depends(_manage_categories)],
    summary="Edit a manufacturer",
)
async def update_manufacturer(
    manufacturer_id: uuid.UUID,
    payload: ManufacturerUpdate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> ManufacturerSummary:
    """Edit a manufacturer."""
    row = await catalogue_service.update_reference_row(
        session,
        "manufacturers",
        manufacturer_id,
        code=payload.code,
        name=payload.name,
        country=payload.country,
        is_active=payload.is_active,
    )
    if row is None:
        raise ApiError("not_found", "The manufacturer was not found.")

    await audit_service.record_audit(
        session,
        action="manufacturer.updated",
        entity_type="manufacturer",
        entity_id=manufacturer_id,
        actor_id=user.staff_member_id,
        after_data={"code": row.code, "name": row.name},
    )
    await session.commit()
    return ManufacturerSummary(**_reference_payload(row))


@router.delete(
    "/manufacturers/{manufacturer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_manage_categories)],
    summary="Delete a manufacturer",
)
async def delete_manufacturer(
    manufacturer_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Soft-delete a manufacturer."""
    deleted = await catalogue_service.soft_delete_reference_row(
        session, "manufacturers", manufacturer_id
    )
    if not deleted:
        raise ApiError("not_found", "The manufacturer was not found.")

    await audit_service.record_audit(
        session,
        action="manufacturer.deleted",
        entity_type="manufacturer",
        entity_id=manufacturer_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- medicines ----------------------------------------------------------------


@router.get(
    "/medicines",
    response_model=list[MedicineSummary],
    dependencies=[Depends(_view_medicines)],
    summary="The medicine list",
)
async def list_medicines(
    session: SessionDep,
    user: CurrentUser,
    search: Annotated[str | None, Query(max_length=120)] = None,
    category_id: Annotated[uuid.UUID | None, Query()] = None,
    brand_id: Annotated[uuid.UUID | None, Query()] = None,
    manufacturer_id: Annotated[uuid.UUID | None, Query()] = None,
    form_id: Annotated[uuid.UUID | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = True,
    requires_prescription: Annotated[bool | None, Query()] = None,
    stock_status: Annotated[StockStatus | None, Query()] = None,
    sort: Annotated[str, Query(max_length=30)] = "name",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[MedicineSummary]:
    """The medicine list.

    `search` matches the name, the generic name, the SKU, the **barcode**,
    the brand and the category (F-10). A barcode is matched **exactly** —
    a scanner sends a code, not a word.

    `stock_status` is a **closed set** — `in_stock`, `low` or
    `out_of_stock` — so an unrecognised value is a `422` rather than a
    filter that quietly returns everything. `low` compares the medicine's
    total available (summed over every batch) with **its own** reorder
    level — the same definition the dashboard's `low_stock_count` uses.
    """
    rows, _total = await catalogue_service.list_medicines(
        session,
        search=search,
        category_id=category_id,
        brand_id=brand_id,
        manufacturer_id=manufacturer_id,
        form_id=form_id,
        is_active=is_active,
        requires_prescription=requires_prescription,
        stock_status=stock_status,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return [MedicineSummary(**row) for row in rows]


@router.post(
    "/medicines",
    response_model=MedicineDetail,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_add_medicine)],
    summary="Create a medicine",
)
async def create_medicine(
    payload: MedicineCreate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> MedicineDetail:
    """Create a medicine.

    The **code is minted server-side** — the client never sends one.
    """
    await _assert_units_exist(session, payload.base_unit_id, payload.sale_unit_id)

    medicine = await catalogue_service.create_medicine(
        session,
        name=payload.name,
        base_unit_id=payload.base_unit_id,
        sale_unit_id=payload.sale_unit_id,
        generic_name=payload.generic_name,
        strength=payload.strength,
        form_id=payload.form_id,
        brand_id=payload.brand_id,
        category_id=payload.category_id,
        manufacturer_id=payload.manufacturer_id,
        pack_size=payload.pack_size,
        requires_prescription=payload.requires_prescription,
        is_controlled=payload.is_controlled,
        is_narcotic=payload.is_narcotic,
        reorder_level=payload.reorder_level,
        default_purchase_price=payload.default_purchase_price,
        default_selling_price=payload.default_selling_price,
        default_mrp=payload.default_mrp,
        tax_rule_id=payload.tax_rule_id,
        created_by=user.staff_member_id,
    )

    await audit_service.record_audit(
        session,
        action="medicine.created",
        entity_type="medicine",
        entity_id=medicine.id,
        actor_id=user.staff_member_id,
        after_data={
            "medicine_code": medicine.medicine_code,
            "name": medicine.name,
            "generic_name": medicine.generic_name,
        },
    )
    await session.commit()

    detail = await catalogue_service.get_medicine(session, medicine.id)
    if detail is None:
        raise ApiError("internal.error", "The medicine could not be read back.")
    return MedicineDetail(**detail)


@router.get(
    "/medicines/{medicine_id}",
    response_model=MedicineDetail,
    dependencies=[Depends(_view_medicines)],
    summary="Read one medicine",
)
async def read_medicine(
    medicine_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> MedicineDetail:
    """One medicine, in full."""
    detail = await catalogue_service.get_medicine(session, medicine_id)
    if detail is None:
        raise ApiError("medicine.not_found", "The medicine was not found.")
    return MedicineDetail(**detail)


@router.patch(
    "/medicines/{medicine_id}",
    response_model=MedicineDetail,
    dependencies=[Depends(_edit_medicine)],
    summary="Edit a medicine",
)
async def update_medicine(
    medicine_id: uuid.UUID,
    payload: MedicineUpdate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> MedicineDetail:
    """Edit a medicine.

    The **code is not editable** — it is the identifier the frontend, the
    barcode labels and the stock ledger refer to.
    """
    if payload.base_unit_id is not None or payload.sale_unit_id is not None:
        await _assert_units_exist(
            session,
            payload.base_unit_id or (await _medicine_unit_ids(session, medicine_id))[0],
            payload.sale_unit_id or (await _medicine_unit_ids(session, medicine_id))[1],
        )

    medicine = await catalogue_service.update_medicine(
        session,
        medicine_id,
        name=payload.name,
        generic_name=payload.generic_name,
        strength=payload.strength,
        form_id=payload.form_id,
        brand_id=payload.brand_id,
        category_id=payload.category_id,
        manufacturer_id=payload.manufacturer_id,
        base_unit_id=payload.base_unit_id,
        sale_unit_id=payload.sale_unit_id,
        pack_size=payload.pack_size,
        requires_prescription=payload.requires_prescription,
        is_controlled=payload.is_controlled,
        is_narcotic=payload.is_narcotic,
        reorder_level=payload.reorder_level,
        default_purchase_price=payload.default_purchase_price,
        default_selling_price=payload.default_selling_price,
        default_mrp=payload.default_mrp,
        tax_rule_id=payload.tax_rule_id,
        is_active=payload.is_active,
    )
    if medicine is None:
        raise ApiError("medicine.not_found", "The medicine was not found.")

    await audit_service.record_audit(
        session,
        action="medicine.updated",
        entity_type="medicine",
        entity_id=medicine_id,
        actor_id=user.staff_member_id,
        after_data={
            "medicine_code": medicine.medicine_code,
            "name": medicine.name,
            "is_active": medicine.is_active,
        },
    )
    await session.commit()

    detail = await catalogue_service.get_medicine(session, medicine_id)
    if detail is None:
        raise ApiError("internal.error", "The medicine could not be read back.")
    return MedicineDetail(**detail)


@router.delete(
    "/medicines/{medicine_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_delete_medicine)],
    summary="Delete a medicine",
)
async def delete_medicine(
    medicine_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Soft-delete a medicine.

    A medicine referenced by any posted transaction is never hard-deleted.
    """
    deleted = await catalogue_service.soft_delete_medicine(session, medicine_id)
    if not deleted:
        raise ApiError("medicine.not_found", "The medicine was not found.")

    await audit_service.record_audit(
        session,
        action="medicine.deleted",
        entity_type="medicine",
        entity_id=medicine_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/medicines/{medicine_id}/batches",
    response_model=list[BatchSummary],
    dependencies=[Depends(_manage_batches)],
    summary="The batches of a medicine",
)
async def list_medicine_batches(
    medicine_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    include_inactive: Annotated[bool, Query()] = False,
) -> list[BatchSummary]:
    """The batches of one medicine, **expiry ascending**.

    The order is FEFO — the batch that expires soonest comes first.
    Expired batches are included but flagged `is_expired`; they are never
    offered in the POS batch picker.
    """
    batches = await catalogue_service.list_medicine_batches(
        session, medicine_id, include_inactive=include_inactive
    )
    return [BatchSummary(**batch) for batch in batches]


# --- barcodes -----------------------------------------------------------------


@router.get(
    "/barcodes",
    response_model=list[BarcodeSummary],
    dependencies=[Depends(_manage_barcodes)],
    summary="The barcode list",
)
async def list_barcodes(
    session: SessionDep,
    user: CurrentUser,
    medicine_id: Annotated[uuid.UUID | None, Query()] = None,
    barcode: Annotated[str | None, Query(max_length=100)] = None,
) -> list[BarcodeSummary]:
    """Every barcode, optionally narrowed to one medicine."""
    rows = await catalogue_service.list_barcodes(
        session, medicine_id=medicine_id, barcode=barcode
    )
    return [BarcodeSummary(**row) for row in rows]


@router.get(
    "/barcodes/lookup",
    response_model=BarcodeLookup,
    dependencies=[Depends(_view_medicines)],
    summary="Resolve a barcode exactly",
)
async def lookup_barcode(
    session: SessionDep,
    user: CurrentUser,
    barcode: Annotated[str, Query(min_length=1, max_length=100)],
) -> BarcodeLookup:
    """The **exact** barcode lookup the POS scanner uses.

    A barcode is unique server-wide, so this resolves to one medicine with
    no ambiguity. An unknown barcode is `404 barcode.not_found` — not a
    partial match, which would sell the wrong thing.
    """
    found = await catalogue_service.find_by_barcode(session, barcode)
    if found is None:
        raise ApiError(
            "barcode.not_found",
            "No medicine carries that barcode.",
            params={"barcode": barcode},
        )
    return BarcodeLookup(**found)


@router.post(
    "/medicines/{medicine_id}/barcodes",
    response_model=BarcodeSummary,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_edit_medicine)],
    summary="Attach a barcode to a medicine",
)
async def add_barcode(
    medicine_id: uuid.UUID,
    payload: BarcodeCreate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> BarcodeSummary:
    """Attach a barcode to a medicine.

    A barcode is unique **server-wide**, so a duplicate is
    `409 barcode.duplicate` — a scan can never be ambiguous.
    """
    detail = await catalogue_service.get_medicine(session, medicine_id)
    if detail is None:
        raise ApiError("medicine.not_found", "The medicine was not found.")

    row = await catalogue_service.add_barcode(
        session,
        medicine_id=medicine_id,
        barcode=payload.barcode,
        barcode_type=payload.barcode_type,
        is_primary=payload.is_primary,
    )

    await audit_service.record_audit(
        session,
        action="medicine.barcode_added",
        entity_type="medicine",
        entity_id=medicine_id,
        actor_id=user.staff_member_id,
        after_data={"barcode": row.barcode, "barcode_type": row.barcode_type},
    )
    await session.commit()

    rows = await catalogue_service.list_barcodes(
        session, medicine_id=medicine_id, barcode=row.barcode
    )
    for candidate in rows:
        if candidate["id"] == str(row.id):
            return BarcodeSummary(**candidate)

    raise ApiError("internal.error", "The barcode could not be read back.")


@router.delete(
    "/barcodes/{barcode_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_edit_medicine)],
    summary="Remove a barcode",
)
async def delete_barcode(
    barcode_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Soft-delete a barcode.

    The value is released, so the same printed code can be attached to a
    different medicine later.
    """
    deleted = await catalogue_service.soft_delete_barcode(session, barcode_id)
    if not deleted:
        raise ApiError("not_found", "The barcode was not found.")

    await audit_service.record_audit(
        session,
        action="medicine.barcode_removed",
        entity_type="medicine_barcode",
        entity_id=barcode_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- unit conversions ---------------------------------------------------------


@router.get(
    "/medicines/{medicine_id}/unit-conversions",
    response_model=list[UnitConversionSummary],
    dependencies=[Depends(_view_medicines)],
    summary="The conversions of a medicine",
)
async def list_unit_conversions(
    medicine_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> list[UnitConversionSummary]:
    """The conversions defined for one medicine.

    Per medicine, **never global** (api-contracts §3.8).
    """
    rows = await catalogue_service.list_unit_conversions(session, medicine_id)
    return [UnitConversionSummary(**row) for row in rows]


@router.post(
    "/medicines/{medicine_id}/unit-conversions",
    response_model=UnitConversionSummary,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_edit_medicine)],
    summary="Define a conversion",
)
async def add_unit_conversion(
    medicine_id: uuid.UUID,
    payload: UnitConversionCreate,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> UnitConversionSummary:
    """Define a conversion for one medicine."""
    detail = await catalogue_service.get_medicine(session, medicine_id)
    if detail is None:
        raise ApiError("medicine.not_found", "The medicine was not found.")

    row = await catalogue_service.add_unit_conversion(
        session,
        medicine_id=medicine_id,
        from_unit_id=payload.from_unit_id,
        to_unit_id=payload.to_unit_id,
        factor=payload.factor,
        is_purchase_unit=payload.is_purchase_unit,
        is_sale_unit=payload.is_sale_unit,
    )

    await audit_service.record_audit(
        session,
        action="medicine.unit_conversion_added",
        entity_type="medicine",
        entity_id=medicine_id,
        actor_id=user.staff_member_id,
        after_data={"factor": str(payload.factor)},
    )
    await session.commit()

    rows = await catalogue_service.list_unit_conversions(session, medicine_id)
    for candidate in rows:
        if candidate["id"] == str(row.id):
            return UnitConversionSummary(**candidate)

    raise ApiError("internal.error", "The conversion could not be read back.")


@router.delete(
    "/unit-conversions/{conversion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_edit_medicine)],
    summary="Remove a conversion",
)
async def delete_unit_conversion(
    conversion_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    _: Annotated[None, Depends(require_csrf)],
) -> Response:
    """Remove a conversion."""
    deleted = await catalogue_service.delete_unit_conversion(session, conversion_id)
    if not deleted:
        raise ApiError("not_found", "The conversion was not found.")

    await audit_service.record_audit(
        session,
        action="medicine.unit_conversion_removed",
        entity_type="medicine_unit_conversion",
        entity_id=conversion_id,
        actor_id=user.staff_member_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- helpers ------------------------------------------------------------------


async def _assert_units_exist(
    session: SessionDep,
    base_unit_id: uuid.UUID,
    sale_unit_id: uuid.UUID,
) -> None:
    """Check that both units exist.

    A medicine with a unit that does not exist would break every later
    read, so the check happens at write time.
    """
    for unit_id in (base_unit_id, sale_unit_id):
        unit = await catalogue_service.get_reference_row(session, "units", unit_id)
        if unit is None:
            raise ApiError(
                "unit_conversion.missing",
                "That unit does not exist.",
                params={"unit_id": str(unit_id)},
            )


async def _medicine_unit_ids(
    session: SessionDep, medicine_id: uuid.UUID
) -> tuple[uuid.UUID, uuid.UUID]:
    """The medicine's base and sale units."""
    from sqlalchemy import select

    from app.models.medicines import Medicine

    result = await session.execute(
        select(Medicine.base_unit_id, Medicine.sale_unit_id).where(
            Medicine.id == medicine_id
        )
    )
    row = result.first()
    if row is None:
        raise ApiError("medicine.not_found", "The medicine was not found.")
    return uuid.UUID(str(row[0])), uuid.UUID(str(row[1]))
