/**
 * The workspace screens: the profile, the notifications and the support.
 *
 * The profile page was the worst of the three. It said **"Sarah
 * Mitchell"**, `+1-555-2001` and "Pharmacy Owner" to whoever opened
 * it, its "Save changes" button showed a tick for two seconds and
 * changed nothing, and its password form had no handler at all. The
 * notifications page showed ten invented notifications — expiry alerts
 * for batches that do not exist, amounts in **dollars**, timestamps in
 * **December 2024**. The support page walked the reader through
 * features with no backend behind them and gave a telephone number,
 * `+1-555-SUPPORT`, for a pharmacy in Dhaka.
 *
 * What is worth proving:
 *
 * - The profile is **the server's**: the name, the phone, the status
 *   and the roles all come from `GET /staff/me`.
 * - The profile's save **sends** the change, and a failure says so
 *   rather than claiming to have saved.
 * - The password form **checks the confirmation** before asking the
 *   server, and posts the change to the server when it matches.
 * - The notifications page reads the **server's own inbox** — the
 *   caller's own notifications, rendered through the message catalogue
 *   from the keys the server sent — and its mark-read and dismiss
 *   actions reach the server.
 * - The topbar bell reads **the same endpoint** as the page (F-86), so
 *   the two can never disagree about what is in the inbox.
 * - The support page's answers describe **screens that exist** — the
 *   old page's "Vaccinations" link opened the till.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import type { StaffProfile, StaffUpdate } from "@/lib/api/staff";
import type { NotificationItem } from "@/lib/api/notifications";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/profile",
}));

/** The profile the server holds. */
let profile: StaffProfile | null = null;

/** The changes the profile screen sent, recorded. */
let sent: StaffUpdate[] = [];

/** The password changes the screen sent, recorded. */
let passwords: { current_password: string; new_password: string }[] = [];

/** Whether the profile request should fail. */
let profileFails = false;

/** Whether the profile save should fail. */
let saveFails = false;

/** The notifications the server holds. */
let notifications: NotificationItem[] = [];

/** The notifications the screen marked as read, recorded. */
let readIds: string[] = [];

/** The notifications the screen dismissed, recorded. */
let dismissedIds: string[] = [];

/** A notification, as the server sends it. */
function serverNotification(
  overrides: Partial<NotificationItem> = {},
): NotificationItem {
  return {
    id: "n-1",
    notification_type: "low_stock",
    severity: "warning",
    // The title and the message key are **catalogue keys**, not
    // sentences — the server never sends a display string.
    title: "notifications.lowStock.title",
    message_key: "notifications.lowStock.message",
    message_params: {
      medicine_name: "Losartan 50mg",
      available: "8",
      reorder_level: "10",
    },
    reference_type: "medicine",
    reference_id: "22222222-2222-2222-2222-222222222222",
    entity_type: "medicine",
    entity_id: "22222222-2222-2222-2222-222222222222",
    is_dismissible: true,
    expires_at: null,
    created_at: "2026-12-08T04:00:00Z",
    delivered_at: "2026-12-08T04:00:00Z",
    read_at: null,
    dismissed_at: null,
    is_read: false,
    is_dismissed: false,
    ...overrides,
  };
}

function serverProfile(overrides: Partial<StaffProfile> = {}): StaffProfile {
  return {
    id: "11111111-1111-1111-1111-111111111111",
    staff_code: "STF-007",
    full_name: "Rupa Begum",
    email: "rupa@bunotiq.test",
    username: "rupa",
    phone: "+8801700000000",
    language: "en",
    status: "active",
    is_owner: true,
    two_factor_enabled: false,
    must_change_password: false,
    roles: [
      { role_id: "r1", role_key: "owner", role_name: "Owner" },
    ],
    permissions: ["dashboard.view", "sales.create"],
    last_login_at: "2026-12-07T10:30:00Z",
    ...overrides,
  };
}

beforeEach(() => {
  profile = serverProfile();
  sent = [];
  passwords = [];
  profileFails = false;
  saveFails = false;
  notifications = [serverNotification()];
  readIds = [];
  dismissedIds = [];

  // The screens import their API module at load time, so the module
  // registry has to be reset for each test — otherwise the second
  // test in a block gets the *first* test's stub.
  vi.resetModules();
});

afterEach(() => {
  cleanup();
  vi.doUnmock("@/lib/api/staff");
  vi.doUnmock("@/lib/api/auth");
  vi.doUnmock("@/lib/api/notifications");
  vi.restoreAllMocks();
});

async function stubApi() {
  vi.doMock("@/lib/api/staff", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/staff")>(
      "@/lib/api/staff"
    );
    return {
      ...actual,
      getOwnProfile: vi.fn(async () => {
        if (profileFails) throw new Error("staff.not_found");
        if (!profile) throw new Error("no profile");
        return profile;
      }),
      updateOwnProfile: vi.fn(async (body: StaffUpdate) => {
        if (saveFails) throw new Error("The profile could not be saved.");
        sent.push(body);
        profile = { ...profile!, ...body } as StaffProfile;
        return profile;
      }),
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

/** Stub the notifications API with the server's answer. */
async function stubNotificationsApi() {
  vi.doMock("@/lib/api/notifications", async () => {
    const actual = await vi.importActual<typeof import("@/lib/api/notifications")>(
      "@/lib/api/notifications"
    );
    return {
      ...actual,
      listNotifications: vi.fn(async () => ({
        data: notifications,
        meta: {
          page: 1,
          page_size: 25,
          total: notifications.length,
          total_pages: 1,
          has_next: false,
        },
      })),
      getUnreadCount: vi.fn(async () => ({
        unread_count: notifications.filter((item) => !item.is_read).length,
      })),
      markNotificationRead: vi.fn(async (id: string) => {
        readIds.push(id);
        return { status: "read" as const };
      }),
      dismissNotification: vi.fn(async (id: string) => {
        dismissedIds.push(id);
        return { status: "dismissed" as const };
      }),
    };
  });
}

/**
 * Render a page inside the message provider.
 *
 * **The provider is imported dynamically**, for the same reason the page
 * is: `vi.resetModules()` clears the registry between tests, so a
 * statically-imported `MessageProvider` would be a *different* module
 * instance from the one the page's `useMessages()` hook reads — and the
 * two would not share a context.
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

describe("the profile page", () => {
  it("shows the profile the server holds, not a name typed into the screen", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/profile/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Rupa Begum")).toBeTruthy();
    });

    // The server's own fields. The email sits in a read-only input,
    // so it is the input's **value** that carries the server's answer —
    // not a text node.
    expect((screen.getByLabelText("Email") as HTMLInputElement).value).toBe(
      "rupa@bunotiq.test",
    );
    expect(screen.getByText("STF-007")).toBeTruthy();

    // And **not** the invented person the old page named.
    expect(screen.queryByText("Sarah Mitchell")).toBeNull();
  });

  it("shows the roles the server resolved for the caller", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/profile/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Rupa Begum")).toBeTruthy();
    });

    expect(screen.getByText("Owner")).toBeTruthy();
  });

  it("says so when the profile cannot be read", async () => {
    await stubApi();
    profileFails = true;
    const { default: Page } = await import("@/app/(dashboard)/profile/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeTruthy();
    });
  });

  it("sends the changed name to the server", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/profile/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Rupa Begum")).toBeTruthy();
    });

    const nameField = screen.getByLabelText("Name");
    fireEvent.change(nameField, { target: { value: "Rupa Das" } });

    fireEvent.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(sent.length).toBe(1);
    });

    expect(sent[0]?.full_name).toBe("Rupa Das");
  });

  it("does not claim to have saved when the server refuses", async () => {
    await stubApi();
    saveFails = true;
    const { default: Page } = await import("@/app/(dashboard)/profile/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Rupa Begum")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeTruthy();
    });

    expect(screen.queryByText("Saved.")).toBeNull();
  });

  it("checks the two new passwords match before asking the server", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/profile/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Rupa Begum")).toBeTruthy();
    });

    fireEvent.change(screen.getByLabelText("Current password"), {
      target: { value: "old-password" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "new-password" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "different-password" },
    });

    // The mismatch is caught here — the server never sees a
    // confirmation, so it cannot check it.
    await waitFor(() => {
      expect(
        screen.getByText("The two new passwords do not match."),
      ).toBeTruthy();
    });

    expect(passwords.length).toBe(0);
  });

  it("sends the password change to the server when they match", async () => {
    await stubApi();
    const { default: Page } = await import("@/app/(dashboard)/profile/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("Rupa Begum")).toBeTruthy();
    });

    fireEvent.change(screen.getByLabelText("Current password"), {
      target: { value: "old-password" },
    });
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "new-password" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "new-password" },
    });

    fireEvent.click(screen.getByRole("button", { name: /update password/i }));

    await waitFor(() => {
      expect(passwords.length).toBe(1);
    });

    expect(passwords[0]).toEqual({
      current_password: "old-password",
      new_password: "new-password",
    });
  });
});

describe("the notifications page", () => {
  it("shows the caller's own notifications, as the server sent them", async () => {
    await stubNotificationsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/notifications/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(
        screen.getByText(/Losartan 50mg is low on stock/),
      ).toBeTruthy();
    });

    // The title and the body are **catalogue keys** rendered through
    // the message catalogue — the server never sends a sentence.
    expect(screen.getAllByText("Low stock").length).toBeGreaterThan(0);
    expect(
      screen.getByText(/Losartan 50mg is low on stock — 8 remaining/),
    ).toBeTruthy();

    // And none of the old page's invented alerts is shown.
    expect(screen.queryByText(/Expiry Alert/i)).toBeNull();
    expect(screen.queryByText(/Low Stock Alert/i)).toBeNull();
    expect(screen.queryByText(/BunotiQ POS updated to/i)).toBeNull();
  });

  it("sends the mark-read and dismiss actions to the server", async () => {
    await stubNotificationsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/notifications/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(
        screen.getByText(/Losartan 50mg is low on stock/),
      ).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /mark read/i }));

    await waitFor(() => {
      expect(readIds).toEqual(["n-1"]);
    });

    fireEvent.click(screen.getByRole("button", { name: /dismiss/i }));

    await waitFor(() => {
      expect(dismissedIds).toEqual(["n-1"]);
    });
  });

  it("says the inbox is empty when the server says so", async () => {
    notifications = [];
    await stubNotificationsApi();
    const { default: Page } = await import(
      "@/app/(dashboard)/notifications/page"
    );
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("You have no notifications.")).toBeTruthy();
    });
  });
});

describe("the support page", () => {
  it("answers with questions that describe the real screens", async () => {
    const { default: Page } = await import("@/app/(dashboard)/support/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("How do I ring up a sale?")).toBeTruthy();
    });

    // The old page's answers walked the reader through features with
    // no backend behind them.
    expect(
      screen.queryByText("How do I record an expense?"),
    ).toBeNull();
    expect(
      screen.queryByText("How do I close the cash register?"),
    ).toBeNull();
    expect(
      screen.queryByText("How do I generate barcodes for medicines?"),
    ).toBeNull();
  });

  it("does not offer a support telephone number that does not ring", async () => {
    const { default: Page } = await import("@/app/(dashboard)/support/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("How do I ring up a sale?")).toBeTruthy();
    });

    expect(screen.queryByText("Call Us")).toBeNull();
    expect(screen.queryByText(/\+1-555-SUPPORT/)).toBeNull();
    expect(screen.queryByText(/9AM–6PM EST/)).toBeNull();
  });

  it("filters the answers by category", async () => {
    const { default: Page } = await import("@/app/(dashboard)/support/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("How do I ring up a sale?")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: "Offline" }));

    await waitFor(() => {
      expect(
        screen.queryByText("How do I ring up a sale?"),
      ).toBeNull();
    });

    expect(
      screen.getByText("What still works when the network is down?"),
    ).toBeTruthy();
  });

  it("says when a search finds nothing", async () => {
    const { default: Page } = await import("@/app/(dashboard)/support/page");
    await renderPage(Page);

    await waitFor(() => {
      expect(screen.getByText("How do I ring up a sale?")).toBeTruthy();
    });

    fireEvent.change(screen.getByRole("searchbox"), {
      target: { value: "zzzzz-nothing-matches" },
    });

    await waitFor(() => {
      expect(screen.getByText("No matching articles")).toBeTruthy();
    });
  });
});

describe("the topbar bell", () => {
  it("shows the server's own notifications, not three invented ones", async () => {
    await stubNotificationsApi();
    const { NotificationsMenu } = await import(
      "@/components/layout/notifications-menu"
    );
    const { MessageProvider: Provider } = await import(
      "@/components/offline/message-provider"
    );

    render(
      <Provider>
        <NotificationsMenu />
      </Provider>,
    );

    fireEvent.click(screen.getByRole("button", { name: /notifications/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Losartan 50mg is low on stock/),
      ).toBeTruthy();
    });

    // The old bell's three hardcoded rows. None of them came from the
    // server, and all three were about a shop that did not exist.
    expect(screen.queryByText(/Amoxicillin 500mg/)).toBeNull();
    expect(screen.queryByText(/PO-2024-0012/)).toBeNull();
    expect(screen.queryByText(/5 batches expiring within 30 days/)).toBeNull();
  });
});
