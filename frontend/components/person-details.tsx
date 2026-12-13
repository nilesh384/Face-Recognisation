"use client";

import { useState, type ChangeEvent, type KeyboardEvent } from "react";
import { Plus, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { PersonDetails } from "@/lib/types";

export { cleanPersonDetails } from "@/lib/person-details";

type KeyValueRow = { key: string; value: string };

const textareaClassName =
  "min-h-24 w-full rounded-lg border border-input bg-background/70 px-3 py-2 text-sm text-foreground shadow-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50";

function toRows(values?: Record<string, unknown>): KeyValueRow[] {
  return Object.entries(values ?? {}).map(([key, value]) => ({
    key,
    value: typeof value === "string" ? value : JSON.stringify(value),
  }));
}

function rowsToRecord(rows: KeyValueRow[]) {
  return Object.fromEntries(
    rows
      .filter((row) => row.key.trim() && row.value.trim())
      .map((row) => [row.key.trim(), row.value.trim()]),
  );
}

function nonnegativeNumber(raw: string): number | undefined {
  if (!raw) return undefined;
  const value = Number(raw);
  return Number.isFinite(value) && value >= 0 ? value : undefined;
}

export function PersonDetailsForm({
  value,
  onChange,
  disabled = false,
}: {
  value: PersonDetails;
  onChange: (value: PersonDetails) => void;
  disabled?: boolean;
}) {
  const [aliasInput, setAliasInput] = useState("");
  const [idRows, setIdRows] = useState(() => toRows(value.id_numbers));
  const [extraRows, setExtraRows] = useState(() => toRows(value.extra));

  function setField<K extends keyof PersonDetails>(
    key: K,
    fieldValue: PersonDetails[K],
  ) {
    onChange({ ...value, [key]: fieldValue });
  }

  function setStringField(
    key: keyof Pick<
      PersonDetails,
      | "dob"
      | "nationality"
      | "gender"
      | "eye_color"
      | "hair_color"
      | "address"
      | "phone"
      | "email"
      | "occupation"
      | "organization"
      | "notes"
    >,
    event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>,
  ) {
    setField(key, event.target.value);
  }

  function addAlias(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key !== "Enter") return;
    event.preventDefault();
    const alias = aliasInput.trim();
    if (!alias) return;
    if ((value.aliases ?? []).some((item) => item.toLowerCase() === alias.toLowerCase())) {
      setAliasInput("");
      return;
    }
    setField("aliases", [...(value.aliases ?? []), alias]);
    setAliasInput("");
  }

  function updateRows(
    rows: KeyValueRow[],
    setRows: (rows: KeyValueRow[]) => void,
    key: "id_numbers" | "extra",
    index: number,
    field: keyof KeyValueRow,
    nextValue: string,
  ) {
    const nextRows = rows.map((row, rowIndex) =>
      rowIndex === index ? { ...row, [field]: nextValue } : row,
    );
    setRows(nextRows);
    setField(key, rowsToRecord(nextRows));
  }

  function removeRow(
    rows: KeyValueRow[],
    setRows: (rows: KeyValueRow[]) => void,
    key: "id_numbers" | "extra",
    index: number,
  ) {
    const nextRows = rows.filter((_, rowIndex) => rowIndex !== index);
    setRows(nextRows);
    setField(key, rowsToRecord(nextRows));
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="space-y-2 text-sm font-medium">
          DOB
          <Input
            type="date"
            value={value.dob ?? ""}
            onChange={(event) => setStringField("dob", event)}
            disabled={disabled}
          />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Nationality
          <Input value={value.nationality ?? ""} onChange={(event) => setStringField("nationality", event)} disabled={disabled} />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Gender
          <Input value={value.gender ?? ""} onChange={(event) => setStringField("gender", event)} disabled={disabled} />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Occupation
          <Input value={value.occupation ?? ""} onChange={(event) => setStringField("occupation", event)} disabled={disabled} />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Organization
          <Input value={value.organization ?? ""} onChange={(event) => setStringField("organization", event)} disabled={disabled} />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Height (cm)
          <Input
            type="number"
            min="0"
            step="any"
            value={value.height_cm ?? ""}
            onChange={(event) => setField("height_cm", nonnegativeNumber(event.target.value))}
            disabled={disabled}
          />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Weight (kg)
          <Input
            type="number"
            min="0"
            step="any"
            value={value.weight_kg ?? ""}
            onChange={(event) => setField("weight_kg", nonnegativeNumber(event.target.value))}
            disabled={disabled}
          />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Eye color
          <Input value={value.eye_color ?? ""} onChange={(event) => setStringField("eye_color", event)} disabled={disabled} />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Hair color
          <Input value={value.hair_color ?? ""} onChange={(event) => setStringField("hair_color", event)} disabled={disabled} />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Address
          <Input value={value.address ?? ""} onChange={(event) => setStringField("address", event)} disabled={disabled} />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Phone
          <Input type="tel" value={value.phone ?? ""} onChange={(event) => setStringField("phone", event)} disabled={disabled} />
        </label>
        <label className="space-y-2 text-sm font-medium">
          Email
          <Input type="email" value={value.email ?? ""} onChange={(event) => setStringField("email", event)} disabled={disabled} />
        </label>
      </div>

      <div className="space-y-2">
        <label htmlFor="person-alias-input" className="text-sm font-medium">Aliases</label>
        <Input
          id="person-alias-input"
          value={aliasInput}
          onChange={(event) => setAliasInput(event.target.value)}
          onKeyDown={addAlias}
          placeholder="Type an alias and press Enter"
          disabled={disabled}
        />
        <div className="flex flex-wrap gap-2">
          {(value.aliases ?? []).map((alias) => (
            <Badge key={alias} className="gap-1 normal-case">
              {alias}
              <button
                type="button"
                aria-label={`Remove alias ${alias}`}
                onClick={() => setField("aliases", (value.aliases ?? []).filter((item) => item !== alias))}
                disabled={disabled}
                className="rounded-full hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <X className="h-3 w-3" />
              </button>
            </Badge>
          ))}
        </div>
      </div>

      <KeyValueEditor
        title="ID Numbers"
        rows={idRows}
        setRows={setIdRows}
        field="id_numbers"
        updateRows={updateRows}
        removeRow={removeRow}
        disabled={disabled}
      />

      <label className="block space-y-2 text-sm font-medium">
        Notes
        <textarea
          className={textareaClassName}
          value={value.notes ?? ""}
          onChange={(event) => setStringField("notes", event)}
          disabled={disabled}
        />
      </label>

      <KeyValueEditor
        title="Extra fields"
        rows={extraRows}
        setRows={setExtraRows}
        field="extra"
        updateRows={updateRows}
        removeRow={removeRow}
        disabled={disabled}
      />
    </div>
  );
}

function KeyValueEditor({
  title,
  rows,
  setRows,
  field,
  updateRows,
  removeRow,
  disabled,
}: {
  title: string;
  rows: KeyValueRow[];
  setRows: (rows: KeyValueRow[]) => void;
  field: "id_numbers" | "extra";
  updateRows: (
    rows: KeyValueRow[],
    setRows: (rows: KeyValueRow[]) => void,
    key: "id_numbers" | "extra",
    index: number,
    field: keyof KeyValueRow,
    nextValue: string,
  ) => void;
  removeRow: (
    rows: KeyValueRow[],
    setRows: (rows: KeyValueRow[]) => void,
    key: "id_numbers" | "extra",
    index: number,
  ) => void;
  disabled: boolean;
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-medium">{title}</p>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => setRows([...rows, { key: "", value: "" }])}
          disabled={disabled}
        >
          <Plus className="h-3.5 w-3.5" /> Add row
        </Button>
      </div>
      {rows.length > 0 && (
        <div className="space-y-2">
          <div className="grid grid-cols-[1fr_1fr_2rem] gap-2 text-xs text-muted-foreground">
            <span>{field === "id_numbers" ? "Type" : "Field"}</span>
            <span>Value</span>
            <span className="sr-only">Actions</span>
          </div>
          {rows.map((row, index) => (
            <div key={`${field}-${index}`} className="grid grid-cols-[1fr_1fr_2rem] items-center gap-2">
              <Input
                aria-label={`${title} ${field === "id_numbers" ? "type" : "field"} ${index + 1}`}
                value={row.key}
                onChange={(event) =>
                  updateRows(rows, setRows, field, index, "key", event.target.value)
                }
                disabled={disabled}
              />
              <Input
                aria-label={`${title} value ${index + 1}`}
                value={row.value}
                onChange={(event) =>
                  updateRows(rows, setRows, field, index, "value", event.target.value)
                }
                disabled={disabled}
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="h-8 w-8"
                aria-label={`Remove ${title} row ${index + 1}`}
                onClick={() => removeRow(rows, setRows, field, index)}
                disabled={disabled}
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function displayValue(value: unknown): string {
  if (typeof value === "string") return value;
  if (value === null || value === undefined) return "";
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

function hasValue(value: unknown): boolean {
  if (typeof value === "string") return Boolean(value.trim());
  if (Array.isArray(value)) return value.some(hasValue);
  if (value && typeof value === "object") {
    return Object.values(value as Record<string, unknown>).some(hasValue);
  }
  return value !== null && value !== undefined;
}

function KeyValueTable({
  title,
  values,
}: {
  title: string;
  values?: Record<string, unknown>;
}) {
  const entries = Object.entries(values ?? {}).filter(([, value]) => hasValue(value));
  if (!entries.length) return null;

  return (
    <div className="space-y-2">
      <h4 className="text-xs font-semibold text-muted-foreground">{title}</h4>
      <div className="overflow-hidden rounded-lg border border-border">
        <table className="w-full text-left text-sm">
          <thead className="bg-muted/40 text-xs text-muted-foreground">
            <tr>
              <th className="px-3 py-2 font-medium">Type</th>
              <th className="px-3 py-2 font-medium">Value</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {entries.map(([key, value]) => (
              <tr key={key}>
                <th scope="row" className="px-3 py-2 font-medium">{key}</th>
                <td className="break-all px-3 py-2 text-muted-foreground">{displayValue(value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function PersonDetailsView({ details }: { details?: PersonDetails | null }) {
  const fields: [string, unknown][] = [
    ["DOB", details?.dob],
    ["Nationality", details?.nationality],
    ["Gender", details?.gender],
    ["Occupation", details?.occupation],
    ["Organization", details?.organization],
    ["Height", details?.height_cm === undefined ? undefined : `${details.height_cm} cm`],
    ["Weight", details?.weight_kg === undefined ? undefined : `${details.weight_kg} kg`],
    ["Eye color", details?.eye_color],
    ["Hair color", details?.hair_color],
    ["Address", details?.address],
    ["Phone", details?.phone],
    ["Email", details?.email],
  ];
  const populatedFields = fields.filter(([, value]) => hasValue(value));
  const aliases = (details?.aliases ?? []).filter((alias) => alias.trim());
  const hasDetails =
    populatedFields.length > 0 ||
    aliases.length > 0 ||
    hasValue(details?.id_numbers) ||
    hasValue(details?.extra) ||
    hasValue(details?.notes);

  if (!hasDetails) {
    return <p className="text-sm text-muted-foreground">No details on record</p>;
  }

  return (
    <div className="space-y-5">
      {populatedFields.length > 0 && (
        <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
          {populatedFields.map(([label, value]) => (
            <div key={label} className="space-y-1">
              <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
              <dd className="break-words text-sm">{displayValue(value)}</dd>
            </div>
          ))}
        </dl>
      )}
      {aliases.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-xs font-semibold text-muted-foreground">Aliases</h4>
          <div className="flex flex-wrap gap-2">
            {aliases.map((alias) => <Badge key={alias} className="normal-case">{alias}</Badge>)}
          </div>
        </div>
      )}
      <KeyValueTable title="ID Numbers" values={details?.id_numbers} />
      {hasValue(details?.notes) && (
        <div className="space-y-1">
          <h4 className="text-xs font-semibold text-muted-foreground">Notes</h4>
          <p className="whitespace-pre-wrap break-words text-sm">{details?.notes}</p>
        </div>
      )}
      <KeyValueTable title="Extra" values={details?.extra} />
    </div>
  );
}
