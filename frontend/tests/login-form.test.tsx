/**
 * Signing in.
 *
 * The sign-in screen was a demo for most of the build's life: any valid
 * email and password opened the workspace. It now talks to the server,
 * and that change is worth pinning, because the failure it prevents is
 * a silent one — a screen that *looks* like it signs you in, and signs
 * you into nothing.
 *
 * Three things are proved:
 *
 * - a successful sign-in **posts** the identifier and the password, and
 *   goes to the workspace;
 * - a failed sign-in shows the server's reason and **stays** on the
 *   screen — it does not open the workspace;
 * - an account that must change its password is sent to the change
 *   screen rather than to the workspace.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";

const push = vi.fn();
const replace = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/login",
}));

/** The body of the last fetch call. */
function lastBody(): Record<string, unknown> {
  const mock = globalThis.fetch as unknown as ReturnType<typeof vi.fn>;
  const calls = mock.mock.calls;
  const [, init] = calls[calls.length - 1] as [string, RequestInit];
  return JSON.parse(String(init.body)) as Record<string, unknown>;
}

/** The path of the last fetch call. */
function lastPath(): string {
  const mock = globalThis.fetch as unknown as ReturnType<typeof vi.fn>;
  const calls = mock.mock.calls;
  const [url] = calls[calls.length - 1] as [string, RequestInit];
  return url;
}

/** Answer the next request with an error the way the server does. */
function answerWithError(status: number, code: string, message: string) {
  globalThis.fetch = vi.fn(async () =>
    new Response(JSON.stringify({ error: { code, message } }), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  ) as unknown as typeof fetch;
}

/** Answer the next request with a login body. */
function answerWithLogin(overrides: Record<string, unknown> = {}) {
  globalThis.fetch = vi.fn(async () =>
    new Response(
      JSON.stringify({
        staff_member_id: "11111111-1111-1111-1111-111111111111",
        full_name: "The Owner",
        email: "owner@pharmacy.test",
        language: "en",
        is_owner: true,
        role_keys: ["administrator"],
        permissions: ["sales.access"],
        session_expires_at: "2026-12-07T12:00:00Z",
        csrf_token: "csrf-token",
        must_change_password: false,
        ...overrides,
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    ),
  ) as unknown as typeof fetch;
}

/** Fill the form in and submit it. */
async function submitForm(email = "owner@pharmacy.test") {
  fireEvent.change(screen.getByLabelText(/email address/i), {
    target: { value: email },
  });
  fireEvent.change(screen.getByLabelText(/^password$/i), {
    target: { value: "correct-horse-battery-staple" },
  });
  fireEvent.click(screen.getByRole("button", { name: /^sign in$/i }));
}

beforeEach(() => {
  push.mockClear();
  replace.mockClear();
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("the sign-in screen", () => {
  it("posts the identifier and the password, and opens the workspace", async () => {
    answerWithLogin();

    const { LoginForm } = await import("@/components/auth/login-form");
    render(<LoginForm />);

    await submitForm();

    await waitFor(() => {
      expect(push).toHaveBeenCalledWith("/");
    });

    expect(lastPath()).toBe("/api/v1/auth/login");
    expect(lastBody().identifier).toBe("owner@pharmacy.test");
    expect(lastBody().password).toBe("correct-horse-battery-staple");
  });

  it("shows the reason a sign-in failed and does not open the workspace", async () => {
    answerWithError(401, "auth.invalid_credentials", "Invalid credentials.");

    const { LoginForm } = await import("@/components/auth/login-form");
    render(<LoginForm />);

    await submitForm("wrong@pharmacy.test");

    // The reason is on the screen, in words rather than a code.
    await waitFor(() => {
      expect(
        screen.getByText(/do not match an account/i),
      ).toBeTruthy();
    });

    // And the workspace did **not** open. A failed sign-in that still
    // navigated would look like it worked.
    expect(push).not.toHaveBeenCalled();
  });

  it("explains a lockout in the words the staff guide uses", async () => {
    answerWithError(429, "auth.rate_limited", "Too many attempts.");

    const { LoginForm } = await import("@/components/auth/login-form");
    render(<LoginForm />);

    await submitForm();

    await waitFor(() => {
      expect(screen.getByText(/too many attempts/i)).toBeTruthy();
    });
  });

  it("sends an account that must change its password to the change screen", async () => {
    answerWithLogin({ must_change_password: true });

    const { LoginForm } = await import("@/components/auth/login-form");
    render(<LoginForm />);

    await submitForm();

    await waitFor(() => {
      expect(push).toHaveBeenCalledWith("/profile?changePassword=1");
    });
  });

  it("does not post an empty form", async () => {
    answerWithLogin();

    const { LoginForm } = await import("@/components/auth/login-form");
    render(<LoginForm />);

    fireEvent.click(screen.getByRole("button", { name: /^sign in$/i }));

    // The form did not go out, and the operator can see why.
    expect(screen.getByText(/email address is required/i)).toBeTruthy();
    expect(screen.getByText(/password is required/i)).toBeTruthy();
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("does not offer self-registration", async () => {
    const { LoginForm } = await import("@/components/auth/login-form");
    render(<LoginForm />);

    // An account that anybody can create is an account that anybody can
    // create. The accounts are made by the shop.
    expect(screen.queryByRole("link", { name: /create one/i })).toBeNull();
    expect(screen.queryByRole("link", { name: /create account/i })).toBeNull();
  });
});
