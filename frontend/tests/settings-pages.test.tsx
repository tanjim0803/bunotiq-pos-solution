/**
 * The settings screens that had invented data on them.
 *
 * Four of the ten settings screens were entirely decorative. Their
 * values were literals in the markup or rows in a local `useState`
 * array, and **none** of them came from the server:
 *
 * - **Tax** held four invented rules at 10%, 5%, 0% and 10%, and a
 *   "Default Tax Rate (%)" field holding `10` — a rate the server never
 *   chose and DEC-7 explicitly leaves provisional. Its "Add rule" button
 *   pushed a row onto local state and its pencil button did nothing.
 * - **Security** typed in a minimum password length of 8, a session
 *   timeout of 30 minutes and 5 login attempts, and asserted three
 *   policy toggles. The policy is the **server's** — it lives in
 *   `app/core/passwords.py` — and there was no endpoint that read it.
 *   Its "Change Password" section had three typeable fields and **no
 *   button**, so it could not change a password.
 * - **Notifications** held five invented preferences with email and
 *   push toggles that persisted nowhere and had no save button. It
 *   reads the **server's** preferences now — the
 *   `staff_members.notification_preferences` column, through
 *   `GET`/`PATCH /notifications/preferences` — and sends back only the
 *   keys that changed.
 * - **Payment** held five invented tenders, and typed in "National
 *   Bank", `**** 4507` and a routing number of **`021000021`** — a
 *   real **United States** routing number, on a pharmacy's screen in
 *   Dhaka. It now reads the shop's real tenders from the server,
 *   **switches** them through `PATCH /payment-methods/{id}`, and
 *   carries the shop's own bank accounts.
 * - **Appearance** offered colour pickers that could not be read
 *   back, and a theme selector that changed a border and was gone on
 *   the next visit. It now shows the **server's** palette override
 *   from `GET /settings/appearance` and applies it to the document.
 * - **Pharmacy** typed in "Dr. James Taylor", a New York licence
 *   number and a tax ID, and saved none of it.
 *
 * What is worth proving:
 *
 * - Each screen that still has a gap says **which endpoint is missing**,
 *   by name.
 * - None of the invented values is on screen any more.
 * - The **tax** screen reads the shop's real rules from
 *   `GET /tax-rules`, shows the rate as a **percentage**, and sends the
 *   server's own ratio back unchanged.
 * - The **payment** screen reads the shop's real tenders from
 *   `GET /payment-methods`, **switches them** through
 *   `PATCH /payment-methods/{id}`, and shows the shop's own bank
 *   accounts from `GET /settings/bank-accounts`.
 * - The **pharmacy** screen reads the shop's real profile from
 *   `GET /settings/pharmacy`, and sends back **only** the fields that
 *   were changed — the row is a receipt's header.
 * - The **security** screen shows the policy the server actually
 *   enforces, from `GET /settings/security`, offers **no switch** for
 *   it, and its password change still **posts** to the server.
 * - The **appearance** screen's theme choice **reaches** the document,
 *   so it is not a highlight that changes nothing, and the palette it
 *   shows is the **server's** override from `GET /settings/appearance`.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import type { PaymentMethod } from "@/lib/api/sales";
import type { TaxRule, TaxRuleCreate, TaxRuleUpdate } from "@/lib/api/tax-rules";
import type {
  PharmacyProfile,
  PharmacyProfileUpdate,
} from "@/lib/api/pharmacy";
import type { SecurityPolicy } from "@/lib/api/security";
import type { BankAccount } from "@/lib/api/settings";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/settings/tax",
}));

/** The tenders the server holds. */
let methods: PaymentMethod[] = [];

/** The tender switches the screen sent, recorded. */
let toggledTenders: { id: string; is_active: boolean }[] = [];

/** The password changes the screen sent, recorded. */
let passwords: { current_password: string; new_password: string }[] = [];

beforeEach(() => {
  methods = [
    {
      id: "m1",
      code: "cash",
      name: "Cash",
      is_cash: true,
      is_credit: false,
      requires_reference: false,
      is_online: false,
      sort_order: 1,
      is_active: true,
    },
    {
      id: "m2",
      code: "card",
      name: "Card",
      is_cash: false,
      is_credit: false,
      requires_reference: false,
      is_online: false,
      sort_order: 2,
      is_active: true,
    },
    {
      id: "m3",
      code: "store_credit",
      name: "Store Credit",
      is_cash: false,
      is_credit: true,
      requires_reference: false,
      is_online: false,
      sort_order: 3,
      is_active: true,
    },
  ];

  toggledTenders = [];
  passwords = [];
});

beforeEach(() => {
  // The screens import their API module at load time, so the module
  // registry has to be reset for each test — otherwise the second
  // test in a block gets the *first* test's stub.
  vi.resetModules();
});

afterEach(() => {
  cleanup();
  vi.doUnmock("@/lib/api/sales");
  vi.doUnmock("@/lib/api/auth");
  vi.doUnmock("@/lib/api/pharmacy");
  vi.doUnmock("@/lib/api/security");
  vi.restoreAllMocks();
  localStorage.clear();
  document.documentElement.classList.remove("dark");
});

async function stubApi() {
  vi.doMock("@/lib/api/sales", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/sales")>(
      "@/lib/api/sales"
    );
    return {
      ...actual,
      listPaymentMethods: vi.fn(async () => methods),
      setPaymentMethodActive: vi.fn(
        async (id: string, isActive: boolean) => {
          toggledTenders.push({ id, is_active: isActive });
          const method = methods.find((m) => m.id === id)!;
          methods = methods.map((m) =>
            m.id === id ? { ...m, is_active: isActive } : m,
          );
          return { data: method };
        },
      ),
    };
  });

  vi.doMock("@/lib/api/auth", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/auth")>(
      "@/lib/api/auth"
    );
    return {
      ...actual,
      changePassword: vi.fn(
        async (body: { current_password: string; new_password: string }) => {
          passwords.push(body);
          return { message: "The password has been changed." };
        },
      ),
    };
  });
}

/** The bank accounts the server holds. */
let accounts: BankAccount[] = [];

/** The bank account changes the screen sent, recorded. */
let savedAccounts: { id: string | null; body: unknown }[] = [];

beforeEach(() => {
  accounts = [
    {
      id: "b1",
      bank_name: "Dutch-Bangla Bank",
      account_name: "BunotiQ Pharmacy",
      account_number: "001234567890",
      routing_number: "1002751234",
      branch: "Dhanmondi",
      is_default: true,
      is_active: true,
      deleted_at: null,
      created_at: "2026-12-08T00:00:00Z",
      updated_at: "2026-12-08T00:00:00Z",
    },
  ];

  savedAccounts = [];
});

async function stubSettingsApi() {
  vi.doMock("@/lib/api/settings", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/settings")>(
      "@/lib/api/settings"
    );
    return {
      ...actual,
      fetchBankAccounts: vi.fn(async () => accounts),
      createBankAccount: vi.fn(async (body: unknown) => {
        savedAccounts.push({ id: null, body });
        return { ...accounts[0], ...(body as object), id: "b2" };
      }),
      updateBankAccount: vi.fn(async (id: string, body: unknown) => {
        savedAccounts.push({ id, body });
        return { ...accounts.find((a) => a.id === id)!, ...(body as object) };
      }),
      deleteBankAccount: vi.fn(async (id: string) => {
        savedAccounts.push({ id, body: "deleted" });
      }),
      fetchAppearance: vi.fn(async () => ({
        palette: { "--brand": "#173b2a" },
        updated_at: "2026-12-08T00:00:00Z",
      })),
      saveAppearance: vi.fn(async (palette: Record<string, string>) => ({
        palette,
        updated_at: "2026-12-08T00:00:00Z",
      })),
    };
  });
}

/**
 * Render a page inside the message provider.
 *
 * **The provider is imported dynamically**, for the same reason the
 * page is: `vi.resetModules()` clears the registry between tests, so a
 * statically-imported `MessageProvider` would be a *different* module
 * instance from the one the page's `useMessages()` hook reads — and
 * the two would not share a context.
 */
async function renderPage(Page: React.ComponentType) {
  const { MessageProvider: Provider } = await import(
    "@/components/offline/message-provider"
  );

  return render(
    <Provider>
      <Page />
    </Provider>,
  );
}

/** The tax rules the server holds. */
let rules: TaxRule[] = [];

/** The tax rules the screen created, recorded. */
let createdRules: TaxRuleCreate[] = [];

beforeEach(() => {
  rules = [
    {
      id: "t1",
      code: "VAT-15",
      name: "VAT 15%",
      rate: "0.1500",
      tax_type: "sales",
      tax_included_in_price: false,
      applies_to_medicine_category_id: null,
      is_default: true,
      is_active: true,
      effective_from: null,
      effective_to: null,
      created_by: null,
      created_at: "2026-12-08T00:00:00Z",
      updated_at: "2026-12-08T00:00:00Z",
    },
  ];

  createdRules = [];
});

async function stubTaxApi(stubbed: TaxRule[] | null = null) {
  if (stubbed) rules = stubbed;

  vi.doMock("@/lib/api/tax-rules", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/tax-rules")>(
      "@/lib/api/tax-rules"
    );
    return {
      ...actual,
      listTaxRules: vi.fn(async () => rules),
      createTaxRule: vi.fn(async (body: TaxRuleCreate) => {
        createdRules.push(body);
        return { ...rules[0], ...body, id: "t2" };
      }),
      updateTaxRule: vi.fn(async (id: string, changes: TaxRuleUpdate) => ({
        ...rules.find((r) => r.id === id)!,
        ...changes,
      })),
    };
  });
}

/** The pharmacy profile the server holds. */
const profile: PharmacyProfile = {
  id: "p1",
  pharmacy_name: "BunotiQ Pharmacy",
  trade_name: null,
  address_line1: null,
  address_line2: null,
  area: null,
  city: null,
  postal_code: null,
  country_code: "BD",
  phone: null,
  email: null,
  license_number: "LIC-DHK-00123",
  logo_url: null,
  owner_name: null,
  owner_signature_url: null,
  created_at: "2026-12-08T00:00:00Z",
  updated_at: "2026-12-08T00:00:00Z",
};

/** The profile changes the screen saved, recorded. */
let savedProfiles: PharmacyProfileUpdate[] = [];

async function stubPharmacyApi() {
  savedProfiles = [];

  vi.doMock("@/lib/api/pharmacy", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/pharmacy")>(
      "@/lib/api/pharmacy"
    );
    return {
      ...actual,
      fetchPharmacyProfile: vi.fn(async () => profile),
      savePharmacyProfile: vi.fn(async (changes: PharmacyProfileUpdate) => {
        savedProfiles.push(changes);
        return { ...profile, ...changes };
      }),
    };
  });
}

/** The security policy the server enforces. */
const policy: SecurityPolicy = {
  password_min_length: 12,
  password_require_uppercase: true,
  password_require_digit: true,
  password_require_special: false,
  password_reset_ttl_minutes: 30,
  login_max_attempts: 4,
  login_lockout_minutes: 15,
  session_idle_timeout_minutes: 45,
  session_absolute_timeout_minutes: 720,
};

async function stubSecurityApi() {
  vi.doMock("@/lib/api/security", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/security")>(
      "@/lib/api/security"
    );
    return {
      ...actual,
      fetchSecurityPolicy: vi.fn(async () => policy),
    };
  });
}

/** The preferences the server holds. */
let preferences: Record<string, boolean> = {};

/** The preference changes the screen sent, recorded. */
let savedPreferences: Record<string, boolean>[] = [];

async function stubNotificationsApi() {
  savedPreferences = [];

  vi.doMock("@/lib/api/notifications", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/notifications")>(
      "@/lib/api/notifications"
    );
    return {
      ...actual,
      getNotificationPreferences: vi.fn(async () => ({ preferences })),
      updateNotificationPreferences: vi.fn(
        async (changes: Record<string, boolean>) => {
          savedPreferences.push(changes);
          preferences = { ...preferences, ...changes };
          return { preferences };
        },
      ),
    };
  });
}

describe("the tax settings screen", () => {
  it("shows the rules the server holds", async () => {
    await stubTaxApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/tax/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("VAT 15%")).toBeTruthy();
    });

    expect(screen.getByText("VAT-15")).toBeTruthy();
  });

  it("does not show the four invented tax rules", async () => {
    await stubTaxApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/tax/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("VAT 15%")).toBeTruthy();
    });

    expect(screen.queryByText("Standard Sales Tax")).toBeNull();
    expect(screen.queryByText("Reduced Tax (Essentials)")).toBeNull();
    expect(screen.queryByText("Tax Exempt")).toBeNull();
    expect(screen.queryByText("Purchase Tax")).toBeNull();
  });

  it("shows the rate as a percentage, not as a ratio", async () => {
    await stubTaxApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/tax/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("VAT 15%")).toBeTruthy();
    });

    // The server holds `"0.1500"`; the screen says 15%.
    expect(screen.getByTestId("tax-rule-rate").textContent).toBe("15%");
    expect(screen.queryByText(/0\.1500/)).toBeNull();
  });

  it("says so when the shop has configured no rule at all", async () => {
    await stubTaxApi([]);
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/tax/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText(/No tax rules yet/i)).toBeTruthy();
    });
  });

  it("does not offer a tax rate the server never chose", async () => {
    await stubTaxApi([]);
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/tax/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText(/No tax rules yet/i)).toBeTruthy();
    });

    // The old screen's "Default Tax Rate (%)" held 10 — a number DEC-7
    // explicitly leaves provisional until the pilot pharmacy sets it.
    // The rate field appears only once somebody opens the create form.
    expect(screen.queryByLabelText(/rate/i)).toBeNull();
  });

  it("sends the server the ratio, not the percentage the operator typed", async () => {
    await stubTaxApi([]);
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/tax/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText(/No tax rules yet/i)).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /add a rule/i }));

    fireEvent.change(screen.getByLabelText("Code"), {
      target: { value: "VAT-20" },
    });
    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "VAT 20%" },
    });
    fireEvent.change(screen.getByLabelText("Rate (%)"), {
      target: { value: "20" },
    });

    fireEvent.click(
      screen.getByRole("button", { name: /create the rule/i }),
    );

    await waitFor(() => {
      expect(createdRules.length).toBe(1);
    });

    // The operator typed 20%; the server holds a ratio.
    expect(createdRules[0].rate).toBe("0.2000");
    expect(createdRules[0].code).toBe("VAT-20");
  });
});

describe("the pharmacy profile screen", () => {
  it("shows the profile the server holds", async () => {
    await stubPharmacyApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/pharmacy/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByLabelText("Pharmacy name")).toBeTruthy();
    });

    expect(
      (screen.getByLabelText("Pharmacy name") as HTMLInputElement).value,
    ).toBe("BunotiQ Pharmacy");
    expect(
      (screen.getByLabelText("Licence number") as HTMLInputElement).value,
    ).toBe("LIC-DHK-00123");
  });

  it("does not show a New York licence for a pharmacy in Dhaka", async () => {
    await stubPharmacyApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/pharmacy/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByLabelText("Pharmacy name")).toBeTruthy();
    });

    expect(screen.queryByText("PH-2024-NYC-00123")).toBeNull();
    expect(screen.queryByText("REG-NY-2024-0456")).toBeNull();
    expect(screen.queryByText("12-3456789")).toBeNull();
    expect(screen.queryByText("Dr. James Taylor")).toBeNull();
  });

  it("does not report the endpoint as missing", async () => {
    await stubPharmacyApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/pharmacy/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByLabelText("Pharmacy name")).toBeTruthy();
    });

    expect(screen.queryByText(/not available in this build/i)).toBeNull();
  });

  it("sends only the fields that were changed", async () => {
    await stubPharmacyApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/pharmacy/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByLabelText("Pharmacy name")).toBeTruthy();
    });

    fireEvent.change(screen.getByLabelText("Phone"), {
      target: { value: "+8801000000000" },
    });

    fireEvent.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(savedProfiles.length).toBe(1);
    });

    // The phone, and **only** the phone. The row is a receipt's header,
    // so a save that sent everything would wipe the fields the form
    // does not show.
    expect(savedProfiles[0]).toEqual({ phone: "+8801000000000" });
  });

  it("never offers a field for the owner's national ID", async () => {
    await stubPharmacyApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/pharmacy/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByLabelText("Pharmacy name")).toBeTruthy();
    });

    expect(screen.queryByLabelText(/national id/i)).toBeNull();
    expect(screen.queryByLabelText(/nid/i)).toBeNull();
  });
});

describe("the payment settings screen", () => {
  it("shows the tenders the server holds", async () => {
    await stubApi();
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/payment/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Cash")).toBeTruthy();
    });

    expect(screen.getByText("Store Credit")).toBeTruthy();
  });

  it("does not show a tender the shop never configured", async () => {
    await stubApi();
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/payment/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Cash")).toBeTruthy();
    });

    // The old screen's invented tenders.
    expect(screen.queryByText("Card (Visa/Mastercard)")).toBeNull();
    expect(screen.queryByText("Mobile Payments")).toBeNull();
    expect(screen.queryByText("Bank Transfer")).toBeNull();
  });

  it("does not show the bank details the old screen typed in", async () => {
    await stubApi();
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/payment/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Cash")).toBeTruthy();
    });

    expect(screen.queryByText("National Bank")).toBeNull();
    expect(screen.queryByText("**** 4507")).toBeNull();
    // A real United States routing number, on a Dhaka pharmacy's screen.
    expect(screen.queryByText("021000021")).toBeNull();
  });

  it("offers a switch for each tender, because the server can change them", async () => {
    await stubApi();
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/payment/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Cash")).toBeTruthy();
    });

    // The server has `PATCH /payment-methods/{id}`, so a switch here
    // changes something real.
    expect(screen.getAllByRole("switch")).toHaveLength(3);
  });

  it("sends the tender switch to the server", async () => {
    await stubApi();
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/payment/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Cash")).toBeTruthy();
    });

    // The second tender is the card. Switching it off is a change to
    // the shop's configuration, and it goes to the server.
    const switches = screen.getAllByRole("switch");
    fireEvent.click(switches[1]);

    await waitFor(() => {
      expect(toggledTenders.length).toBe(1);
    });

    expect(toggledTenders[0]).toEqual({ id: "m2", is_active: false });
  });

  it("shows the shop's own bank accounts", async () => {
    await stubApi();
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/payment/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Dutch-Bangla Bank")).toBeTruthy();
    });

    // The account number is shown whole, so the owner can check it
    // against the bank's own paper.
    expect(screen.getByText("001234567890")).toBeTruthy();
  });

  it("does not report the bank-account endpoint as missing", async () => {
    await stubApi();
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/payment/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Dutch-Bangla Bank")).toBeTruthy();
    });

    expect(screen.queryByText(/not available in this build/i)).toBeNull();
  });

  it("says so when the shop has entered no bank account at all", async () => {
    accounts = [];
    await stubApi();
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/payment/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(
        screen.getByText(/has not entered its banking details yet/i),
      ).toBeTruthy();
    });
  });
});

describe("the security settings screen", () => {
  it("checks the two new passwords match before asking the server", async () => {
    await stubApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/security/page"
    );
    await renderPage(Page);

    fireEvent.change(screen.getByLabelText("Current password"), {
      target: { value: "old-password" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "new-password" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "different-password" },
    });

    await waitFor(() => {
      expect(
        screen.getByText("The two new passwords do not match."),
      ).toBeTruthy();
    });

    expect(passwords.length).toBe(0);
  });

  it("sends the password change to the server when they match", async () => {
    await stubApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/security/page"
    );
    await renderPage(Page);

    fireEvent.change(screen.getByLabelText("Current password"), {
      target: { value: "old-password" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "new-password" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "new-password" },
    });

    fireEvent.click(screen.getByRole("button", { name: /change password/i }));

    await waitFor(() => {
      expect(passwords.length).toBe(1);
    });

    expect(passwords[0]).toEqual({
      current_password: "old-password",
      new_password: "new-password",
    });
  });

  it("shows the policy the server enforces, not the old screen's guesses", async () => {
    await stubApi();
    await stubSecurityApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/security/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Minimum password length")).toBeTruthy();
    });

    // The server's own figures. The old screen typed in 8, 30 and 5 —
    // guesses that happened to be near the truth, which is the most
    // dangerous kind of wrong, because they looked like configuration.
    expect(screen.getByText("Minimum password length").parentElement?.textContent)
      .toContain("12");
    expect(
      screen
        .getByText("Failed sign-in attempts before a lockout")
        .parentElement?.textContent,
    ).toContain("4");
    expect(
      screen
        .getByText("A session ends after this much inactivity")
        .parentElement?.textContent,
    ).toContain("45 minutes");
  });

  it("does not report the endpoint as missing", async () => {
    await stubApi();
    await stubSecurityApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/security/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Minimum password length")).toBeTruthy();
    });

    expect(screen.queryByText(/not available in this build/i)).toBeNull();
  });

  it("offers no switch for a rule the server does not let a client change", async () => {
    await stubApi();
    await stubSecurityApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/security/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Minimum password length")).toBeTruthy();
    });

    // A switch that cannot be turned off is a lie about the shop's
    // rules. The policy is read, and read-only.
    expect(screen.queryByRole("switch")).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(screen.queryByRole("spinbutton")).toBeNull();
  });

  it("keeps the working password change beside the policy read", async () => {
    await stubApi();
    await stubSecurityApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/security/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Minimum password length")).toBeTruthy();
    });

    // The password change still posts to the server.
    fireEvent.change(screen.getByLabelText("Current password"), {
      target: { value: "old-password" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "new-password" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "new-password" },
    });

    fireEvent.click(screen.getByRole("button", { name: /change password/i }));

    await waitFor(() => {
      expect(passwords.length).toBe(1);
    });
  });
});

describe("the appearance settings screen", () => {
  it("applies the theme it is given", async () => {
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/appearance/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Dark")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /dark/i }));

    await waitFor(() => {
      expect(document.documentElement.classList.contains("dark")).toBe(true);
    });

    // And it is remembered, so it survives the next visit.
    expect(localStorage.getItem("bunotiq-theme")).toBe("dark");
  });

  it("says the endpoint is missing no more — the palette is the server's", async () => {
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/appearance/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Dark")).toBeTruthy();
    });

    expect(screen.queryByText(/not available in this build/i)).toBeNull();
    expect(screen.queryByText("/settings/appearance")).toBeNull();
  });

  it("shows the palette the server holds", async () => {
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/appearance/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("--brand")).toBeTruthy();
    });

    // The shop's own override, not an invented hex.
    expect(screen.getByText("#173b2a")).toBeTruthy();
  });

  it("applies the server's palette to the document", async () => {
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/appearance/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("--brand")).toBeTruthy();
    });

    // The override is applied to `:root`, so every screen in the shop
    // moves at once.
    await waitFor(() => {
      expect(
        document.documentElement.style.getPropertyValue("--brand"),
      ).toBe("#173b2a");
    });
  });

  it("does not show the five invented colours the old screen listed", async () => {
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/appearance/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Dark")).toBeTruthy();
    });

    // The old screen's hardcoded list — none of it from the server.
    expect(screen.queryByText("#c3e06a")).toBeNull();
    expect(screen.queryByText("#2f6fb3")).toBeNull();
    expect(screen.queryByText("#b26a1b")).toBeNull();
    expect(screen.queryByText("#a13b34")).toBeNull();
  });

  it("does not offer a colour picker that cannot be read back", async () => {
    await stubSettingsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/appearance/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Dark")).toBeTruthy();
    });

    expect(screen.queryByRole("textbox", { name: /primary color/i })).toBeNull();
    expect(screen.queryByLabelText(/primary color/i)).toBeNull();
  });
});

describe("the notification settings screen", () => {
  it("shows the preferences the server holds", async () => {
    preferences = { low_stock: false, expiry: true, sale: true, purchase: true, system: true };
    await stubNotificationsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/notifications/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Low stock")).toBeTruthy();
    });

    // Every key in the closed set has a toggle, whether the column
    // holds it or not.
    expect(screen.getByText("Expiry")).toBeTruthy();
    expect(screen.getByText("Sales")).toBeTruthy();
    expect(screen.getByText("Purchases")).toBeTruthy();
    expect(screen.getByText("Pending work")).toBeTruthy();
  });

  it("does not show the five invented preferences with their email and push toggles", async () => {
    preferences = {};
    await stubNotificationsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/notifications/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Low stock")).toBeTruthy();
    });

    // The old screen's five rows, each with an email toggle and a push
    // toggle. The server has no such preference, so the screen does
    // not offer one.
    expect(screen.queryByText("Payment Alerts")).toBeNull();
    expect(screen.queryByText(/email alerts/i)).toBeNull();
    expect(screen.queryByText(/push notifications/i)).toBeNull();
  });

  it("sends the changed preferences to the server", async () => {
    preferences = {};
    await stubNotificationsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/notifications/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Low stock")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("switch", { name: "Low stock" }));
    fireEvent.click(screen.getByRole("button", { name: /save/i }));

    await waitFor(() => {
      expect(savedPreferences.length).toBe(1);
    });

    expect(savedPreferences[0]).toEqual({ low_stock: false });
  });

  it("says the endpoint is missing no more — the preferences are the server's", async () => {
    preferences = {};
    await stubNotificationsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/settings/notifications/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Low stock")).toBeTruthy();
    });

    expect(screen.queryByText(/not available in this build/i)).toBeNull();
    expect(screen.queryByText("/settings/notifications")).toBeNull();
  });
});
