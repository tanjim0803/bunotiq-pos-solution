"use client";

/**
 * The states a fetched screen can be in.
 *
 * Every page that fetches has the same four: loading, failed, empty and
 * full. They are here rather than written out in each page so that a
 * page cannot forget one — a screen that renders "nothing" when the
 * request failed is worse than a screen that renders an error, because
 * the staff member reads "no customers" as a fact.
 */

import { AlertTriangle, Loader2, RefreshCw } from "lucide-react";
import { ActionButton } from "@/components/ui/action-button";
import { cn } from "@/lib/utils";

type ResourceStateProps = {
  /** Whether the request is in flight. */
  loading?: boolean;
  /** The error, if the request failed. */
  error?: { message: string } | null;
  /** Whether the list is empty. */
  empty?: boolean;
  /** The message shown when the list is empty. */
  emptyMessage?: string;
  /** Whether the list already has rows — an empty result then is a
   * successful search that found nothing, not a failed load. */
  hasRows?: boolean;
  onRetry?: () => void;
  className?: string;
  children?: React.ReactNode;
};

/** The spinner shown while a request is in flight. */
export function LoadingState({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "flex items-center justify-center gap-2.5 rounded-lg border border-line bg-panel px-5 py-16 text-[13px] text-faint",
        className
      )}
      role="status"
      aria-live="polite"
    >
      <Loader2 className="size-4 animate-spin" strokeWidth={2} />
      Loading…
    </div>
  );
}

/** The panel shown when a request failed. */
export function ErrorState({
  message,
  onRetry,
  className,
}: {
  message: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-lg border border-negative/25 bg-negative/[0.04] px-5 py-14 text-center",
        className
      )}
      role="alert"
    >
      <AlertTriangle
        className="size-5 text-negative"
        strokeWidth={1.9}
        aria-hidden="true"
      />
      <p className="text-[13px] text-body">{message}</p>
      {onRetry ? (
        <ActionButton variant="outline" size="sm" onClick={onRetry}>
          <RefreshCw className="size-3.5" strokeWidth={2} />
          Retry
        </ActionButton>
      ) : null}
    </div>
  );
}

/** The panel shown when a list is empty. */
export function EmptyState({
  message,
  className,
}: {
  message: string;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "rounded-lg border border-line bg-panel px-5 py-14 text-center text-[13px] text-faint",
        className
      )}
    >
      {message}
    </div>
  );
}

/**
 * The four states, in one place.
 *
 * The **order** matters. An error outranks an empty list, because an
 * empty list is a claim about the world and an error is a claim about
 * the connection — and the connection is the more likely culprit.
 */
export function ResourceState({
  loading,
  error,
  empty,
  emptyMessage = "Nothing here yet.",
  hasRows,
  onRetry,
  className,
  children,
}: ResourceStateProps) {
  if (loading && !hasRows) return <LoadingState className={className} />;

  if (error && !hasRows) {
    return (
      <ErrorState message={error.message} onRetry={onRetry} className={className} />
    );
  }

  if (empty && !hasRows) {
    return <EmptyState message={emptyMessage} className={className} />;
  }

  return <>{children}</>;
}
