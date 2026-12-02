"use client";

import { useEffect, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import type { ReactNode } from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";
import { ActionButton } from "@/components/inventory/action-button";

const emptySubscribe = () => () => {};

/** `false` while server-rendering, `true` once hydrated on the client. */
function useIsClient() {
  return useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false
  );
}

type ModalProps = {
  open: boolean;
  onClose: () => void;
  title: string;
  /** Optional icon shown before the title (e.g. a pill for dispense). */
  titleIcon?: ReactNode;
  children: ReactNode;
  onSubmit?: () => void;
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

  useEffect(() => {
    if (!open) return;

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }

    document.addEventListener("keydown", handleKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [open, onClose]);

  if (!mounted || !open) return null;

  return createPortal(
    <div className="fixed inset-0 z-[100] overflow-y-auto">
      <button
        type="button"
        tabIndex={-1}
        aria-label="Close dialog"
        onClick={onClose}
        className="fixed inset-0 cursor-default bg-black/60 backdrop-blur-sm"
      />

      <div
        className="relative flex min-h-full items-center justify-center p-4 sm:p-6"
        onClick={onClose}
      >
        <div
          role="dialog"
          aria-modal="true"
          aria-label={title}
          onClick={(event) => event.stopPropagation()}
          className={cn(
            "animate-in fade-in zoom-in-95 relative z-10 w-full overflow-hidden rounded-2xl border border-line bg-panel shadow-[0_30px_90px_-20px_rgba(0,0,0,0.75)] duration-200",
            sizes[size],
            className
          )}
        >
          <div className="flex items-center justify-between gap-3 px-5 pt-5 sm:px-6">
            <h2 className="flex items-center gap-2 text-[17px] leading-tight font-semibold tracking-tight text-strong">
              {titleIcon ? (
                <span className="text-brand-strong">{titleIcon}</span>
              ) : null}
              {title}
            </h2>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close dialog"
              className="grid size-8 place-items-center rounded-md text-faint transition-colors hover:bg-surface-hover hover:text-foreground"
            >
              <X className="size-4" strokeWidth={2} />
            </button>
          </div>

          <form
            onSubmit={(event) => {
              event.preventDefault();
              onSubmit?.();
              onClose();
            }}
            className="px-5 pt-3 pb-5 sm:px-6"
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