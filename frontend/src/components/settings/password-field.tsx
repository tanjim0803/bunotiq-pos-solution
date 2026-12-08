"use client";

import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { TextField } from "@/components/settings/form-controls";

type PasswordFieldProps = {
  label: string;
  placeholder?: string;
  autoComplete?: string;
  /** The field's value. */
  value: string;
  /** Called on every keystroke. */
  onChange: (value: string) => void;
};

export function PasswordField({
  label,
  placeholder,
  autoComplete,
  value,
  onChange,
}: PasswordFieldProps) {
  const [visible, setVisible] = useState(false);

  return (
    <TextField
      label={label}
      type={visible ? "text" : "password"}
      placeholder={placeholder}
      autoComplete={autoComplete}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      maxLength={128}
      trailing={
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          aria-label={visible ? `Hide ${label}` : `Show ${label}`}
          aria-pressed={visible}
          className="grid size-8 place-items-center rounded-sm text-faint transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/40"
        >
          {visible ? (
            <EyeOff className="size-[15px]" strokeWidth={1.9} />
          ) : (
            <Eye className="size-[15px]" strokeWidth={1.9} />
          )}
        </button>
      }
    />
  );
}
