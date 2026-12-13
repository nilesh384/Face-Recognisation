import type { PersonDetails } from "@/lib/types";

export function cleanPersonDetails(details: PersonDetails): PersonDetails {
  const cleanValue = (value: unknown): unknown => {
    if (typeof value === "string") return value.trim() || undefined;
    if (typeof value === "number" && !Number.isFinite(value)) return undefined;
    if (Array.isArray(value)) {
      const items = value.map(cleanValue).filter((item) => item !== undefined);
      return items.length ? items : undefined;
    }
    if (value && typeof value === "object") {
      const entries = Object.entries(value as Record<string, unknown>)
        .map(([key, item]) => [key.trim(), cleanValue(item)] as const)
        .filter(([key, item]) => key && item !== undefined);
      return entries.length ? Object.fromEntries(entries) : undefined;
    }
    return value === null || value === undefined ? undefined : value;
  };

  return Object.fromEntries(
    Object.entries(details)
      .map(([key, value]) => [key, cleanValue(value)] as const)
      .filter(([, value]) => value !== undefined),
  ) as PersonDetails;
}

export function changedPersonDetails(
  previous: PersonDetails,
  current: PersonDetails,
): Record<string, unknown> {
  const changed: Record<string, unknown> = {};
  const keys = new Set([...Object.keys(previous), ...Object.keys(current)]);

  for (const key of keys) {
    const before = previous[key as keyof PersonDetails];
    const after = current[key as keyof PersonDetails];
    if (JSON.stringify(before) === JSON.stringify(after)) continue;
    changed[key] =
      after === undefined || after === null ||
      (typeof after === "string" && !after.trim())
        ? null
        : after;
  }
  return changed;
}
