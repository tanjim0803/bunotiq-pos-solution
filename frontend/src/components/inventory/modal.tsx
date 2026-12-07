"use client";

import { useEffect, useId, useRef, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import type { ReactNode } from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";
import { ActionButton } from "@/components/ui/action-button";

const emptySubscribe = () => () => {};

/** `false` while server-rendering, `true` once hydrated on the client. */
function useIsClient() {
  return useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false
  );
}

const focusableSelector = [
  "a[href]",
  "button:not([disabled])",
  "textarea:not([disabled])",
  "input:not([disabled])",
  "select:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(",");

type ModalProps = {
  open: boolean;
  onClose: () => void;
  title: string;
  /** Optional icon shown before the title (e.g. a pill for dispense). */
  titleIcon?: ReactNode;
  children: ReactNode;
  /**
   * What the dialog's primary action does.
   *
   * Return **`false`** to keep the dialog open. A save that failed
   * must leave its error visible — closing on failure would show the
   * user nothing at all.
   *
   * The action may be asynchronous. When it returns a promise, the
   * dialog waits for it and keeps itself open if the promise resolves
   * to `false` — so a save that is still in flight does not close the
   * dialog out from under the user.
   */
  onSubmit?: () => void | boolean | Promise<void | boolean>;
  submitLabel?: string;
  /** Optional icon rendered inside the primary action. */
  submitIcon?: ReactNode;
  cancelLabel?: string;
  /** Renders the primary action. Set to false for read-only picker dialogs. */
  showSubmit?: boolean;
  /** Visual style of the cancel action. */
  cancelVariant?: "secondary" | "outline";
  size?: "sm" | "md" | "lg";
  className?: string;
};

const sizes = {
  sm: "max-w-[500px]",
  md: "max-w-[560px]",
  lg: "max-w-[640px]",
} as const;

export function Modal({
  open,
  onClose,
  title,
  titleIcon,
  children,
  onSubmit,
  submitLabel = "Save",
  submitIcon,
  cancelLabel = "Cancel",
  showSubmit = true,
  cancelVariant = "outline",
  size = "sm",
  className,
}: ModalProps) {
  const mounted = useIsClient();
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) return;

    const previouslyFocused = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const focusTimer = window.setTimeout(() => {
      const dialog = dialogRef.current;
      if (!dialog) return;
      const target =
        dialog.querySelector<HTMLElement>("[data-autofocus]") ??
        dialog.querySelector<HTMLElement>(focusableSelector) ??
        dialog;
      target.focus();
    }, 0);

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current();
        return;
      }

      if (event.key !== "Tab") return;

      const dialog = dialogRef.current;
      if (!dialog) return;

      const focusable = Array.from(
        dialog.querySelectorAll<HTMLElement>(focusableSelector)
      ).filter((element) => element.offsetParent !== null);

      if (focusable.length === 0) {
        event.preventDefault();
        dialog.focus();
        return;
      }

      const first = focusable[0];
      const last = focusable[focusable.length - 1];

      if (
        event.shiftKey &&
        (document.activeElement === first || document.activeElement === dialog)
      ) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", handleKeyDown);

    return () => {
      window.clearTimeout(focusTimer);
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
      previouslyFocused?.focus?.();
    };
  }, [open]);

  if (!mounted || !open) return null;

  return createPortal(
    <div className="fixed inset-0 z-[100] overflow-y-auto">
      <button
        type="button"
        tabIndex={-1}
        aria-label="Close dialog"
        onClick={onClose}
        className="fixed inset-0 bg-black/55 backdrop-blur-[2px]"
      />

      <div
        className="relative flex min-h-full items-center justify-center p-4 sm:p-6"
        onClick={(event) => {
          if (event.target === event.currentTarget) onClose();
        }}
      >
        <div
          ref={dialogRef}
          role="dialog"
          aria-modal="true"
          aria-labelledby={titleId}
          tabIndex={-1}
          className={cn(
            "relative z-10 w-full overflow-hidden rounded-lg border border-line bg-panel shadow-modal outline-none motion-safe:animate-in motion-safe:fade-in motion-safe:zoom-in-95 motion-safe:duration-150",
            sizes[size],
            className
          )}
        >
          <div className="flex items-center justify-between gap-3 border-b border-line-soft px-5 py-4 sm:px-6">
            <h2
              id={titleId}
              className="flex items-center gap-2 text-[16px] leading-tight font-semibold tracking-tight text-strong"
            >
              {titleIcon ? (
                <span className="text-brand-strong">{titleIcon}</span>
              ) : null}
              {title}
            </h2>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close dialog"
              className="grid size-8 place-items-center rounded-sm text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
            >
              <X className="size-4" strokeWidth={2} />
            </button>
          </div>

          <form
            onSubmit={(event) => {
              event.preventDefault();

              // The action may be asynchronous. The dialog is closed
              // **after** the promise settles, and only when it did not
              // resolve to `false` — so a slow save does not close the
              // dialog out from under the user, and a failed save leaves
              // its error visible.
              const outcome = onSubmit?.();

              if (outcome instanceof Promise) {
                void outcome.then((result) => {
                  if (result !== false) onClose();
                });
                return;
              }

              if (outcome !== false) onClose();
            }}
            className="px-5 pt-4 pb-5 sm:px-6"
          >
            <div className="space-y-4">{children}</div>

            <div className="mt-6 flex items-center justify-end gap-2.5">
              <ActionButton variant={cancelVariant} onClick={onClose}>
                {cancelLabel}
              </ActionButton>
              {showSubmit ? (
                <ActionButton variant="primary" type="submit">
                  {submitIcon}
                  {submitLabel}
                </ActionButton>
              ) : null}
            </div>
          </form>
        </div>
      </div>
    </div>,
    document.body
  );
}