"use client";

import { LoaderCircle } from "lucide-react";
import { cn } from "@/lib/utils";

type AuthSubmitButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  loading?: boolean;
  icon?: React.ReactNode;
};

export function AuthSubmitButton({
  children,
  loading = false,
  icon,
  className,
  disabled,
  ...props
}: AuthSubmitButtonProps) {
  return (
    <button
      {...props}
      disabled={disabled || loading}
      className={cn(
        "inline-flex h-11 w-full items-center justify-center gap-2 rounded-md bg-primary text-[14px] font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-offset-2 focus-visible:ring-offset-background focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-55",
        className
      )}
    >
      {loading ? (
        <>
          <LoaderCircle className="size-4 animate-spin" strokeWidth={2.4} />
          Please wait…
        </>
      ) : (
        <>
          {children}
          {icon}
        </>
      )}
    </button>
  );
}