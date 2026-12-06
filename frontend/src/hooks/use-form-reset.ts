"use client";

/**
 * The reset-on-open pattern for a dialog's form.
 *
 * A dialog that opens with the last customer's name still in the field
 * is a real bug: the pharmacist adds a second customer and saves the
 * first one's name again. So every dialog resets its fields when it
 * opens.
 *
 * **The reset is a remount, not an effect.** The obvious way to write
 * this is an effect that calls `setState` for each field when `open`
 * flips — and React's lint rightly objects: setting state synchronously
 * inside an effect causes a cascading render, and the fields are stale
 * for one frame.
 *
 * Instead the caller puts the returned **`key`** on the form's root
 * element. When the dialog opens, the key changes, React **discards
 * the old element and mounts a fresh one**, and the fresh one's state
 * is the initial state. No effect, no extra render, and the fields are
 * never stale for a frame.
 *
 * ```tsx
 * const { key, reset } = useFormReset(open);
 *
 * return (
 *   <Modal open={open} onClose={onClose}>
 *     <form key={key}>…</form>
 *   </Modal>
 * );
 * ```
 */

import { useCallback, useEffect, useRef, useState } from "react";

/** The reset handle a dialog's form uses. */
export type FormReset = {
  /**
   * The `key` for the form's root element.
   *
   * It changes whenever the form should start over.
   */
  key: number;
  /** Start the form over. */
  reset: () => void;
};

export function useFormReset(open: boolean): FormReset {
  const [key, setKey] = useState(0);

  // The previous value of `open`, so the effect below knows whether it
  // just went from closed to open. A ref, not state — it is not
  // rendered.
  const wasOpen = useRef(open);

  useEffect(() => {
    if (open && !wasOpen.current) {
      setKey((value) => value + 1);
    }
    wasOpen.current = open;
  }, [open]);

  const reset = useCallback(() => {
    setKey((value) => value + 1);
  }, []);

  return { key, reset };
}
