"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  ArrowLeft,
  Download,
  FileImage,
  FileText,
  Loader2,
  MessageSquareText,
  Save,
  Search,
  ShieldAlert,
  Tag,
} from "lucide-react";
import { toast } from "sonner";
import { FileDropzone } from "@/components/file-dropzone";
import { PageHeading, SectionLabel } from "@/components/page-heading";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { CaseNote, CaseRecord, CaseSearch, SearchResponse } from "@/lib/types";

type CaseTab = "searches" | "notes" | "exif";
type ExifData = Record<string, unknown>;

const tabItems: { key: CaseTab; label: string; icon: typeof Search }[] = [
  { key: "searches", label: "Searches & matches", icon: Search },
  { key: "notes", label: "Investigator notes", icon: MessageSquareText },
  { key: "exif", label: "EXIF metadata", icon: FileImage },
];

export default function CaseDetailPage() {
  const params = useParams<{ id: string }>();
  const [caseRecord, setCaseRecord] = useState<CaseRecord | null>(null);
  const [searches, setSearches] = useState<{ summary: CaseSearch; detail: SearchResponse | null }[]>([]);
  const [notes, setNotes] = useState<CaseNote[]>([]);
  const [tab, setTab] = useState<CaseTab>("searches");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState("open");
  const [note, setNote] = useState("");
  const [exifFile, setExifFile] = useState<File | null>(null);
  const [exif, setExif] = useState<ExifData | null>(null);
  const [tagValues, setTagValues] = useState<Record<string, string>>({});
  const [tagReasons, setTagReasons] = useState<Record<string, string>>({});
  const [tagging, setTagging] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [record, searchRows, noteRows] = await Promise.all([
        api<CaseRecord>(`/cases/${params.id}`),
        api<CaseSearch[]>(`/cases/${params.id}/searches`),
        api<CaseNote[]>(`/cases/${params.id}/notes`),
      ]);
      setCaseRecord(record);
      setTitle(record.title);
      setDescription(record.description || "");
      setStatus(record.status);
      setNotes(noteRows);
      const details = await Promise.all(
        searchRows.map(async (summary) => {
          try {
            return { summary, detail: await api<SearchResponse>(`/search/${summary.search_id}`) };
          } catch {
            return { summary, detail: null };
          }
        }),
      );
      setSearches(details);
    } finally {
      setLoading(false);
    }
  }, [params.id]);

  useEffect(() => {
    void load().catch(() => undefined);
  }, [load]);

  async function updateCase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      const updated = await api<CaseRecord>(`/cases/${params.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          title: title.trim(),
          description: description.trim() || null,
          status,
        }),
      });
      setCaseRecord(updated);
      toast.success("Case details updated.");
    } finally {
      setBusy(false);
    }
  }

  async function addNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!note.trim()) return;
    setBusy(true);
    try {
      const created = await api<CaseNote>(`/cases/${params.id}/notes`, {
        method: "POST",
        body: JSON.stringify({ content: note.trim() }),
      });
      setNotes((items) => [...items, created]);
      setNote("");
      toast.success("Note added to the case.");
    } finally {
      setBusy(false);
    }
  }

  async function tagResult(resultId: string) {
    setTagging(resultId);
    try {
      await api(`/cases/results/${resultId}/tag`, {
        method: "PATCH",
        body: JSON.stringify({
          tag: tagValues[resultId] || "uncertain",
          reason: tagReasons[resultId] || null,
        }),
      });
      toast.success("Match tag updated.");
    } finally {
      setTagging(null);
    }
  }

  async function exportPdf() {
    setBusy(true);
    try {
      const blob = await api<Blob>(`/cases/${params.id}/report.pdf`);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `case_${params.id}.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } finally {
      setBusy(false);
    }
  }

  async function extractExif() {
    if (!exifFile) return;
    setBusy(true);
    try {
      const body = new FormData();
      body.append("file", exifFile);
      setExif(await api<ExifData>("/cases/exif", { method: "POST", body }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="animate-fade-up">
      <Link href="/cases" className="mb-5 inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to cases
      </Link>
      {loading ? (
        <div className="flex justify-center py-24"><Loader2 className="h-6 w-6 animate-spin text-primary" /></div>
      ) : !caseRecord ? (
        <p className="py-16 text-center text-sm text-muted-foreground">Case not found.</p>
      ) : (
        <>
          <PageHeading
            eyebrow="Case management / Investigation file"
            title={caseRecord.title}
            description={caseRecord.description || "No case description has been added."}
            actions={
              <Button variant="secondary" onClick={() => void exportPdf()} disabled={busy}>
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                Export PDF
              </Button>
            }
          />

          <Card className="mb-5">
            <CardContent className="p-5">
              <form className="grid gap-4 lg:grid-cols-[1fr_1.4fr_180px_auto]" onSubmit={updateCase}>
                <label className="space-y-2 text-xs font-semibold">
                  Case title
                  <Input value={title} onChange={(event) => setTitle(event.target.value)} required maxLength={255} />
                </label>
                <label className="space-y-2 text-xs font-semibold">
                  Description
                  <Input value={description} onChange={(event) => setDescription(event.target.value)} />
                </label>
                <label className="space-y-2 text-xs font-semibold">
                  Status
                  <select
                    className="h-11 w-full rounded-lg border border-input bg-background px-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                    value={status}
                    onChange={(event) => setStatus(event.target.value)}
                  >
                    <option value="open">Open</option>
                    <option value="closed">Closed</option>
                    <option value="archived">Archived</option>
                  </select>
                </label>
                <div className="flex items-end">
                  <Button className="w-full" variant="secondary" disabled={busy}>
                    <Save className="h-4 w-4" /> Save changes
                  </Button>
                </div>
              </form>
              <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-border/70 pt-4 text-xs text-muted-foreground">
                <Badge>{caseRecord.status}</Badge>
                <span>Created {new Date(caseRecord.created_at).toLocaleDateString()}</span>
                <span className="font-mono">ID {caseRecord.id}</span>
              </div>
            </CardContent>
          </Card>

          <div className="mb-5 flex flex-wrap gap-2 border-b border-border/70 pb-3">
            {tabItems.map(({ key, label, icon: Icon }) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition ${
                  tab === key ? "bg-primary/10 text-primary" : "text-muted-foreground hover:bg-muted/70"
                }`}
              >
                <Icon className="h-4 w-4" /> {label}
              </button>
            ))}
          </div>

          {tab === "searches" && (
            <div className="space-y-4">
              <div className="flex items-end justify-between">
                <div>
                  <SectionLabel>Case activity</SectionLabel>
                  <h2 className="mt-1 text-lg font-semibold">Attached searches</h2>
                </div>
                <span className="text-xs text-muted-foreground">{searches.length} searches</span>
              </div>
              {searches.length ? searches.map(({ summary, detail }) => (
                <Card key={summary.search_id}>
                  <CardHeader className="flex flex-row items-center justify-between border-b border-border/60">
                    <div className="min-w-0">
                      <p className="truncate font-mono text-xs">{summary.search_id}</p>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {new Date(summary.created_at).toLocaleString()} · threshold {summary.threshold.toFixed(2)}
                      </p>
                    </div>
                    <Badge>{summary.status}</Badge>
                  </CardHeader>
                  <CardContent className="space-y-3 pt-4">
                    {!detail ? (
                      <p className="text-sm text-muted-foreground">Search details are unavailable.</p>
                    ) : detail.results.length ? detail.results.map((match) => (
                      <div key={`${summary.search_id}-${match.rank}`} className="rounded-xl border border-border/70 bg-background/40 p-4">
                        <div className="flex flex-wrap items-center justify-between gap-3">
                          <div>
                            <p className="text-sm font-semibold">{match.rank}. {match.name}</p>
                            <p className="mt-1 text-xs text-muted-foreground">
                              {match.source} · {match.consent_status.replaceAll("_", " ")}
                            </p>
                          </div>
                          <div className="flex items-center gap-3">
                            <Badge>{match.confidence}</Badge>
                            <span className="font-mono text-sm font-bold text-primary">
                              {(match.score * 100).toFixed(1)}%
                            </span>
                          </div>
                        </div>
                        {match.result_id ? (
                          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border/60 pt-3">
                            <Tag className="h-4 w-4 text-muted-foreground" />
                            <select
                              className="h-9 rounded-lg border border-input bg-background px-2 text-xs"
                              value={tagValues[match.result_id] || match.tag || "uncertain"}
                              onChange={(event) => setTagValues((value) => ({ ...value, [match.result_id!]: event.target.value }))}
                            >
                              <option value="confirmed">Confirmed</option>
                              <option value="rejected">Rejected</option>
                              <option value="uncertain">Uncertain</option>
                            </select>
                            <Input
                              className="h-9 min-w-[180px] flex-1 text-xs"
                              value={tagReasons[match.result_id] ?? match.tag_reason ?? ""}
                              onChange={(event) => setTagReasons((value) => ({ ...value, [match.result_id!]: event.target.value }))}
                              placeholder="Reasoning (optional)"
                            />
                            <Button size="sm" variant="secondary" onClick={() => void tagResult(match.result_id!)} disabled={tagging === match.result_id}>
                              {tagging === match.result_id && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                              Save tag
                            </Button>
                          </div>
                        ) : (
                          <div className="mt-3 flex items-start gap-2 rounded-lg bg-amber-500/5 p-3 text-xs text-muted-foreground">
                            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                            This API response does not include a result ID, so the match cannot be tagged from this view.
                          </div>
                        )}
                      </div>
                    )) : (
                      <p className="py-3 text-sm text-muted-foreground">
                        {detail.message || "No candidate matches returned."}
                      </p>
                    )}
                  </CardContent>
                </Card>
              )) : (
                <Card>
                  <CardContent className="flex flex-col items-center py-14 text-center">
                    <Search className="h-6 w-6 text-muted-foreground/60" />
                    <p className="mt-3 font-semibold">No searches attached</p>
                    <p className="mt-1 text-sm text-muted-foreground">
                      Start a face search and select this case to attach it.
                    </p>
                    <Button className="mt-4" variant="secondary" size="sm" asChild>
                      <Link href="/search">Open face search</Link>
                    </Button>
                  </CardContent>
                </Card>
              )}
            </div>
          )}

          {tab === "notes" && (
            <div className="grid gap-5 lg:grid-cols-[1.25fr_.75fr]">
              <Card>
                <CardHeader className="border-b border-border/60">
                  <SectionLabel>Case chronology</SectionLabel>
                  <CardTitle className="mt-2">Investigator notes</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3 pt-4">
                  {notes.length ? notes.map((item) => (
                    <article key={item.id} className="rounded-xl border border-border/70 bg-background/40 p-4">
                      <p className="whitespace-pre-wrap text-sm leading-relaxed">{item.content}</p>
                      <p className="mt-3 border-t border-border/60 pt-2 text-[11px] text-muted-foreground">
                        {new Date(item.created_at).toLocaleString()}
                      </p>
                    </article>
                  )) : (
                    <div className="py-10 text-center text-sm text-muted-foreground">No notes have been added to this case.</div>
                  )}
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <SectionLabel>Documentation</SectionLabel>
                  <CardTitle className="mt-2">Add a note</CardTitle>
                </CardHeader>
                <CardContent>
                  <form className="space-y-3" onSubmit={addNote}>
                    <textarea
                      className="min-h-36 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                      value={note}
                      onChange={(event) => setNote(event.target.value)}
                      placeholder="Record observations, decisions, or next steps..."
                      required
                    />
                    <Button className="w-full" disabled={busy || !note.trim()}>
                      {busy && <Loader2 className="h-4 w-4 animate-spin" />}
                      <MessageSquareText className="h-4 w-4" /> Add to case timeline
                    </Button>
                  </form>
                </CardContent>
              </Card>
            </div>
          )}

          {tab === "exif" && (
            <div className="grid gap-5 lg:grid-cols-[.8fr_1.2fr]">
              <Card>
                <CardHeader>
                  <SectionLabel>Image metadata</SectionLabel>
                  <CardTitle className="mt-2">EXIF extraction</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    Extract available device, timestamp, and location metadata from an image. Metadata may be incomplete or altered.
                  </p>
                  <FileDropzone file={exifFile} onChange={setExifFile} />
                  <Button className="w-full" onClick={() => void extractExif()} disabled={!exifFile || busy}>
                    {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" />}
                    Extract metadata
                  </Button>
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="border-b border-border/60">
                  <SectionLabel>Extracted values</SectionLabel>
                  <CardTitle className="mt-2">Metadata table</CardTitle>
                </CardHeader>
                <CardContent className="pt-4">
                  {exif ? (
                    Object.keys(exif).length ? (
                      <div className="overflow-hidden rounded-xl border border-border">
                        {Object.entries(exif).map(([key, value]) => (
                          <div key={key} className="grid grid-cols-[minmax(120px,.5fr)_1fr] gap-3 border-b border-border/60 px-4 py-3 last:border-0">
                            <span className="break-words text-xs font-semibold capitalize text-muted-foreground">{key.replaceAll("_", " ")}</span>
                            <span className="break-all text-xs">{typeof value === "object" ? JSON.stringify(value) : String(value ?? "—")}</span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="py-10 text-center text-sm text-muted-foreground">No EXIF metadata found.</p>
                    )
                  ) : (
                    <div className="flex min-h-[220px] flex-col items-center justify-center text-center">
                      <FileImage className="h-7 w-7 text-muted-foreground/50" />
                      <p className="mt-3 text-sm font-medium">No metadata to show</p>
                      <p className="mt-1 text-xs text-muted-foreground">Upload an image to extract its available EXIF fields.</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          )}
        </>
      )}
    </div>
  );
}
