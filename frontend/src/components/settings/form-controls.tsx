"use client";

import { useId } from "react";
import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

export const controlClass =
  "h-11 w-full rounded-md border border-line bg-surface-input px-3.5 text-[13px] text-foreground transition-colors placeholder:text-faint focus:border-brand-strong/50 focus:ring-2 focus:ring-brand/12 focus:outline-none";

export type SelectOption = {
  value: string;
  label: string;
};

function FieldLabel({
  htmlFor,
  children,
}: {
  htmlFor?: string;
  children: ReactNode;
}) {
  return (
    <label
      htmlFor={htmlFor}
      className="mb-2 block text-[12.5px] font-medium text-body"
    >
      {children}
    </label>
  );
}

function Hint({ children }: { children: ReactNode }) {
  return (
    <span className="mt-1.5 block text-[11.5px] text-faint">{children}</span>
  );
}

type TextFieldProps = {
  label: string;
  hint?: ReactNode;
  trailing?: ReactNode;
  className?: string;
  inputClassName?: string;
} & InputHTMLAttributes<HTMLInputElement>;

export function TextField({
  label,
  hint,
  trailing,
  className,
  inputClassName,
  id,
  ...props
}: TextFieldProps) {
  const autoId = useId();
  const fieldId = id ?? autoId;

  return (
    <div className={cn("min-w-0", className)}>
      <FieldLabel htmlFor={fieldId}>{label}</FieldLabel>
      <span className="relative block">
        <input
          id={fieldId}
          className={cn(controlClass, trailing && "pr-11", inputClassName)}
          {...props}
        />
        {trailing ? (
          <span className="absolute top-1/2 right-2 -translate-y-1/2">
            {trailing}
          </span>
        ) : null}
      </span>
      {hint ? <Hint>{hint}</Hint> : null}
    </div>
  );
}

type TextAreaFieldProps = {
  label: string;
  hint?: ReactNode;
  className?: string;
  inputClassName?: string;
} & TextareaHTMLAttributes<HTMLTextAreaElement>;

export function TextAreaField({
  label,
  hint,
  className,
  inputClassName,
  id,
  rows = 3,
  ...props
}: TextAreaFieldProps) {
  const autoId = useId();
  const fieldId = id ?? autoId;

  return (
    <div className={cn("min-w-0", className)}>
      <FieldLabel htmlFor={fieldId}>{label}</FieldLabel>
      <textarea
        id={fieldId}
        rows={rows}
        className={cn(
          controlClass,
          "h-auto resize-none py-2.5 leading-relaxed",
          inputClassName
        )}
        {...props}
      />
      {hint ? <Hint>{hint}</Hint> : null}
    </div>
  );
}

type SelectFieldProps = {
  label: string;
  options: SelectOption[];
  hint?: ReactNode;
  className?: string;
  inputClassName?: string;
} & SelectHTMLAttributes<HTMLSelectElement>;

export function SelectField({
  label,
  options,
  hint,
  className,
  inputClassName,
  id,
  defaultValue,
  value,
  ...props
}: SelectFieldProps) {
  const autoId = useId();
  const fieldId = id ?? autoId;

  // The select is controlled when it is given a `value` and
  // uncontrolled when it is given a `defaultValue`. Passing both is a
  // React error, so exactly one of them is applied.
  const controlled = value !== undefined;

  return (
    <div className={cn("min-w-0", className)}>
      <FieldLabel htmlFor={fieldId}>{label}</FieldLabel>
      <span className="relative block">
        <select
          id={fieldId}
          value={controlled ? value : undefined}
          defaultValue={controlled ? undefined : defaultValue}
          className={cn(
            controlClass,
            "cursor-pointer appearance-none pr-9",
            inputClassName
          )}
          {...props}
        >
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
      </span>
      {hint ? <Hint>{hint}</Hint> : null}
    </div>
  );
}

type ColorFieldProps = {
  label: string;
  defaultValue: string;
  className?: string;
};

export function ColorField({
  label,
  defaultValue,
  className,
}: ColorFieldProps) {
  const inputId = useId();

  return (
    <div className={cn("min-w-0", className)}>
      <FieldLabel htmlFor={inputId}>{label}</FieldLabel>
      <span className="flex h-11 items-center gap-2 rounded-md border border-line bg-surface-input pr-3 pl-2 focus-within:border-brand-strong/50 focus-within:ring-2 focus-within:ring-brand/12">
        <input
          type="color"
          defaultValue={defaultValue}
          aria-label={`${label} color picker`}
          className="size-7 shrink-0 cursor-pointer rounded-sm border border-line-strong bg-transparent p-0"
        />
        <input
          id={inputId}
          type="text"
          defaultValue={defaultValue}
          className="h-full min-w-0 flex-1 bg-transparent font-mono text-[12.5px] tracking-tight text-body outline-none placeholder:text-faint"
        />
      </span>
    </div>
  );
}
