/**
 * The catalogue: the reference vocabularies, the medicine master, the
 * barcodes, the unit conversions and the batches.
 *
 * Two rules run through this module.
 *
 * **The reference lists are complete.** The frontend once shipped
 * truncated subsets — 6 of 10 categories, 5 of 6 brands, 5 of 8 units —
 * and a dropdown that silently omits half its vocabulary is a dropdown
 * that sells the wrong thing. Every list here asks the server for the
 * whole set, and the server seeds the whole set.
 *
 * **The generic name and the dosage form never share a field.** The
 * INN name is `generic_name`; the dosage form is `form`. The POS once
 * bound both to one column, which is how "generic" came to mean
 * "tablet" on one screen and "paracetamol" on another.
 */

import { del, get, patch, post } from "@/lib/offline/api";
import type { ReferenceRef } from "@/lib/api/types";

/** One medicine category. */
export type Category = {
  id: string;
  code: string;
  name: string;
  parent_id: string | null;
  sort_order: number;
  description: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

/** One brand. */
export type Brand = {
  id: string;
  code: string;
  name: string;
  country: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

/** One unit of measure. */
export type Unit = {
  id: string;
  code: string;
  name: string;
  base_unit: boolean;
  is_packaging: boolean;
  sort_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

/** One dosage form. */
export type MedicineForm = {
  id: string;
  code: string;
  name: string;
  is_unit_dispensed: boolean;
  sort_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

/** One manufacturer. */
export type Manufacturer = {
  id: string;
  code: string;
  name: string;
  country: string | null;
  is_active: boolean;
  created_at: string;
};

/** A medicine as the list shows it. */
export type Medicine = {
  id: string;
  medicine_code: string;
  name: string;
  generic_name: string | null;
  strength: string | null;
  form: ReferenceRef | null;
  brand: ReferenceRef | null;
  category: ReferenceRef | null;
  base_unit: ReferenceRef | null;
  sale_unit: ReferenceRef | null;
  pack_size: string;
  requires_prescription: boolean;
  is_controlled: boolean;
  is_narcotic: boolean;
  default_selling_price: string;
  default_mrp: string;
  reorder_level: string;
  is_active: boolean;
  /** The total available across every location and batch. */
  total_available: string | null;
};

/** A medicine in full. */
export type MedicineDetail = Medicine & {
  manufacturer: ReferenceRef | null;
  default_purchase_price: string;
  tax_rule_id: string | null;
  created_by: string | null;
  created_at: string;
  updated_at: string;
};

/** The body for creating a medicine. There is no `medicine_code`. */
export type MedicineCreate = {
  name: string;
  generic_name?: string | null;
  strength?: string | null;
  form_id?: string | null;
  brand_id?: string | null;
  category_id?: string | null;
  manufacturer_id?: string | null;
  base_unit_id: string;
  sale_unit_id: string;
  pack_size?: string;
  requires_prescription?: boolean;
  is_controlled?: boolean;
  is_narcotic?: boolean;
  reorder_level?: string;
  default_purchase_price?: string;
  default_selling_price?: string;
  default_mrp?: string;
  tax_rule_id?: string | null;
};

/** The body for editing a medicine. The code is not editable. */
export type MedicineUpdate = Partial<MedicineCreate> & { is_active?: boolean };

/** One barcode, with the medicine it belongs to. */
export type Barcode = {
  id: string;
  medicine_id: string;
  medicine_code: string;
  medicine_name: string;
  barcode: string;
  barcode_type: string;
  is_primary: boolean;
  is_active: boolean;
};

/** The answer to an exact barcode lookup. */
export type BarcodeLookup = {
  id: string;
  medicine_id: string;
  medicine_code: string;
  name: string;
  generic_name: string | null;
  strength: string | null;
  barcode: string;
  barcode_type: string;
  is_primary: boolean;
};

/** One conversion, per medicine. */
export type UnitConversion = {
  id: string;
  medicine_id: string;
  from_unit: ReferenceRef | null;
  to_unit: ReferenceRef | null;
  factor: string;
  is_purchase_unit: boolean;
  is_sale_unit: boolean;
};

/** One batch of a medicine. */
export type Batch = {
  id: string;
  medicine_id: string;
  batch_number: string;
  manufacture_date: string | null;
  expiry_date: string;
  status: string;
  /** Computed from the expiry date, never stored. */
  is_expired: boolean;
  /** Whether the POS may offer this batch. */
  is_sellable: boolean;
  unit_cost: string;
  selling_price: string;
  mrp: string;
  quantity_available: string;
};

/** The query every medicine list takes. */
export type MedicineQuery = {
  search?: string;
  category_id?: string;
  brand_id?: string;
  manufacturer_id?: string;
  form_id?: string;
  is_active?: boolean;
  requires_prescription?: boolean;
  stock_status?: "in_stock" | "low" | "out_of_stock";
  sort?: "name" | "medicine_code" | "created_at";
  page?: number;
  page_size?: number;
};

/**
 * The reference lists.
 *
 * The server returns **every** row — no pagination, no truncation. The
 * server seeds the full set (10 categories, 6 brands, 8 units, 8 dosage
 * forms, 7 manufacturers) and the frontend asks for all of it.
 */
export function listCategories(query?: {
  include_inactive?: boolean;
}): Promise<Category[]> {
  return get<Category[]>("/categories", query);
}

export function listBrands(query?: {
  include_inactive?: boolean;
}): Promise<Brand[]> {
  return get<Brand[]>("/brands", query);
}

export function listUnits(query?: {
  include_inactive?: boolean;
}): Promise<Unit[]> {
  return get<Unit[]>("/units", query);
}

export function listMedicineForms(query?: {
  include_inactive?: boolean;
}): Promise<MedicineForm[]> {
  return get<MedicineForm[]>("/medicine-forms", query);
}

export function listManufacturers(query?: {
  include_inactive?: boolean;
}): Promise<Manufacturer[]> {
  return get<Manufacturer[]>("/manufacturers", query);
}

// --- the medicine master ----------------------------------------------------

/** The medicine list. */
export function listMedicines(
  query?: MedicineQuery,
): Promise<Medicine[]> {
  return get<Medicine[]>("/medicines", query);
}

/** One medicine in full. */
export function getMedicine(
  id: string,
): Promise<MedicineDetail> {
  return get<MedicineDetail>(`/medicines/${id}`);
}

/**
 * Create a medicine.
 *
 * The **code is minted by the server** (`MED-{NNNN}`), so the client
 * never sends one.
 */
export function createMedicine(
  body: MedicineCreate,
): Promise<MedicineDetail> {
  return post<MedicineDetail>("/medicines", body);
}

/** Edit a medicine. */
export function updateMedicine(
  id: string,
  body: MedicineUpdate,
): Promise<MedicineDetail> {
  return patch<MedicineDetail>(`/medicines/${id}`, body);
}

/**
 * Delete a medicine.
 *
 * A **soft delete** — the row stays, its `deleted_at` is set, and its
 * code is released for reuse. A medicine referenced by a posted
 * transaction is never hard-deleted.
 */
export function deleteMedicine(id: string): Promise<void> {
  return del<void>(`/medicines/${id}`);
}

// --- barcodes ---------------------------------------------------------------

/**
 * The barcode list.
 *
 * The **exact** lookup the scanner uses is `/barcodes/lookup`; this is
 * the management list, and it is guarded by a different permission.
 */
export function listBarcodes(query?: {
  medicine_id?: string;
  barcode?: string;
}): Promise<Barcode[]> {
  return get<Barcode[]>("/barcodes", query);
}

/** Resolve a barcode **exactly**. */
export function lookupBarcode(
  barcode: string,
): Promise<BarcodeLookup> {
  return get<BarcodeLookup>("/barcodes/lookup", { barcode });
}

/** Attach a barcode to a medicine. */
export function createBarcode(
  medicineId: string,
  body: { barcode: string; barcode_type?: string; is_primary?: boolean },
): Promise<Barcode> {
  return post<Barcode>(`/medicines/${medicineId}/barcodes`, body);
}

/** Remove a barcode. */
export function deleteBarcode(id: string): Promise<void> {
  return del<void>(`/barcodes/${id}`);
}

// --- unit conversions -------------------------------------------------------

/** The conversions of a medicine. Conversions are never global. */
export function listUnitConversions(
  medicineId: string,
): Promise<UnitConversion[]> {
  return get<UnitConversion[]>(`/medicines/${medicineId}/unit-conversions`);
}

/** Define a conversion for a medicine. */
export function createUnitConversion(
  medicineId: string,
  body: {
    from_unit_id: string;
    to_unit_id: string;
    factor: string;
    is_purchase_unit?: boolean;
    is_sale_unit?: boolean;
  },
): Promise<UnitConversion> {
  return post<UnitConversion>(
    `/medicines/${medicineId}/unit-conversions`,
    body,
  );
}

/** Remove a conversion. */
export function deleteUnitConversion(id: string): Promise<void> {
  return del<void>(`/unit-conversions/${id}`);
}

// --- batches ----------------------------------------------------------------

/**
 * The batches of a medicine, **expiry ascending**.
 *
 * Expired batches are included but flagged `is_expired`; they are never
 * offered in the POS batch picker.
 */
export function listMedicineBatches(
  medicineId: string,
  query?: { include_inactive?: boolean },
): Promise<Batch[]> {
  return get<Batch[]>(`/medicines/${medicineId}/batches`, query);
}

// --- the reference-data writes ---------------------------------------------
//
// Each vocabulary has the same four operations, so they share one shape
// rather than four near-identical modules.

export type CategoryCreate = {
  code: string;
  name: string;
  parent_id?: string | null;
  sort_order?: number;
  description?: string | null;
};

export function createCategory(
  body: CategoryCreate,
): Promise<Category> {
  return post<Category>("/categories", body);
}

export function updateCategory(
  id: string,
  body: Partial<CategoryCreate> & { is_active?: boolean },
): Promise<Category> {
  return patch<Category>(`/categories/${id}`, body);
}

export function deleteCategory(id: string): Promise<void> {
  return del<void>(`/categories/${id}`);
}

export type BrandCreate = {
  code: string;
  name: string;
  country?: string | null;
};

export function createBrand(
  body: BrandCreate,
): Promise<Brand> {
  return post<Brand>("/brands", body);
}

export function updateBrand(
  id: string,
  body: Partial<BrandCreate> & { is_active?: boolean },
): Promise<Brand> {
  return patch<Brand>(`/brands/${id}`, body);
}

export function deleteBrand(id: string): Promise<void> {
  return del<void>(`/brands/${id}`);
}

export type UnitCreate = {
  code: string;
  name: string;
  base_unit?: boolean;
  is_packaging?: boolean;
  sort_order?: number;
};

export function createUnit(
  body: UnitCreate,
): Promise<Unit> {
  return post<Unit>("/units", body);
}

export function updateUnit(
  id: string,
  body: Partial<UnitCreate> & { is_active?: boolean },
): Promise<Unit> {
  return patch<Unit>(`/units/${id}`, body);
}

export function deleteUnit(id: string): Promise<void> {
  return del<void>(`/units/${id}`);
}

export type MedicineFormCreate = {
  code: string;
  name: string;
  is_unit_dispensed?: boolean;
  sort_order?: number;
};

export function createMedicineForm(
  body: MedicineFormCreate,
): Promise<MedicineForm> {
  return post<MedicineForm>("/medicine-forms", body);
}

export function updateMedicineForm(
  id: string,
  body: Partial<MedicineFormCreate> & { is_active?: boolean },
): Promise<MedicineForm> {
  return patch<MedicineForm>(`/medicine-forms/${id}`, body);
}

export function deleteMedicineForm(id: string): Promise<void> {
  return del<void>(`/medicine-forms/${id}`);
}

export type ManufacturerCreate = {
  code: string;
  name: string;
  country?: string | null;
};

export function createManufacturer(
  body: ManufacturerCreate,
): Promise<Manufacturer> {
  return post<Manufacturer>("/manufacturers", body);
}

export function updateManufacturer(
  id: string,
  body: Partial<ManufacturerCreate> & { is_active?: boolean },
): Promise<Manufacturer> {
  return patch<Manufacturer>(`/manufacturers/${id}`, body);
}

export function deleteManufacturer(id: string): Promise<void> {
  return del<void>(`/manufacturers/${id}`);
}
