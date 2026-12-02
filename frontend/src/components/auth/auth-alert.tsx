import { cn } from "@/lib/utils";

type AuthAlertProps = {
  tone?: "error" | "success";
  children: React.ReactNode;
  className?: string;
};

export function AuthAlert({
  tone = "error",
  children,
  className,
}: AuthAlertProps) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn(
        "rounded-lg border px-3.5 py-3 text-[12.5px] leading-relaxed",
        tone === "error"
          ? "border-red-200 bg-red-50 text-red-600"
          : "border-[#d8edaa] bg-[#f4fbe3] text-[#48640c]",
        className
      )}
    >
      {children}
    </div>
  );
}
