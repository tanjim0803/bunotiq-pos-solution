"use client";

import { useId, useState } from "react";
import type { LucideIcon } from "lucide-react";
import { Eye, EyeOff } from "lucide-react";
import { cn } from "@/lib/utils";

type AuthFieldProps = {
  label: string;
  icon: LucideIcon;
  value: string;
  onChange: (value: string) => void;
  id?: string;
  type?: "text" | "email" | "tel" | "password";
  placeholder?: string;
  autoComplete?: string;
  error?: string;
  className?: string;
};

export function AuthField({
  label,
  icon: Icon,
  value,
  onChange,
  id,
  type = "text",
  placeholder,
  autoComplete,
  error,
  className,
}: AuthFieldProps) {
  const generatedId = useId();
  const fieldId = id ?? generatedId;
  const errorId = `${fieldId}-error`;
  const [visible, setVisible] = useState(false);
  const isPassword = type === "password";
  const inputType = isPassword && visible ? "text" : type;

  return (
    <div className={className}>
      <label
        htmlFor={fieldId}
        className="mb-2 block text-[13.5px] leading-none font-medium text-[#2f3b3b]"
      >
        {label}
      </label>

      <div className="relative">
        <Icon
          aria-hidden
          className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-[#9aa4a6]"
          strokeWidth={1.9}
        />
        <input
          id={fieldId}
          type={inputType}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
          autoComplete={autoComplete}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          className={cn(
            "h-11 w-full rounded-lg border border-[#e1e6e7] bg-[#f9fafb] pr-3 pl-10 text-[14px] text-[#1f2b2b] transition-colors outline-none placeholder:text-[#9aa4a6] focus:border-[#9bc733] focus:bg-white focus:ring-3 focus:ring-[#c9f15a]/25",
            isPassword && "pr-11",
            error &&
              "border-red-400 bg-red-50/40 focus:border-red-400 focus:ring-red-300/30"
          )}
        />

        {isPassword && (
          <button
            type="button"
            onClick={() => setVisible((current) => !current)}
            aria-label={visible ? "Hide password" : "Show password"}
            className="absolute top-1/2 right-2 grid size-8 -translate-y-1/2 place-items-center rounded-md text-[#8b9799] transition-colors hover:bg-[#eef2f2] hover:text-[#2f3b3b] focus-visible:ring-2 focus-visible:ring-[#c9f15a]/60 focus-visible:outline-none"
          >
            {visible ? (
              <EyeOff className="size-4" strokeWidth={1.9} />
            ) : (
              <Eye className="size-4" strokeWidth={1.9} />
            )}
          </button>
        )}
      </div>

      {error && (
        <p
          id={errorId}
          role="alert"
          className="mt-1.5 text-[12px] font-medium text-red-500"
        >
          {error}
        </p>
      )}
    </div>
  );
}
