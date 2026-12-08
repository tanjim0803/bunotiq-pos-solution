/**
 * Signing in, signing out, and who the caller is.
 *
 * The session is an **opaque server-side token** in an `HttpOnly`
 * cookie. It is never in JavaScript's reach: `document.cookie` cannot
 * see it, so a cross-site script cannot steal it. The CSRF token *is*
 * readable — it has to be, because it is echoed back in a header — and
 * it is the double-submit half of the pair.
 *
 * A wrong password and an unknown identifier produce **byte-identical**
 * answers, so this client cannot be used to find out which accounts
 * exist. The message is the server's, verbatim.
 */

import { get, post } from "@/lib/offline/api";
import type { IsoDateTime } from "@/lib/api/types";

/** Who the caller is, and what they may do. */
export type SessionInfo = {
  staff_member_id: string;
  full_name: string;
  email: string;
  language: string;
  is_owner: boolean;
  role_keys: string[];
  permissions: string[];
  session_expires_at: IsoDateTime;
  must_change_password: boolean;
};

/**
 * The login answer.
 *
 * The session token is **not** here — the server sets it as an
 * `HttpOnly` cookie. The CSRF token is, and the client reads the
 * cookie of the same name rather than trusting this field, so that the
 * two halves cannot drift.
 */
export type LoginResult = SessionInfo & { csrf_token: string };

/**
 * Sign in.
 *
 * `totpCode` is only needed when the account has two-factor
 * authentication enabled; the server asks for it by refusing the first
 * attempt.
 */
export function login(input: {
  identifier: string;
  password: string;
  totp_code?: string | null;
}): Promise<LoginResult> {
  return post<LoginResult>("/auth/login", {
    identifier: input.identifier,
    password: input.password,
    totp_code: input.totp_code ?? null,
  });
}

/**
 * Sign out.
 *
 * The server invalidates the session row; clearing the cookie alone is
 * not a sign-out.
 */
export function logout(): Promise<void> {
  return post<void>("/auth/logout");
}

/**
 * Who the caller is, if anyone.
 *
 * The server answers `401` when there is no session, so this is
 * `null` rather than a rejection in that case — "nobody is signed in" is
 * an answer, not an error.
 */
export async function currentSession(): Promise<SessionInfo | null> {
  try {
    return await get<SessionInfo>("/auth/session");
  } catch {
    return null;
  }
}

/**
 * Ask for a password-reset token.
 *
 * The field is `identifier`, not `email`, because the same field
 * matches the email **or** the username. The answer is always the
 * same, whether or not the account exists.
 */
export function requestPasswordReset(
  identifier: string,
): Promise<{ message: string }> {
  return post<{ message: string }>("/auth/password/forgot", { identifier });
}

/** Spend a password-reset token. */
export function resetPassword(input: {
  token: string;
  new_password: string;
}): Promise<{ message: string }> {
  return post<{ message: string }>("/auth/password/reset", {
    token: input.token,
    new_password: input.new_password,
  });
}

/** Change the signed-in staff member's own password. */
export function changePassword(input: {
  current_password: string;
  new_password: string;
}): Promise<{ message: string }> {
  return post<{ message: string }>("/auth/password/change", {
    current_password: input.current_password,
    new_password: input.new_password,
  });
}

/**
 * Start enrolling two-factor authentication.
 *
 * The server returns the **secret** — inside the provisioning URI and
 * the QR payload — and the recovery codes. The stored copy of the
 * secret is encrypted, so the plain secret never reaches the database
 * and this response is the only time it is ever readable.
 *
 * The enrolment is not complete until the code is verified: a secret
 * nobody has confirmed is a lock nobody can open.
 */
export function enrolTwoFactor(): Promise<TwoFactorEnrol> {
  return post<TwoFactorEnrol>("/auth/2fa/enrol");
}

/**
 * Finish enrolling two-factor authentication.
 *
 * The body field is `code`, not `totp_code` — the six digits from the
 * authenticator.
 */
export function verifyTwoFactor(input: {
  code: string;
}): Promise<{ message: string }> {
  return post<{ message: string }>("/auth/2fa/verify", { code: input.code });
}

/**
 * Turn two-factor authentication off.
 *
 * The current password is required: turning 2FA off must not be
 * possible by somebody who merely walked up to an unlocked terminal.
 */
export function disableTwoFactor(input: {
  current_password: string;
}): Promise<{ message: string }> {
  return post<{ message: string }>("/auth/2fa/disable", {
    current_password: input.current_password,
  });
}

/**
 * The enrolment answer.
 *
 * `provisioning_uri` is the `otpauth://` URI the authenticator reads,
 * and `qr_payload` is the same thing as a base64 PNG — a scanner
 * camera reads the QR, a person can type the URI into the app by
 * hand.
 */
export type TwoFactorEnrol = {
  provisioning_uri: string;
  qr_payload: string;
  recovery_codes: string[];
};
