"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowDownRight, ArrowUpRight, BadgeCheck, ChevronDown, Fingerprint, Loader2, Search, ShieldAlert, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { FileDropzone } from "@/components/file-dropzone";
import { PersonDetailsView } from "@/components/person-details";
import { SearchThumbnail } from "@/components/search-thumbnail";
import { PageHeading, SectionLabel } from "@/components/page-heading";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { CaseList, CaseRecord, SearchResponse } from "@/lib/types";

export default function SearchPage() {
  const [file, setFile] = useState<File | null>(null);
  const [cases, setCases] = useState<CaseRecord[]>([]);
  const [selectedCase, setSelectedCase] = useState("");
  const [savedCase, setSavedCase] = useState("");
  const [faceIndex, setFaceIndex] = useState(0);
  const [topK, setTopK] = useState(10);
  const [threshold, setThreshold] = useState(0.45);
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [expandedResultId, setExpandedResultId] = useState<string | null>(null);

  useEffect(() => {
    api<CaseList>("/cases?page=1&page_size=100")
      .then((response) => setCases(response.items))
      .catch(() => undefined);
  }, []);

  async function runSearch() {
    if (!file) {
      toast.error("Choose an image before starting a search.");
      return;
    }
    setBusy(true);
    try {
      const body = new FormData();
      body.append("file", file);
      body.append("face_index", String(faceIndex));
      body.append("top_k", String(topK));
      body.append("threshold", String(threshold));
      if (selectedCase) body.append("case_id", selectedCase);
      const response = await api<SearchResponse>("/search", {
        method: "POST",
        body,
      });
      setResult(response);
      setExpandedResultId(null);
      setSavedCase(selectedCase);
      setFaceIndex(response.query_face_index);
    } finally {
      setBusy(false);
    }
  }

  async function saveToCase() {
    if (!result || !selectedCase) {
      toast.error("Select a case to attach this search.");
      return;
    }
    setSaving(true);
    try {
      await api(`/cases/${selectedCase}/searches/${result.search_id}`, {
        method: "POST",
      });
      setSavedCase(selectedCase);
      toast.success("Search attached to case.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="animate-fade-up">
      <PageHeading
        eyebrow="Gallery intelligence / Similarity search"
        title="Face search"
        description="Submit an authorized query image and review ranked gallery similarities as investigative leads—not identity confirmation."
      />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.05fr)_minmax(360px,.95fr)]">
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-4">
              <div>
                <SectionLabel>New query</SectionLabel>
                <CardTitle className="mt-2">Search the identity gallery</CardTitle>
              </div>
              <span className="rounded-xl bg-primary/10 p-2.5 text-primary">
                <Fingerprint className="h-5 w-5" />
              </span>
            </div>
          </CardHeader>
          <CardContent className="space-y-5">
            <FileDropzone file={file} onChange={(value) => {
              setFile(value);
              setResult(null);
              setFaceIndex(0);
            }} />

            {result && result.faces_detected > 1 && (
              <label className="block space-y-2 text-sm font-medium">
                Select face to search
                <select
                  className="h-11 w-full rounded-lg border border-input bg-background px-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                  value={faceIndex}
                  onChange={(event) => setFaceIndex(Number(event.target.value))}
                >
                  {Array.from({ length: result.faces_detected }, (_, index) => (
                    <option key={index} value={index}>
                      Face {index + 1}
                    </option>
                  ))}
                </select>
                <span className="block text-xs font-normal text-muted-foreground">
                  Choose a face, then run the search again to compare it.
                </span>
              </label>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <label className="space-y-2 text-sm font-medium">
                <span className="flex items-center justify-between">
                  Results to return <span className="text-primary">{topK}</span>
                </span>
                <input
                  className="w-full"
                  type="range"
                  min={1}
                  max={50}
                  value={topK}
                  onChange={(event) => setTopK(Number(event.target.value))}
                />
                <span className="flex justify-between text-[11px] font-normal text-muted-foreground">
                  <span>1 result</span>
                  <span>50 results</span>
                </span>
              </label>
              <label className="space-y-2 text-sm font-medium">
                <span className="flex items-center justify-between">
                  Similarity threshold <span className="text-primary">{threshold.toFixed(2)}</span>
                </span>
                <input
                  className="w-full"
                  type="range"
                  min={0}
                  max={1}
                  step={0.01}
                  value={threshold}
                  onChange={(event) => setThreshold(Number(event.target.value))}
                />
                <span className="flex justify-between text-[11px] font-normal text-muted-foreground">
                  <span>More candidates</span>
                  <span>Stricter match</span>
                </span>
              </label>
            </div>

            <label className="block space-y-2 text-sm font-medium">
              Attach to case <span className="font-normal text-muted-foreground">(optional)</span>
              <select
                className="h-11 w-full rounded-lg border border-input bg-background px-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                value={selectedCase}
                onChange={(event) => setSelectedCase(event.target.value)}
              >
                <option value="">No case selected</option>
                {cases.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title}
                  </option>
                ))}
              </select>
            </label>

            <div className="flex flex-col gap-3 border-t border-border pt-4 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-xs text-muted-foreground">
                Accepted: JPEG, PNG, WebP · Limit enforced by API
              </p>
              <Button onClick={() => void runSearch()} disabled={!file || busy}>
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
                {busy ? "Searching..." : result ? "Run again" : "Start face search"}
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card className="overflow-hidden">
          <CardHeader className="border-b border-border/70 bg-muted/15">
            <div className="flex items-center justify-between">
              <div>
                <SectionLabel>Search output</SectionLabel>
                <CardTitle className="mt-2">Ranked gallery leads</CardTitle>
              </div>
              {result && (
                <Badge className="normal-case">
                  {result.faces_detected} face{result.faces_detected === 1 ? "" : "s"} detected
                </Badge>
              )}
            </div>
          </CardHeader>
          <CardContent className="p-0">
            {!result ? (
              <div className="flex min-h-[360px] flex-col items-center justify-center px-8 text-center">
                <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-border bg-muted/50 text-muted-foreground">
                  <Sparkles className="h-6 w-6" />
                </div>
                <p className="font-semibold">Results will appear here</p>
                <p className="mt-2 max-w-xs text-sm text-muted-foreground">
                  Upload an image and start a search to review ranked candidates.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-border/70">
                <div className="flex flex-wrap items-center justify-between gap-3 bg-muted/15 px-5 py-4">
                  <div className="flex items-center gap-2 text-sm">
                    {result.matched ? (
                      <BadgeCheck className="h-4 w-4 text-emerald-500" />
                    ) : (
                      <ShieldAlert className="h-4 w-4 text-amber-500" />
                    )}
                    <span className="font-semibold">
                      {result.matched ? "Potential matches" : "No confident match"}
                    </span>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    Threshold {result.threshold_used.toFixed(2)}
                  </span>
                </div>

                {!result.matched ? (
                  <div className="px-5 py-10 text-center">
                    <p className="text-sm text-muted-foreground">{result.message}</p>
                    <p className="mt-2 text-xs text-muted-foreground">
                      Try a clearer image or adjust the threshold. No match is forced.
                    </p>
                  </div>
                ) : (
                  <div className="max-h-[560px] divide-y divide-border/60 overflow-y-auto">
                    {result.results.map((match, index) => (
                      <article key={`${match.identity_id}-${match.rank}`}>
                        <button
                          type="button"
                          className="flex w-full gap-4 px-5 py-4 text-left transition hover:bg-muted/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                          aria-expanded={expandedResultId === match.identity_id}
                          onClick={() =>
                            setExpandedResultId((current) =>
                              current === match.identity_id ? null : match.identity_id,
                            )
                          }
                        >
                          <div className="relative flex h-[68px] w-[68px] shrink-0 items-center justify-center overflow-hidden rounded-xl border border-border bg-muted">
                            <SearchThumbnail
                              url={match.thumbnail_url}
                              alt={`Thumbnail for ${match.name}`}
                            />
                            <span className="absolute left-1 top-1 rounded bg-background/90 px-1.5 py-0.5 text-[10px] font-bold">
                              #{match.rank}
                            </span>
                          </div>
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <h3 className="truncate text-sm font-bold">{match.name}</h3>
                              <Badge>{match.confidence}</Badge>
                            </div>
                            <p className="mt-1 truncate text-xs text-muted-foreground">
                              {match.source} · {match.consent_status.replaceAll("_", " ")}
                            </p>
                            <div className="mt-3 flex items-center justify-between">
                              <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                                {index === 0 ? (
                                  <ArrowUpRight className="h-3.5 w-3.5 text-primary" />
                                ) : (
                                  <ArrowDownRight className="h-3.5 w-3.5" />
                                )}
                                Similarity score
                              </div>
                              <span className="font-mono text-sm font-bold text-primary">
                                {(match.score * 100).toFixed(1)}%
                              </span>
                            </div>
                          </div>
                          <ChevronDown
                            className={`mt-1 h-4 w-4 shrink-0 text-muted-foreground transition-transform ${
                              expandedResultId === match.identity_id ? "rotate-180" : ""
                            }`}
                          />
                        </button>
                        {expandedResultId === match.identity_id && (
                          <div className="space-y-4 border-t border-border/60 bg-muted/10 px-5 py-4">
                            <PersonDetailsView details={match.details} />
                            <Link
                              href={`/gallery/${match.identity_id}`}
                              className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline"
                              onClick={(event) => event.stopPropagation()}
                            >
                              View full profile
                            </Link>
                          </div>
                        )}
                      </article>
                    ))}
                  </div>
                )}

                <div className="flex flex-col gap-3 bg-muted/10 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                  <p className="text-[11px] leading-relaxed text-muted-foreground">
                    Similarity scores are not probabilities. Independently verify all leads.
                  </p>
                  {selectedCase && savedCase !== selectedCase && (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => void saveToCase()}
                      disabled={saving}
                    >
                      {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                      Save search to case
                    </Button>
                  )}
                  {savedCase && savedCase === selectedCase && (
                    <Badge className="normal-case">Saved to selected case</Badge>
                  )}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
