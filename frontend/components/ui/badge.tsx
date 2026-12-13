import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

const styles: Record<string, string> = {
  high: "border-emerald-500/25 bg-emerald-500/10 text-emerald-600 dark:text-emerald-300",
  open: "border-sky-500/25 bg-sky-500/10 text-sky-600 dark:text-sky-300",
  medium:
    "border-amber-500/25 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  archived:
    "border-amber-500/25 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  low: "border-rose-500/25 bg-rose-500/10 text-rose-600 dark:text-rose-300",
  rejected: "border-rose-500/25 bg-rose-500/10 text-rose-600 dark:text-rose-300",
  closed: "border-slate-400/30 bg-slate-400/10 text-slate-500",
  confirmed:
    "border-emerald-500/25 bg-emerald-500/10 text-emerald-600 dark:text-emerald-300",
  uncertain: "border-amber-500/25 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  default: "border-border bg-muted/70 text-muted-foreground",
};

export function Badge({
  className,
  children,
  ...props
}: HTMLAttributes<HTMLSpanElement>) {
  const key = String(children ?? "").toLowerCase();
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-1 text-[11px] font-semibold capitalize tracking-wide",
        styles[key] || styles.default,
        className,
      )}
      {...props}
    >
      {children}
    </span>
  );
}
