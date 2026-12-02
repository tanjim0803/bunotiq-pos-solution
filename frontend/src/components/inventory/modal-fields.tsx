"use client";

import { useId } from "react";
import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";
import { ChevronDown, Upload } from "lucide-react";
import { cn } from "@/lib/utils";
import { ActionButton } from "@/components/inventory/action-button";

/**
 * Micro label used above every field inside the inventory dialogs. The design
 * renders these in the brand green rather than plain grey.
 */
const labelClass =
  "mb-1.5 block text-[11px] font-medium tracking-[0.01em] text-brand-strong";

/**
 * The dialog text inputs use a solid light surface even in dark mode — this is
 * an intentional choice in the design and keeps the fields high contrast.
 */
const inputClass =
  "h-10 w-full rounded-lg border border-line bg-white px-3 text-[13px] text-[#131b17] shadow-sm transition-colors placeholder:text-[#8a938f] focus:border-brand-strong/60 focus:ring-2 focus:ring-brand/20 focus:outline-none";

/**
 * Selects, unlike the text inputs, sit flush with the dialog surface and use
 * the regular foreground text colour.
 */
const selectClass =
  "h-10 w-full cursor-pointer appearance-none rounded-lg border border-line bg-panel pr-9 pl-3 text-[13px] text-strong transition-colors focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none";

function FieldLabel({
  htmlFor,
  children,
}: {
  htmlFor?: string;
  children: ReactNode;
}) {
  return (
    <label htmlFor={htmlFor} className={labelClass}>
      {children}
    </label>
  );
}

type TextFieldProps = {
  label?: string;
  className?: string;
} & InputHTMLAttributes<HTMLInputElement>;

export function TextField({ label, className, id, ...props }: TextFieldProps) {
  const autoId = useId();
  const fieldId = id ?? autoId;

  return (
    <div className={cn("min-w-0", className)}>
      {label ? <FieldLabel htmlFor={fieldId}>{label}</FieldLabel> : null}
      <input id={fieldId} className={inputClass} {...props} />
    </div>
  );
}

type TextAreaFieldProps = {
  label?: string;
  className?: string;
} & TextareaHTMLAttributes<HTMLTextAreaElement>;

export function TextAreaField({
  label,
  className,
  id,
  rows = 3,
  ...props
}: TextAreaFieldProps) {
  const autoId = useId();
  const fieldId = id ?? autoId;

  return (
    <div className={cn("min-w-0", className)}>
      {label ? <FieldLabel htmlFor={fieldId}>{label}</FieldLabel> : null}
      <textarea
        id={fieldId}
        rows={rows}
        className={cn(
          inputClass,
          "h-auto min-h-[92px] resize-none py-2.5 leading-relaxed"
        )}
        {...props}
      />
    </div>
  );
}

type SelectOption = {
  value: string;
  label: string;
};

type SelectFieldProps = {
  label: string;
  options: SelectOption[];
  /** Shown as a disabled, pre-selected option so the field reads as a prompt. */
  placeholder?: string;
  className?: string;
} & SelectHTMLAttributes<HTMLSelectElement>;

export function SelectField({
  label,
  options,
  placeholder,
  className,
  id,
  defaultValue = "",
  ...props
}: SelectFieldProps) {
  const autoId = useId();
  const fieldId = id ?? autoId;

  return (
    <div className={cn("min-w-0", className)}>
      <FieldLabel htmlFor={fieldId}>{label}</FieldLabel>
      <div className="relative">
        <select
          id={fieldId}
          defaultValue={defaultValue}
          className={selectClass}
          {...props}
        >
          {placeholder ? (
            <option value="" disabled>
              {placeholder}
            </option>
          ) : null}
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDown
          className="pointer-events-none absolute top-1/2 right-3 size-3.5 -translate-y-1/2 text-faint"
          strokeWidth={2}
        />
      </div>
    </div>
  );
}

type ImageUploadFieldProps = {
  label: string;
  description: string;
  buttonLabel?: string;
  className?: string;
};

export function ImageUploadField({
  label,
  description,
  buttonLabel = "Choose Image",
  className,
}: ImageUploadFieldProps) {
  return (
    <div className={cn("flex items-center gap-4", className)}>
      <div className="grid size-[72px] shrink-0 place-items-center rounded-xl border border-dashed border-line-strong bg-surface-soft text-faint">
        <Upload className="size-5" strokeWidth={1.7} />
      </div>
      <div className="min-w-0">
        <p className="text-[11.5px] font-medium text-brand-strong">{label}</p>
        <p className="mt-1 text-[12px] text-muted-foreground">{description}</p>
        <ActionButton variant="secondary" size="sm" className="mt-2.5">
          <Upload className="size-3.5" strokeWidth={2} />
          {buttonLabel}
        </ActionButton>
      </div>
    </div>
  );
}

type CheckboxFieldProps = {
  label: string;
  defaultChecked?: boolean;
};

export function CheckboxField({
  label,
  defaultChecked,
}: CheckboxFieldProps) {
  return (
    <label className="flex cursor-pointer items-center gap-2.5 text-[12.5px] font-medium text-brand-strong">
      <input
        type="checkbox"
        defaultChecked={defaultChecked}
        className="size-4 rounded-[5px] border border-line-strong bg-white accent-brand-strong"
      />
      {label}
    </label>
  );
}
