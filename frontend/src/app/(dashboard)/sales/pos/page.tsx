"use client";

/**
 * The till.
 *
 * This page is rewritten against the API, and the rewrite is what fixes
 * six defects that the mock could not:
 *
 * 1. **The cart line is a real cart line.** `{ medicine_id, batch_id,
 *    unit_id, quantity }` — not `{ id, qty }`. The old shape could not
 *    be sent to the server at all.
 * 2. **The payment step replaces two buttons that both cleared the
 *    cart.** The old "Receipt" and "Pay" buttons did the same thing:
 *    they emptied the cart. Neither took a tender.
 * 3. **The tax is the server's.** The old page hardcoded
 *    `TAX_RATE = 0.1` and multiplied it out in the browser. The tax
 *    rules live on the server, where they can be changed by a manager;
 *    a till that computes its own tax will disagree with the ledger.
 * 4. **The search is the API's.** `GET /medicines?search=` and
 *    `GET /barcodes/lookup?barcode=`. The old page filtered a
 *    hardcoded array, so a barcode scanner found nothing.
 * 5. **The catalogue is the API's.** The old page sold from sixteen
 *    hardcoded medicines with invented prices and stock levels.
 * 6. **The group discount is visible.** The customer dropdown now holds
 *    a **`customer_id`**, so the server resolves the customer's group and
 *    applies its discount — and the till shows the discount it applied.
 * 7. **The "Low" badge reads the medicine's own reorder level.** The
 *    badge used to compare the available quantity against a `10` typed
 *    into the browser — a second definition of "low stock" that the
 *    server never agreed with. It now reads `reorder_level` from the
 *    medicine, which is the same figure the dashboard's low-stock count
 *    and the `stock_status=low` filter use.
 *
 * **The totals are never computed here.** The page calls
 * `POST /sales/validate` on every cart change and renders what comes
 * back. That is the whole design: the server is the authority on
 * price, discount and tax, and the browser's only job is to show the
 * answer.
 */

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  ChevronDown,
  CreditCard,
  Minus,
  Pill,
  Plus,
  Printer,
  ReceiptText,
  ShoppingCart,
  UserRound,
} from "lucide-react";
import { ActionButton } from "@/components/ui/action-button";
import { IconTile } from "@/components/inventory/icon-tile";
import { Toolbar, SearchField } from "@/components/inventory/toolbar";
import {
  MedicineArt,
  type MedicineForm,
  type MedicineTone,
} from "@/components/sales/medicine-art";
import { ReceiptPrintDialog } from "@/components/receipt/receipt-print-dialog";
import { useMessages } from "@/components/offline/message-provider";
import { useBusinessSettings } from "@/components/settings/business-settings-provider";
import { useResource } from "@/hooks/use-resource";
import { ApiError } from "@/lib/offline/api";
import {
  createSale,
  listPaymentMethods,
  validateSale,
  type LineProblem,
  type PaymentMethod,
  type SaleValidateResponse,
} from "@/lib/api/sales";
import { newIdempotencyKey } from "@/lib/api/purchasing";
import {
  listMedicines,
  listUnits,
  lookupBarcode,
  type Medicine,
} from "@/lib/api/catalogue";
import { listCustomers, type Customer } from "@/lib/api/customers";
import { formatCurrency, formatQuantity } from "@/lib/format";
import { cn } from "@/lib/utils";

// --- the cart ------------------------------------------------------------------

/**
 * One line of the cart.
 *
 * The **batch** is part of the line because FEFO may split a quantity
 * across two batches: the server says which batch to use, and the till
 * shows it. `quantity` is a string because it crosses the wire as one —
 * a whole number of units, `"3"` for three.
 */
type CartLine = {
  medicine_id: string;
  batch_id: string | null;
  unit_id: string;
  quantity: string;
  /** The cashier's line discount, as a percentage number. */
  discount_percent: string;
};

/** The identity of a line in the cart. */
function lineKey(line: CartLine): string {
  return `${line.medicine_id}:${line.batch_id ?? "-"}`;
}

/** One whole unit up or down. A quantity is an integer count of units. */
function stepQuantity(quantity: string, delta: number): string {
  const value = Math.round(Number(quantity)) + delta;
  if (value <= 0) return "0";
  return String(value);
}

// --- the catalogue tile --------------------------------------------------------

/**
 * The medicine's form, mapped to the artwork's vocabulary.
 *
 * The API's `form.code` is the catalogue's own code; the artwork knows
 * a handful of shapes. An unknown form gets a neutral shape rather than
 * a wrong one.
 */
function artFor(medicine: Medicine): {
  kind: MedicineForm;
  tone: MedicineTone;
} {
  const code = (medicine.form?.code ?? "").toLowerCase();

  const kind: MedicineForm = code.includes("capsul")
    ? "capsule"
    : code.includes("tablet")
      ? "tablet"
      : code.includes("inhal")
        ? "inhaler"
        : code.includes("softgel")
          ? "softgel"
          : "tablet";

  const tones: MedicineTone[] = [
    "blue",
    "rose",
    "green",
    "orange",
    "pink",
    "amber",
    "cyan",
    "violet",
  ];
  const seed = medicine.name.charCodeAt(0) + medicine.name.length;

  return { kind, tone: tones[seed % tones.length] };
}

/** The dose line under the name. */
function doseFor(medicine: Medicine): string {
  if (medicine.strength) return medicine.strength;
  return medicine.generic_name ?? medicine.form?.name ?? "";
}

// --- the page ------------------------------------------------------------------

export default function PointOfSalePage() {
  const { t } = useMessages();

  // Whether a receipt prints by itself when the sale is posted. The
  // shop sets this once, on the invoice settings screen, so that every
  // till in the shop behaves the same way.
  const { settings } = useBusinessSettings();
  const autoPrint = settings?.receipt_auto_print ?? false;

  const [query, setQuery] = useState("");
  const [customerId, setCustomerId] = useState<string>("");
  const [cart, setCart] = useState<CartLine[]>([]);
  const [validated, setValidated] = useState<SaleValidateResponse | null>(null);
  const [tenderAmount, setTenderAmount] = useState<string>("");
  /** The barcode the scanner read, and whether it resolved. */
  const [barcodeError, setBarcodeError] = useState<string | null>(null);
  const [posting, setPosting] = useState(false);
  const [sale, setSale] = useState<{
    id: string;
    sale_number: string;
    grand_total: string;
  } | null>(null);
  const [saleError, setSaleError] = useState<ApiError | null>(null);

  // The catalogue. The search is **debounced** — a cashier types fast,
  // and one request per keystroke floods the server for no benefit.
  const [searchTerm, setSearchTerm] = useState("");
  useEffect(() => {
    const timer = window.setTimeout(() => setSearchTerm(query.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [query]);

  const medicines = useResource<Medicine[]>(
    () =>
      listMedicines({
        search: searchTerm || undefined,
        is_active: true,
        page_size: 60,
      }),
    [searchTerm],
  );

  const customers = useResource<Customer[]>(
    () => listCustomers({ is_active: true, page_size: 100 }),
    [],
  );

  const paymentMethods = useResource<PaymentMethod[]>(
    () => listPaymentMethods(),
    [],
  );

  const units = useResource(
    () => listUnits(),
    [],
  );

  // The sale unit of a medicine: the unit it is sold in.
  const saleUnitFor = useCallback(
    (medicine: Medicine): string => {
      if (medicine.sale_unit?.id) return medicine.sale_unit.id;
      if (medicine.base_unit?.id) return medicine.base_unit.id;
      return units.data?.[0]?.id ?? "";
    },
    [units.data],
  );

  /**
   * The dry run.
   *
   * Every cart change re-prices the cart on the server. The response
   * carries the authoritative totals **and** the per-line problems, so
   * the till can show all of them at once.
   */
  const validateRef = useRef(0);

  /**
   * The idempotency key of the checkout in progress.
   *
   * The key is minted **once per cart** and reused on every retry: a
   * "Pay" that times out and is pressed again must return the original
   * sale, not post a second one. A changed cart, a changed customer or a
   * completed sale starts a fresh key.
   */
  const saleKeyRef = useRef<string | null>(null);

  useEffect(() => {
    saleKeyRef.current = null;
  }, [cart, customerId]);

  useEffect(() => {
    // The empty cart is not priced — there is nothing to price, and
    // asking the server about it would be noise.
    if (cart.length === 0) return;

    let cancelled = false;
    const ticket = ++validateRef.current;

    // The request is started here and **settled in its callback**, so
    // the effect subscribes to the answer rather than setting state in
    // its own body.
    void validateSale({
      customer_id: customerId || null,
      items: cart.map((line) => ({
        medicine_id: line.medicine_id,
        batch_id: line.batch_id,
        quantity: line.quantity,
        unit_id: line.unit_id,
        discount_percent: line.discount_percent,
      })),
    }).then(
      (response) => {
        if (cancelled) return;
        // A response for a cart that has since changed is stale. It is
        // discarded rather than rendered — showing old totals against a
        // new cart is how a cashier takes the wrong money.
        if (ticket !== validateRef.current) return;
        setValidated(response.data);
      },
      () => {
        if (cancelled) return;
        if (ticket !== validateRef.current) return;
        setValidated(null);
      },
    );

    return () => {
      cancelled = true;
    };
  }, [cart, customerId]);

  /**
   * The totals are the server's.
   *
   * An empty cart has no totals, and a cart that has never been priced
   * has none either — the till shows zero, not a locally computed
   * guess.
   */
  const totals = cart.length === 0 ? null : (validated?.totals ?? null);
  const grandTotal = totals?.grand_total ?? "0.00";
  const lineDiscountTotal = totals?.line_discount_total ?? "0.00";
  const taxTotal = totals?.tax_total ?? "0.00";

  /**
   * The server answers **one entry per allocation**, not one per cart
   * line: FEFO may split a line across two batches. The cart renders
   * one row per cart line, so the allocations are keyed by the
   * response's `line_index` and folded back together here.
   */
  const pricedByLine = useMemo(() => {
    const byLine = new Map<
      number,
      {
        medicine_id: string;
        unit_price: string;
        line_total_cents: number;
        problems: LineProblem[];
      }
    >();

    for (const item of validated?.items ?? []) {
      const cents = Math.round(Number(item.line_total) * 100);
      const existing = byLine.get(item.line_index);

      if (existing) {
        existing.line_total_cents += cents;
        for (const problem of item.problems) {
          if (!existing.problems.some((seen) => seen.code === problem.code)) {
            existing.problems.push(problem);
          }
        }
      } else {
        byLine.set(item.line_index, {
          medicine_id: item.medicine_id,
          unit_price: item.unit_price,
          line_total_cents: cents,
          problems: [...item.problems],
        });
      }
    }

    return byLine;
  }, [validated]);

  /** The number of units in the order — the sum of the quantities, not
   * the number of rows. Whole units sum to a whole unit. */
  const totalQuantity = cart.reduce(
    (sum, line) => sum + Math.round(Number(line.quantity)),
    0,
  );

  const customer = useMemo(
    () => customers.data?.find((row) => row.id === customerId) ?? null,
    [customers.data, customerId],
  );

  // The first cash tender is the default — a pharmacy sells mostly for
  // cash, and making the cashier pick before every sale is friction.
  //
  // It is **derived**, not stored: until the cashier chooses a tender
  // the cash one is used, and the choice itself is held separately.
  const [chosenTenderId, setChosenTenderId] = useState<string>("");
  const defaultTenderId =
    paymentMethods.data?.find((row) => row.is_cash)?.id ?? "";
  const tenderMethodId = chosenTenderId || defaultTenderId;

  const tenderMethod = useMemo(
    () =>
      paymentMethods.data?.find((row) => row.id === tenderMethodId) ?? null,
    [paymentMethods.data, tenderMethodId],
  );

  const tenderValue = Number(tenderAmount || "0");
  const changeDue =
    tenderMethod?.is_cash && tenderValue > Number(grandTotal)
      ? (tenderValue - Number(grandTotal)).toFixed(2)
      : "0.00";

  function addToCart(medicine: Medicine) {
    const unitId = saleUnitFor(medicine);
    if (!unitId) return;

    setCart((current) => {
      const existing = current.find(
        (line) =>
          line.medicine_id === medicine.id && line.batch_id === null,
      );

      if (existing) {
        return current.map((line) =>
          line === existing
            ? { ...line, quantity: stepQuantity(line.quantity, 1) }
            : line,
        );
      }

      return [
        ...current,
        {
          medicine_id: medicine.id,
          batch_id: null,
          unit_id: unitId,
          quantity: "1",
          discount_percent: "0.0000",
        },
      ];
    });
  }

  /**
   * The scanner's path.
   *
   * A barcode scanner types the code into the search field and presses
   * Enter. The till then asks the server what that code is — the old
   * page filtered a hardcoded array, so a scanned pack found nothing.
   * The medicine goes into the cart and the field is cleared, ready
   * for the next scan.
   */
  async function scan(code: string) {
    const barcode = code.trim();
    if (!barcode) return;

    setBarcodeError(null);

    try {
      const found = await lookupBarcode(barcode);

      // The barcode resolved. Now find the medicine in the catalogue so
      // the cart line carries its sale unit.
      const catalogue = await listMedicines({
        search: found.medicine_code,
        is_active: true,
        page_size: 20,
      });
      const medicine = catalogue.find((row) => row.id === found.medicine_id);

      if (!medicine) {
        setBarcodeError(t("pos.barcodeNotFound"));
        return;
      }

      addToCart(medicine);
      setQuery("");
    } catch {
      setBarcodeError(t("pos.barcodeNotFound"));
    }
  }

  function changeQuantity(key: string, delta: number) {
    setCart((current) =>
      current.flatMap((line) => {
        if (lineKey(line) !== key) return [line];

        const next = stepQuantity(line.quantity, delta);
        return next === "0" ? [] : [{ ...line, quantity: next }];
      }),
    );
  }

  /** The server's answer for one cart line, if it has one. */
  function lineFor(index: number) {
    if (cart.length === 0) return null;
    return pricedByLine.get(index) ?? null;
  }

  /** The problems the server found on one line. */
  function problemsFor(index: number): string[] {
    const line = lineFor(index);
    if (!line) return [];
    return line.problems.map(
      (problem) => t(`pos.problems.${problem.code}`) || problem.code,
    );
  }

  async function postSale() {
    if (cart.length === 0) return;

    setPosting(true);
    setSaleError(null);

    try {
      const method = tenderMethod;
      const amount = method?.is_cash ? tenderAmount || grandTotal : grandTotal;

      const key = (saleKeyRef.current ??= newIdempotencyKey());

      const response = await createSale(
        {
          customer_id: customerId || null,
          items: cart.map((line) => ({
            medicine_id: line.medicine_id,
            batch_id: line.batch_id,
            quantity: line.quantity,
            unit_id: line.unit_id,
            discount_percent: line.discount_percent,
          })),
          payments: method
            ? [
                {
                  payment_method_id: method.id,
                  amount,
                  reference_number: null,
                },
              ]
            : [],
          tender_amount: method?.is_cash ? tenderAmount || null : null,
        },
        key,
      );

      saleKeyRef.current = null;
      setSale({
        id: response.data.id,
        sale_number: response.data.sale_number,
        grand_total: response.data.grand_total,
      });
      setCart([]);
      setValidated(null);
      setTenderAmount("");
    } catch (caught) {
      setSaleError(
        caught instanceof ApiError
          ? caught
          : new ApiError(0, "unknown", t("pos.saleFailed")),
      );
    } finally {
      setPosting(false);
    }
  }

  const catalogue = medicines.data ?? [];

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_380px] 2xl:grid-cols-[minmax(0,1fr)_400px]">
      <div className="min-w-0 space-y-4">
        <Toolbar className="p-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
            <div className="min-w-0 flex-1">
              <SearchField
                placeholder={t("pos.searchPlaceholder")}
                value={query}
                onChange={setQuery}
                onKeyDown={(event) => {
                  // Enter in the search field is the scanner's signal:
                  // the code in the field is a barcode, not a word.
                  if (event.key !== "Enter") return;
                  event.preventDefault();
                  void scan(query);
                }}
                ariaLabel={t("common.search")}
              />
              <p className="mt-1.5 pl-1 text-[11px] text-faint">
                {t("pos.scannerHint")}
              </p>
              {barcodeError ? (
                <p className="mt-1.5 pl-1 text-[11px] text-negative" role="alert">
                  {barcodeError}
                </p>
              ) : null}
            </div>
          </div>
        </Toolbar>

        {medicines.loading && catalogue.length === 0 ? (
          <div className="rounded-lg border border-line bg-panel px-5 py-16 text-center text-[13px] text-faint">
            {t("common.loading")}
          </div>
        ) : medicines.error && catalogue.length === 0 ? (
          <div className="rounded-lg border border-negative/25 bg-negative/[0.04] px-5 py-16 text-center text-[13px] text-body">
            {t("common.loadingError")}
          </div>
        ) : catalogue.length === 0 ? (
          <div className="rounded-lg border border-line bg-panel px-5 py-16 text-center text-[13px] text-faint">
            {t("pos.noProducts")}
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 2xl:grid-cols-4">
            {catalogue.map((medicine) => {
              const art = artFor(medicine);
              const available = Number(medicine.total_available ?? "0");
              // The threshold is the **medicine's own** reorder level,
              // not a number typed into the browser. The server's
              // "low stock" is one definition (available <= reorder
              // level), and a till that invents a second one will show
              // a "Low" badge on something the dashboard says is fine.
              const reorderLevel = Number(medicine.reorder_level ?? "0");
              const low = available > 0 && available <= reorderLevel;
              const out = available <= 0;

              return (
                <button
                  key={medicine.id}
                  type="button"
                  onClick={() => addToCart(medicine)}
                  disabled={out}
                  className="group flex flex-col overflow-hidden rounded-lg border border-line bg-panel text-left transition-[border-color,background-color] duration-200 hover:border-line-strong hover:bg-panel-raised focus-visible:ring-2 focus-visible:ring-ring/40 focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
                >
                  <div className="relative h-[168px] w-full">
                    {out ? (
                      <span className="absolute top-2.5 left-2.5 z-10 inline-flex h-[20px] items-center rounded-sm border border-negative/40 bg-negative/15 px-2 text-[10.5px] font-semibold text-negative">
                        {t("pos.outOfStock")}
                      </span>
                    ) : low ? (
                      <span className="absolute top-2.5 left-2.5 z-10 inline-flex h-[20px] items-center rounded-sm border border-warning/40 bg-warning/15 px-2 text-[10.5px] font-semibold text-warning">
                        {t("pos.lowStock")}
                      </span>
                    ) : null}
                    <MedicineArt
                      tone={art.tone}
                      dose={doseFor(medicine)}
                      name={medicine.generic_name ?? medicine.name}
                      form={medicine.form?.name ?? ""}
                      kind={art.kind}
                    />
                  </div>

                  <div className="flex flex-1 flex-col p-3.5">
                    <h2 className="truncate text-[12.5px] font-semibold tracking-tight text-strong">
                      {medicine.name}
                    </h2>
                    <p className="mt-0.5 truncate text-[10.5px] text-faint">
                      {medicine.generic_name ?? medicine.category?.name ?? ""}
                    </p>
                    <div className="mt-auto flex items-end justify-between gap-2 pt-3">
                      <span className="text-[15px] leading-none font-semibold text-brand-strong tabular-nums">
                        {formatCurrency(medicine.default_selling_price)}
                      </span>
                      <span
                        className={cn(
                          "text-[10px] whitespace-nowrap",
                          out ? "text-negative" : low ? "text-warning" : "text-faint"
                        )}
                      >
                        {t("pos.stockLeft", { count: formatQuantity(medicine.total_available ?? "0") })}
                      </span>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      <aside className="flex flex-col overflow-hidden rounded-lg border border-[#173b2a] bg-[#173b2a] text-[#eef3e6] dark:border-[#1f5c3a] dark:bg-[linear-gradient(160deg,#123a26,#0a2517)] xl:sticky xl:top-[80px] xl:h-[calc(100dvh-104px)]">
        <div className="flex items-center gap-2.5 border-b border-white/10 px-4 py-3.5">
          <span className="grid size-8 shrink-0 place-items-center rounded-sm bg-white/10 text-signal">
            <ShoppingCart className="size-[15px]" strokeWidth={1.9} />
          </span>
          <div className="min-w-0">
            <h2 className="text-[13.5px] font-semibold tracking-tight text-[#f3f7ec]">
              {t("pos.currentOrder")}
            </h2>
            <p className="text-[10.5px] text-[#a9bca6]" aria-live="polite">
              {t("pos.cartSummary", {
                items: formatQuantity(totalQuantity),
                lines: cart.length,
              })}
            </p>
          </div>
        </div>

        <div className="border-b border-white/10 px-4 py-3">
          <label className="relative block">
            <span className="sr-only">{t("pos.selectCustomer")}</span>
            <UserRound
              className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-[#a9bca6]"
              strokeWidth={1.9}
            />
            <select
              value={customerId}
              onChange={(event) => setCustomerId(event.target.value)}
              aria-label={t("pos.selectCustomer")}
              className="h-10 w-full appearance-none rounded-md border border-white/15 bg-white/5 pr-8 pl-9 text-[12.5px] text-[#eef3e6] transition-colors hover:border-white/30 focus:border-signal/60 focus:ring-2 focus:ring-signal/15 focus:outline-none"
            >
              <option value="" className="text-foreground">
                {t("pos.walkingCustomer")}
              </option>
            {customers.data?.map((row) => (
              <option key={row.id} value={row.id} className="text-foreground">
                {row.name}
              </option>
            ))}
            </select>
            <ChevronDown
              className="pointer-events-none absolute top-1/2 right-2.5 size-3.5 -translate-y-1/2 text-[#a9bca6]"
              strokeWidth={2}
            />
          </label>

          {customer ? (
            <p className="mt-1.5 px-1 text-[10.5px] text-[#a9bca6]">
              {customer.customer_code}
            </p>
          ) : null}
        </div>

        <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto px-4">
          {cart.length === 0 ? (
            <div className="flex h-full min-h-[220px] flex-col items-center justify-center px-4 text-center">
              <span className="grid size-11 place-items-center rounded-md bg-white/[0.06] text-[#a9bca6]">
                <ShoppingCart className="size-6" strokeWidth={1.6} />
              </span>
              <p className="mt-4 text-[13px] font-medium text-[#e7ece4]">
                {t("pos.emptyCart")}
              </p>
              <p className="mt-1 max-w-[190px] text-[11.5px] leading-relaxed text-[#a9bca6]">
                {t("pos.emptyCartHint")}
              </p>
            </div>
          ) : (
            <ul>
              {cart.map((line, index) => {
                const priced = lineFor(index);
                const key = lineKey(line);
                const medicine = catalogue.find(
                  (row) => row.id === line.medicine_id,
                );
                const problems = problemsFor(index);

                return (
                  <li
                    key={key}
                    className="flex items-center gap-2.5 border-b border-white/10 py-2.5 last:border-b-0"
                  >
                    <IconTile icon={Pill} tone={artFor(medicine ?? fallbackMedicine).tone} size="sm" />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[12px] font-medium text-[#f3f7ec]">
                        {medicine?.name ?? priced?.medicine_id ?? ""}
                      </p>
                      <p className="text-[10.5px] text-[#a9bca6] tabular-nums">
                        {priced
                          ? t("pos.each", { price: formatCurrency(priced.unit_price) })
                          : ""}
                      </p>
                      {problems.length > 0 ? (
                        <p className="mt-1 text-[10.5px] text-[#ffb4a8]">
                          {problems.join(" · ")}
                        </p>
                      ) : null}
                    </div>
                    <div className="flex shrink-0 items-center rounded-md border border-white/15 bg-white/5">
                      <button
                        type="button"
                        onClick={() => changeQuantity(key, -1)}
                        className="grid size-7 place-items-center rounded-l-sm text-[#c6d4c3] transition-colors hover:bg-white/10 hover:text-white"
                        aria-label={t("pos.decreaseQuantity", {
                          name: medicine?.name ?? "",
                        })}
                      >
                        <Minus className="size-3" strokeWidth={2.2} />
                      </button>
                      <span className="w-11 text-center text-[11px] font-medium text-[#eef3e6] tabular-nums">
                        {formatQuantity(line.quantity)}
                      </span>
                      <button
                        type="button"
                        onClick={() => changeQuantity(key, 1)}
                        className="grid size-7 place-items-center rounded-r-sm text-[#c6d4c3] transition-colors hover:bg-white/10 hover:text-white"
                        aria-label={t("pos.increaseQuantity", {
                          name: medicine?.name ?? "",
                        })}
                      >
                        <Plus className="size-3" strokeWidth={2.2} />
                      </button>
                    </div>
                    <span className="w-[64px] shrink-0 text-right text-[11.5px] font-semibold text-[#f3f7ec] tabular-nums">
                      {priced
                        ? formatCurrency(priced.line_total_cents / 100)
                        : "—"}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="mt-auto border-t border-white/10 p-4">
          <dl className="space-y-1.5">
            <div className="flex items-center justify-between text-[12px]">
              <dt className="text-[#a9bca6]">{t("common.subtotal")}</dt>
              <dd className="font-medium text-[#e7ece4] tabular-nums">
                {formatCurrency(totals?.subtotal ?? "0.00")}
              </dd>
            </div>

            {/* The group discount is **shown**, because it is the visible
                proof that the customer was resolved and the server
                applied their group's rate. */}
            {Number(lineDiscountTotal) > 0 ? (
              <div className="flex items-center justify-between text-[12px]">
                <dt className="text-[#a9bca6]">{t("pos.groupDiscount")}</dt>
                <dd className="font-medium text-[#9fd8b4] tabular-nums">
                  −{formatCurrency(lineDiscountTotal)}
                </dd>
              </div>
            ) : null}

            <div className="flex items-center justify-between text-[12px]">
              <dt className="text-[#a9bca6]">{t("pos.taxLine")}</dt>
              <dd className="font-medium text-[#e7ece4] tabular-nums">
                {formatCurrency(taxTotal)}
              </dd>
            </div>

            <div className="mt-2.5 flex items-center justify-between border-t border-white/10 pt-2.5">
              <dt className="text-[14.5px] font-semibold text-[#f3f7ec]">
                {t("common.total")}
              </dt>
              <dd className="text-[18px] leading-none font-semibold text-signal tabular-nums">
                {formatCurrency(grandTotal)}
              </dd>
            </div>
          </dl>

          {/* The tender. The old page had two buttons that both cleared
              the cart; this one takes the money. */}
          <div className="mt-3.5 space-y-2">
            <label className="relative block">
              <span className="sr-only">{t("pos.tender")}</span>
              <select
                value={tenderMethodId}
                onChange={(event) => setChosenTenderId(event.target.value)}
                aria-label={t("pos.tender")}
                className="h-9 w-full appearance-none rounded-md border border-white/15 bg-white/5 pr-8 pl-3 text-[12px] text-[#eef3e6] transition-colors hover:border-white/30 focus:border-signal/60 focus:outline-none"
              >
                {paymentMethods.data?.map((method) => (
                  <option key={method.id} value={method.id} className="text-foreground">
                    {method.name}
                  </option>
                ))}
              </select>
              <ChevronDown
                className="pointer-events-none absolute top-1/2 right-2.5 size-3.5 -translate-y-1/2 text-[#a9bca6]"
                strokeWidth={2}
              />
            </label>

            {tenderMethod?.is_cash ? (
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  inputMode="decimal"
                  value={tenderAmount}
                  onChange={(event) => setTenderAmount(event.target.value)}
                  placeholder={t("pos.cashTendered")}
                  aria-label={t("pos.cashTendered")}
                  className="h-9 min-w-0 flex-1 rounded-md border border-white/15 bg-white/5 px-3 text-[12px] text-[#eef3e6] placeholder:text-[#7e9079] focus:border-signal/60 focus:outline-none"
                />
                {Number(changeDue) > 0 ? (
                  <span className="shrink-0 text-[11px] text-[#9fd8b4] tabular-nums">
                    {t("pos.changeDue")} {formatCurrency(changeDue)}
                  </span>
                ) : null}
              </div>
            ) : null}
          </div>

          {saleError ? (
            <p className="mt-2.5 text-[11.5px] text-[#ffb4a8]" role="alert">
              {t("pos.saleFailed")}
            </p>
          ) : null}

          <div className="mt-3 grid grid-cols-2 gap-2">
            <ActionButton
              variant="secondary"
              className="border-white/15 bg-white/5 text-[#eef3e6] hover:border-white/25 hover:bg-white/10 hover:text-white"
              onClick={() => {
                setCart([]);
                setValidated(null);
                setSaleError(null);
              }}
              disabled={cart.length === 0 || posting}
            >
              <ReceiptText className="size-4" strokeWidth={1.9} />
              {t("pos.newSale")}
            </ActionButton>
            <ActionButton
              variant="primary"
              className="border-signal bg-signal text-[#173b2a] hover:bg-signal/90"
              onClick={() => void postSale()}
              disabled={cart.length === 0 || posting || !tenderMethod}
            >
              <CreditCard className="size-4" strokeWidth={1.9} />
              {posting ? t("pos.posting") : t("pos.pay", { amount: formatCurrency(grandTotal) })}
            </ActionButton>
          </div>
        </div>
      </aside>

      {sale ? (
        <SaleComplete
          sale={sale}
          autoPrint={autoPrint}
          onClose={() => setSale(null)}
        />
      ) : null}
    </div>
  );
}

/** A stand-in used to pick the artwork's tone for a line whose medicine
 * is no longer in the catalogue. */
const fallbackMedicine: Medicine = {
  id: "",
  medicine_code: "",
  name: "",
  generic_name: null,
  strength: null,
  form: null,
  brand: null,
  category: null,
  base_unit: null,
  sale_unit: null,
  pack_size: "1",
  requires_prescription: false,
  is_controlled: false,
  is_narcotic: false,
  default_selling_price: "0.00",
  default_mrp: "0.00",
  reorder_level: "0",
  is_active: true,
  total_available: null,
};

/** The panel shown once the sale is posted. */
function SaleComplete({
  sale,
  autoPrint = false,
  onClose,
}: {
  sale: { id: string; sale_number: string; grand_total: string };
  /**
   * Whether the receipt opens and prints by itself.
   *
   * When the shop has asked for automatic printing, the receipt is
   * already on its way out by the time the cashier looks up — the
   * panel is still shown, because the cashier needs the invoice
   * number, but the paper is not waiting on a button.
   */
  autoPrint?: boolean;
  onClose: () => void;
}) {
  const { t } = useMessages();
  const [printing, setPrinting] = useState(autoPrint);

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4">
      <div className="w-full max-w-sm rounded-lg border border-line bg-panel p-5 shadow-xl">
        <h2 className="font-display text-[19px] font-medium text-foreground">
          {t("pos.saleComplete")}
        </h2>
        <dl className="mt-3 space-y-1.5">
          <div className="flex items-center justify-between text-[12.5px]">
            <dt className="text-muted-foreground">{t("pos.receiptNumber")}</dt>
            <dd className="font-semibold text-strong">{sale.sale_number}</dd>
          </div>
          <div className="flex items-center justify-between text-[12.5px]">
            <dt className="text-muted-foreground">{t("common.grandTotal")}</dt>
            <dd className="font-semibold text-strong tabular-nums">
              {formatCurrency(sale.grand_total)}
            </dd>
          </div>
        </dl>
        <div className="mt-4 flex gap-2">
          {/* The button opens the receipt, which is fetched from the
              server. The receipt is not assembled from the cart — the
              cart is what the cashier intended to sell, and the
              receipt is what the customer was charged. */}
          <ActionButton
            variant="outline"
            onClick={() => setPrinting(true)}
            className="flex-1"
          >
            <Printer className="size-4" strokeWidth={1.9} />
            {t("pos.printReceipt")}
          </ActionButton>
          <ActionButton variant="primary" onClick={onClose} className="flex-1">
            {t("common.confirm")}
          </ActionButton>
        </div>
      </div>

      {printing ? (
        <ReceiptPrintDialog
          saleId={sale.id}
          autoPrint={autoPrint}
          onClose={() => {
            setPrinting(false);
            onClose();
          }}
        />
      ) : null}
    </div>
  );
}
