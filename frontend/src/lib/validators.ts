export const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function isValidEmail(value: string) {
  return EMAIL_PATTERN.test(value.trim());
}

/**
 * A quantity is a whole number of units.
 *
 * The wire carries an integer string — `"10"`, never `"10.5"` — so a
 * quantity with a fraction is not a quantity the server accepts. An
 * empty value is not whole either; the caller decides whether empty is
 * allowed.
 */
export function isWholeQuantity(value: string) {
  return /^\d+$/.test(value.trim());
}
