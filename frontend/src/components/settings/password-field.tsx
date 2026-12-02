"use client";

import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { TextField } from "@/components/settings/form-controls";

type PasswordFieldProps = {
  label: string;
  placeholder?: string;
  autoComplete?: string;
};

export function PasswordField({
  label,
  placeholder,
  autoComplete,
}: PasswordFieldProps) {
  const [visible, setVisible] = useState(false);

  return (
    <TextField
      label={label}
      type={visible ? "text" : "password"}
      placeholder={placeholder}
      autoComplete={autoComplete}
      trailing={
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          aria-label={visible ? `Hide ${label}` : `Show ${label}`}
          className="grid size-9 place-items-center rounded-md text-faint transition-colors hover:text-foreground"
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
