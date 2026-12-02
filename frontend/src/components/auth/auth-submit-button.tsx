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
        "inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#c9f15a] text-[15px] font-semibold text-[#16220b] shadow-[0_10px_24px_-14px_rgba(201,241,90,0.9)] transition-all hover:bg-[#d5f66d] focus-visible:ring-2 focus-visible:ring-[#c9f15a]/70 focus-visible:ring-offset-2 focus-visible:ring-offset-white focus-visible:outline-none active:translate-y-px disabled:cursor-not-allowed disabled:bg-[#def5a1] disabled:text-[#7c8964] disabled:shadow-none",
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
