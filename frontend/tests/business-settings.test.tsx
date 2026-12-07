/**
 * The business settings screen and the version banner (Phase 8).
 *
 * The screen replaced a form whose fields were all hardcoded — a
 * default reorder level, a default tax rate, a footer typed into the
 * markup. Those numbers were never sent anywhere, so the screen told
 * the operator one thing and the receipt another.
 *
 * What is worth proving:
 *
 * - The form shows **the server's values**, not the screen's own.
 * - Only the **changed** fields are sent. The whole row is rewritten
 *   on a save, so sending everything would wipe the fields this form
 *   does not show.
 * - The save bar is **not there** until there is something to save.
 * - A failed save says so, and does not claim to have saved.
 * - The version banner is **loud** when the database and the code
 *   disagree, and **silent** when the caller may not read the version.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import type {
  BusinessSettings,
  BusinessSettingsUpdate,
} from "@/lib/api/settings";
import type { SystemVersion } from "@/lib/api/system";

function settings(overrides: Partial<BusinessSettings> = {}): BusinessSettings {
  return {
    business_name: "BunotiQ Pharmacy",
    business_type: "retail",
    currency_code: "BDT",
    currency_symbol: "৳",
    timezone: "Asia/Dhaka",
    locale: "en-IN",
    invoice_prefix: "INV",
    invoice_number_format: "{YYYY}-{MM}-{DD}-{SEQ}",
    fiscal_year_start_month: 1,
    rounding_rule: "nearest",
    rounding_amount: "1",
    default_credit_limit: "0",
    allow_negative_stock: false,
    receipt_footer: "Thank you for choosing BunotiQ Pharmacy.",
    receipt_terms: "Goods once sold are not returnable.",
    paper_size: "thermal-80",
    receipt_show_logo: false,
    receipt_show_tax_breakdown: true,
    receipt_show_discount_lines: true,
    receipt_show_signature: false,
    receipt_auto_print: false,
    low_stock_alert_enabled: true,
    expiry_alert_days: 30,
    updated_at: "2026-12-07T09:00:00Z",
    ...overrides,
  };
}

/** The settings the server holds. */
let current = settings();

/** The changes the screen sent, recorded. */
let sent: BusinessSettingsUpdate[] = [];

/** Whether the save should fail. */
let saveFails = false;

/** The version the server reports. */
let version: SystemVersion | null = null;

/** Whether the version endpoint should fail (no permission). */
let versionFails = false;

beforeEach(() => {
  current = settings();
  sent = [];
  saveFails = false;
  version = {
    app_version: "1.0.0",
    schema_version: "0011_audit_integrity_chain",
    expected_schema_version: "0011_audit_integrity_chain",
    schema_matches: true,
    detail: "",
  };
  versionFails = false;
});

afterEach(() => {
  cleanup();
  vi.doUnmock("@/lib/api/settings");
  vi.doUnmock("@/lib/api/system");
  vi.restoreAllMocks();
});

async function stubApi() {
  vi.doMock("@/lib/api/settings", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/settings")>(
      "@/lib/api/settings"
    );
    return {
      ...actual,
      fetchBusinessSettings: vi.fn(async () => current),
      saveBusinessSettings: vi.fn(async (changes: BusinessSettingsUpdate) => {
        if (saveFails) throw new Error("The settings could not be saved.");
        sent.push(changes);
        current = { ...current, ...changes };
        return current;
      }),
    };
  });

  vi.doMock("@/lib/api/system", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/system")>(
      "@/lib/api/system"
    );
    return {
      ...actual,
      fetchSystemVersion: vi.fn(async () => {
        if (versionFails) throw new Error("permission.denied");
        if (!version) throw new Error("no version");
        return version;
      }),
    };
  });
}

async function renderForm() {
  const { BusinessSettingsForm } = await import(
    "@/components/settings/business-settings-form"
  );
  const { BusinessSettingsProvider } = await import(
    "@/components/settings/business-settings-provider"
  );
  render(
    <BusinessSettingsProvider>
      <BusinessSettingsForm />
    </BusinessSettingsProvider>,
  );
}

describe("the business settings screen", () => {
  it("shows the settings the server holds, not values typed into the screen", async () => {
    await stubApi();
    await renderForm();

    await waitFor(() => {
      expect(screen.getByLabelText(/business name/i)).toBeTruthy();
    });

    const name = screen.getByLabelText(/business name/i) as HTMLInputElement;
    expect(name.value).toBe("BunotiQ Pharmacy");

    const prefix = screen.getByLabelText(/invoice prefix/i) as HTMLInputElement;
    expect(prefix.value).toBe("INV");

    const footer = screen.getByLabelText(/receipt footer/i) as HTMLTextAreaElement;
    expect(footer.value).toBe("Thank you for choosing BunotiQ Pharmacy.");

    // The old screen had a default tax rate of 10 and a default
    // reorder level of 10. Neither is a field here, and neither is a
    // value the form sends.
    expect(screen.queryByLabelText(/tax rate/i)).toBeNull();
    expect(screen.queryByLabelText(/reorder level/i)).toBeNull();
  });

  it("sends only the fields that were changed", async () => {
    await stubApi();
    await renderForm();

    await waitFor(() => {
      expect(screen.getByLabelText(/business name/i)).toBeTruthy();
    });

    fireEvent.change(screen.getByLabelText(/business name/i), {
      target: { value: "BunotiQ Pharmacy — Banani" },
    });

    fireEvent.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(sent).toHaveLength(1);
    });

    // One field changed, so one field is sent. Sending the whole row
    // would overwrite the fields this form does not show.
    expect(sent[0]).toEqual({
      business_name: "BunotiQ Pharmacy — Banani",
    });
  });

  it("does not offer a save until there is something to save", async () => {
    await stubApi();
    await renderForm();

    await waitFor(() => {
      expect(screen.getByLabelText(/business name/i)).toBeTruthy();
    });

    const save = screen.getByRole("button", { name: /save changes/i });
    expect(save).toHaveProperty("disabled", true);

    fireEvent.change(screen.getByLabelText(/business name/i), {
      target: { value: "Something else" },
    });
    expect(save).toHaveProperty("disabled", false);
  });

  it("says the save failed, and does not claim it saved", async () => {
    await stubApi();
    saveFails = true;
    await renderForm();

    await waitFor(() => {
      expect(screen.getByLabelText(/business name/i)).toBeTruthy();
    });

    fireEvent.change(screen.getByLabelText(/business name/i), {
      target: { value: "BunotiQ Pharmacy — Banani" },
    });
    fireEvent.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(
        screen.getByText("The settings could not be saved."),
      ).toBeTruthy();
    });

    expect(screen.queryByText("Saved")).toBeNull();
    expect(sent).toHaveLength(0);
  });

  it("confirms a save and clears the pending edits", async () => {
    await stubApi();
    await renderForm();

    await waitFor(() => {
      expect(screen.getByLabelText(/business name/i)).toBeTruthy();
    });

    fireEvent.change(screen.getByLabelText(/business name/i), {
      target: { value: "BunotiQ Pharmacy — Banani" },
    });
    fireEvent.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(screen.getByText("Saved")).toBeTruthy();
    });

    // The save bar goes away again, because there is nothing left to
    // save.
    const save = screen.getByRole("button", { name: /save changes/i });
    expect(save).toHaveProperty("disabled", true);
  });

  it("throws the edits away when they are discarded", async () => {
    await stubApi();
    await renderForm();

    await waitFor(() => {
      expect(screen.getByLabelText(/business name/i)).toBeTruthy();
    });

    const name = screen.getByLabelText(/business name/i) as HTMLInputElement;
    fireEvent.change(name, { target: { value: "Something else" } });
    expect(name.value).toBe("Something else");

    fireEvent.click(screen.getByRole("button", { name: /discard/i }));

    await waitFor(() => {
      expect((screen.getByLabelText(/business name/i) as HTMLInputElement).value)
        .toBe("BunotiQ Pharmacy");
    });
  });
});

describe("the version banner", () => {
  it("says so plainly when the installation is up to date", async () => {
    await stubApi();
    await renderForm();

    await waitFor(() => {
      expect(screen.getByText("This installation is up to date")).toBeTruthy();
    });

    expect(screen.getByText("1.0.0")).toBeTruthy();
    expect(screen.getByText("0011_audit_integrity_chain")).toBeTruthy();
  });

  it("is loud, and says which way round the versions are wrong", async () => {
    await stubApi();
    version = {
      app_version: "1.0.0",
      schema_version: "0010_audit_hash_chain",
      expected_schema_version: "0011_audit_integrity_chain",
      schema_matches: false,
      detail:
        "The database is behind the application. Run the migrations to bring it forward.",
    };
    await renderForm();

    await waitFor(() => {
      expect(
        screen.getByText("The database and this application do not match"),
      ).toBeTruthy();
    });

    // The detail says which way round it is wrong, so the operator
    // knows whether to migrate forward or roll back.
    expect(
      screen.getByText(/the database is behind the application/i),
    ).toBeTruthy();

    // And the up-to-date wording is gone.
    expect(screen.queryByText("This installation is up to date")).toBeNull();
  });

  it("shows nothing at all when the caller may not read the version", async () => {
    await stubApi();
    versionFails = true;
    await renderForm();

    await waitFor(() => {
      expect(screen.getByLabelText(/business name/i)).toBeTruthy();
    });

    // The permission is missing, not the installation. Nothing is
    // shown — and, crucially, nothing is claimed to be wrong.
    expect(
      screen.queryByText("This installation is up to date"),
    ).toBeNull();
    expect(
      screen.queryByText("The database and this application do not match"),
    ).toBeNull();
  });
});
