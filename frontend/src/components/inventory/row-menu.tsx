"use client";

/**
 * The row's action menu.
 *
 * A menu button with no menu is worse than no button: it invites the
 * operator to click it and nothing happens, which reads as a broken
 * screen rather than as a screen that has nothing to offer.
 *
 * So the menu is **always** real. A row with no available action
 * renders no button at all — an absent affordance is honest, a dead
 * one is not.
 */

import { useRef, useState } from "react";
import { MoreHorizontal } from "lucide-react";
import { useDismiss } from "@/hooks/use-dismiss";
import { cn } from "@/lib/utils";

/** One action in the menu. */
export type RowMenuAction = {
  label: string;
  onSelect: () => void;
  /** A destructive action is rendered in the negative colour. */
  destructive?: boolean;
  /** A disabled action is shown but cannot be chosen. */
  disabled?: boolean;
};

type RowMenuProps = {
  /** The row's label, used for the button's accessible name. */
  label: string;
  /** The actions on offer. An empty list renders no button. */
  actions?: RowMenuAction[];
  className?: string;
};

export function RowMenu({ label, actions = [], className }: RowMenuProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useDismiss(containerRef, open, () => setOpen(false));

  // A menu that was open when the row's actions changed must not stay
  // open over a different set of actions. The panel is **keyed** on
  // the actions rather than closed by an effect: a change of actions
  // discards the panel and mounts a fresh one, so the menu is closed
  // without a cascading render.
  const actionsKey = actions.map((action) => action.label).join("|");

  if (actions.length === 0) return null;

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Actions for ${label}`}
        className={cn(
          "inline-grid size-8 place-items-center rounded-sm text-faint transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/40",
          className
        )}
      >
        <MoreHorizontal className="size-4" />
      </button>

      {open ? (
        <div
          key={actionsKey}
          role="menu"
          aria-label={`Actions for ${label}`}
          className="absolute right-0 z-40 mt-1 min-w-[160px] overflow-hidden rounded-md border border-line bg-popover p-1 shadow-popover"
        >
          {actions.map((action) => (
            <button
              key={action.label}
              type="button"
              role="menuitem"
              disabled={action.disabled}
              onClick={() => {
                setOpen(false);
                action.onSelect();
              }}
              className={cn(
                "flex h-8 w-full items-center rounded-sm px-2.5 text-left text-[12.5px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-45",
                action.destructive
                  ? "text-negative hover:bg-negative/10"
                  : "text-body hover:bg-surface-hover hover:text-foreground"
              )}
            >
              {action.label}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
