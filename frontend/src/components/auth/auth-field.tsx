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
  name?: string;
  type?: "text" | "email" | "tel" | "password";
  placeholder?: string;
  autoComplete?: string;
  inputMode?: "text" | "email" | "tel" | "numeric";
  maxLength?: number;
  required?: boolean;
  error?: string;
  className?: string;
};

export function AuthField({
  label,
  icon: Icon,
  value,
  onChange,
  id,
  name,
  type = "text",
  placeholder,
  autoComplete,
  inputMode,
  maxLength,
  required,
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
        className="mb-1.5 block text-[12.5px] font-medium text-body"
      >
        {label}
      </label>

      <div className="relative">
        <Icon
          aria-hidden
          className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-faint"
          strokeWidth={1.9}
        />
        <input
          id={fieldId}
          name={name ?? fieldId}
          type={inputType}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
          autoComplete={autoComplete}
          inputMode={inputMode}
          maxLength={maxLength}
          required={required}
          spellCheck={false}
          autoCapitalize={type === "email" ? "none" : undefined}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          className={cn(
            "h-11 w-full rounded-md border border-line bg-surface-input pr-3 pl-10 text-[13.5px] text-foreground transition-colors outline-none placeholder:text-faint focus:border-brand-strong/50 focus:bg-panel focus:ring-2 focus:ring-brand/12",
            isPassword && "pr-11",
            error &&
              "border-negative/50 bg-negative/[0.04] focus:border-negative focus:ring-negative/15"
          )}
        />

        {isPassword && (
          <button
            type="button"
            onClick={() => setVisible((current) => !current)}
            aria-label={visible ? "Hide password" : "Show password"}
            aria-pressed={visible}
            className="absolute top-1/2 right-2 grid size-8 -translate-y-1/2 place-items-center rounded-sm text-faint transition-colors hover:bg-surface-hover hover:text-body focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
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
          className="mt-1.5 text-[12px] font-medium text-negative"
        >
          {error}
        </p>
      )}
    </div>
  );
}