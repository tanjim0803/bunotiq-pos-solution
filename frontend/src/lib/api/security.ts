/**
 * The security policy the server enforces.
 *
 * **This is a report, not a setting.** The password policy, the login
 * backoff and the session lifetimes are the server's rules — the ones
 * the password validator, the rate limiter and the session service
 * enforce with. The endpoint **reads** them and there is deliberately
 * **no** write: a `PATCH` that accepted a number and left the
 * enforcement exactly as it was would be a lie about the shop's rules,
 * and the operator would believe a rule was in force that was not.
 *
 * The old screen typed in a minimum length of **8**, a session timeout
 * of **30** minutes and **5** login attempts, and asserted three
 * toggles. The numbers were guesses that happened to be near the
 * truth, which is the most dangerous kind of wrong: they looked like
 * configuration. The figures below are the server's own.
 */

import { get } from "@/lib/offline/api";

/** The policy the server enforces, as the server reports it. */
export type SecurityPolicy = {
  /** The shortest password the server accepts. */
  password_min_length: number;
  /** Whether a password must carry an upper-case letter. */
  password_require_uppercase: boolean;
  /** Whether a password must carry a digit. */
  password_require_digit: boolean;
  /** Whether a password must carry a character that is neither a letter
   * nor a digit. */
  password_require_special: boolean;
  /** How long a password-reset token stays usable. */
  password_reset_ttl_minutes: number;
  /** How many failed sign-in attempts are allowed before the identifier
   * is locked out. */
  login_max_attempts: number;
  /** How long the lockout lasts. */
  login_lockout_minutes: number;
  /** How long a session may sit unused before it is refused. */
  session_idle_timeout_minutes: number;
  /** How long a session may live in total, however much it is used. */
  session_absolute_timeout_minutes: number;
};

type Envelope<T> = { data: T };

/** Read the security policy the server enforces. */
export async function fetchSecurityPolicy(): Promise<SecurityPolicy> {
  const body = await get<Envelope<SecurityPolicy>>("/settings/security");
  return body.data;
}
