"use client";

import Link from "next/link";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
} from "react";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  FileImage,
  Fingerprint,
  FolderOpen,
  ImagePlus,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeading, SectionLabel } from "@/components/page-heading";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ApiError, api, apiBaseUrl, getAccessToken } from "@/lib/api";
import { PersonDetailsForm } from "@/components/person-details";
import { cleanPersonDetails } from "@/lib/person-details";
import type {
  Identity,
  IdentityList,
  IngestJobStatus,
  IngestProgressEvent,
  IngestStartResponse,
  PersonDetails,
} from "@/lib/types";
import { readSseData } from "@/lib/sse";

type QueuedFile = {
  id: string;
  file: File;
};

type FileResult = {
  id: string;
  filename: string;
  status: "ok" | "skipped" | "error";
  reason: string;
};

const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
const allowedExtensions = /\.(jpe?g|png|webp)$/i;

function isAllowedImage(file: File) {
  return allowedTypes.has(file.type) || (!file.type && allowedExtensions.test(file.name));
}

function fileId(file: File) {
  return `${file.webkitRelativePath || file.name}:${file.size}:${file.lastModified}`;
}

function formatBytes(bytes: number) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function initialJob(
  jobId: string,
  identityId: string,
  identityName: string,
  total: number,
): IngestJobStatus {
  return {
    job_id: jobId,
    identity_id: identityId,
    identity_name: identityName,
    status: "pending",
    total,
    processed: 0,
    succeeded: 0,
    skipped: 0,
    failed: 0,
    percent: 0,
  };
}

export default function BulkIngestPage() {
  const [name, setName] = useState("");
  const [autoName, setAutoName] = useState(false);
  const [source, setSource] = useState("upload");
  const [details, setDetails] = useState<PersonDetails>({});
  const [consentStatus, setConsentStatus] = useState<
    "public_figure" | "dataset_license" | "explicit_consent"
  >("explicit_consent");
  const [useExistingIdentity, setUseExistingIdentity] = useState(false);
  const [identityQuery, setIdentityQuery] = useState("");
  const [identities, setIdentities] = useState<Identity[]>([]);
  const [selectedIdentityId, setSelectedIdentityId] = useState("");
  const [loadingIdentities, setLoadingIdentities] = useState(false);
  const [files, setFiles] = useState<QueuedFile[]>([]);
  const [dragging, setDragging] = useState(false);
  const [job, setJob] = useState<IngestJobStatus | null>(null);
  const [results, setResults] = useState<FileResult[]>([]);
  const [processing, setProcessing] = useState(false);
  const [connection, setConnection] = useState<"idle" | "connecting" | "live" | "polling">("idle");
  const [isDone, setIsDone] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const folderInputRef = useRef<HTMLInputElement>(null);
  const resultsRef = useRef<HTMLDivElement>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const [previews, setPreviews] = useState<Record<string, string>>({});

  const filteredIdentities = useMemo(() => {
    const query = identityQuery.trim().toLowerCase();
    return query
      ? identities.filter(
          (identity) =>
            identity.name.toLowerCase().includes(query) ||
            identity.source.toLowerCase().includes(query),
        )
      : identities;
  }, [identities, identityQuery]);

  useEffect(() => {
    if (!useExistingIdentity) return;
    let active = true;
    setLoadingIdentities(true);
    api<IdentityList>("/gallery/identities?page=1&page_size=200")
      .then((response) => {
        if (active) setIdentities(response.items);
      })
      .catch(() => undefined)
      .finally(() => {
        if (active) setLoadingIdentities(false);
      });
    return () => {
      active = false;
    };
  }, [useExistingIdentity]);

  useEffect(() => {
    const next: Record<string, string> = {};
    for (const queued of files) next[queued.id] = URL.createObjectURL(queued.file);
    setPreviews(next);
    return () => Object.values(next).forEach(URL.revokeObjectURL);
  }, [files]);

  useEffect(() => {
    if (resultsRef.current) {
      resultsRef.current.scrollTo({
        top: resultsRef.current.scrollHeight,
        behavior: "smooth",
      });
    }
  }, [results]);

  useEffect(
    () => () => {
      controllerRef.current?.abort();
    },
    [],
  );

  const addFiles = useCallback((selected: FileList | File[]) => {
    const candidates = Array.from(selected);
    const valid = candidates.filter(isAllowedImage);
    const rejected = candidates.length - valid.length;
    if (rejected) {
      toast.error(
        `${rejected} unsupported file${rejected === 1 ? "" : "s"} skipped. Choose JPEG, PNG, or WebP images.`,
      );
    }
    if (!valid.length) return;

    setFiles((current) => {
      const existing = new Set(current.map(({ id }) => id));
      const additions: QueuedFile[] = [];
      for (const file of valid) {
        const id = fileId(file);
        if (existing.has(id)) continue;
        existing.add(id);
        additions.push({ id, file });
      }
      return [...current, ...additions];
    });
  }, []);

  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (!processing) addFiles(event.dataTransfer.files);
  }

  function onPickFiles(event: ChangeEvent<HTMLInputElement>) {
    if (event.target.files) addFiles(event.target.files);
    event.target.value = "";
  }

  function removeFile(id: string) {
    setFiles((current) => current.filter((entry) => entry.id !== id));
  }

  const applyEvent = useCallback((event: IngestProgressEvent) => {
    setJob((current) => {
      if (!current) return current;
      return {
        ...current,
        job_id: event.job_id || current.job_id,
        identity_id: event.identity_id || current.identity_id,
        identity_name: event.identity_name || current.identity_name,
        status: event.status || current.status,
        total: event.total ?? current.total,
        processed: event.processed ?? current.processed,
        succeeded: event.succeeded ?? current.succeeded,
        skipped: event.skipped ?? current.skipped,
        failed: event.failed ?? current.failed,
        percent: event.percent ?? current.percent,
      };
    });
    if (event.type === "progress" && event.filename && event.file_status) {
      setResults((current) => [
        ...current,
        {
          id: `${event.job_id}-${event.filename}-${current.length}`,
          filename: event.filename!,
          status: event.file_status!,
          reason: event.reason || "",
        },
      ]);
    }
    if (event.type === "done") {
      setIsDone(true);
      setProcessing(false);
    }
  }, []);

  async function streamJob(
    streamUrl: string,
    controller: AbortController,
  ): Promise<boolean> {
    const token = getAccessToken();
    if (!token) throw new Error("Your session has expired.");
    const url = new URL(streamUrl, `${apiBaseUrl()}/`);
    const response = await fetch(url, {
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "text/event-stream",
      },
      cache: "no-store",
      signal: controller.signal,
    });
    if (response.status === 401) {
      window.dispatchEvent(new Event("auth:expired"));
      throw new Error("Your session has expired.");
    }
    if (!response.ok) {
      const message = await response.text();
      throw new Error(message || `Progress stream returned ${response.status}.`);
    }
    if (!response.body) throw new Error("Progress stream did not provide a response body.");

    setConnection("live");
    const reader = response.body.getReader();
    try {
      for await (const event of readSseData<IngestProgressEvent>(reader)) {
        if (controller.signal.aborted) return false;
        applyEvent(event);
        if (event.type === "done") return true;
      }
    } finally {
      reader.releaseLock();
    }
    return false;
  }

  async function pollJob(jobId: string, controller: AbortController) {
    setConnection("polling");
    while (!controller.signal.aborted) {
      try {
        const status = await api<IngestJobStatus>(`/gallery/ingest/${jobId}`, {
          silent: true,
        });
        setJob(status);
        if (status.status === "done" || status.status === "failed") {
          setIsDone(true);
          setProcessing(false);
          return;
        }
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) {
          setProcessing(false);
          return;
        }
      }
      await new Promise<void>((resolve) => {
        let timer: number;
        const finish = () => {
          controller.signal.removeEventListener("abort", onAbort);
          resolve();
        };
        const onAbort = () => {
          window.clearTimeout(timer);
          finish();
        };
        timer = window.setTimeout(finish, 2000);
        controller.signal.addEventListener("abort", onAbort, { once: true });
      });
    }
  }

  async function startIngest() {
    if (!files.length) {
      toast.error("Add at least one image to the upload queue.");
      return;
    }
    if (useExistingIdentity && !selectedIdentityId) {
      toast.error("Choose an existing identity first.");
      return;
    }
    if (!useExistingIdentity && !autoName && !name.trim()) {
      toast.error("Enter an identity name or enable auto-detect.");
      return;
    }

    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setProcessing(true);
    setIsDone(false);
    setConnection("connecting");
    setResults([]);
    setJob(null);

    try {
      const body = new FormData();
      files.forEach(({ file }) => body.append("files", file, file.name));
      body.append("name", autoName ? "auto" : name.trim());
      body.append("source", source.trim() || "upload");
      body.append("consent_status", consentStatus);
      const cleanDetails = cleanPersonDetails(details);
      if (Object.keys(cleanDetails).length > 0) {
        body.append("details", JSON.stringify(cleanDetails));
      }
      if (useExistingIdentity) body.append("identity_id", selectedIdentityId);

      const started = await api<IngestStartResponse>("/gallery/ingest", {
        method: "POST",
        body,
      });
      setJob(
        initialJob(
          started.job_id,
          started.identity_id,
          started.identity_name,
          started.total_files,
        ),
      );

      try {
        const complete = await streamJob(started.stream_url, controller);
        if (complete) return;
        if (controller.signal.aborted) return;
        throw new Error("Progress stream ended before the job completed.");
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof Error && error.message === "Your session has expired.") {
          setProcessing(false);
          return;
        }
        toast.info("Live updates unavailable. Switching to status polling.");
        await pollJob(started.job_id, controller);
      }
    } catch {
      if (!controller.signal.aborted) setProcessing(false);
    }
  }

  function resetJob() {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setJob(null);
    setResults([]);
    setFiles([]);
    setProcessing(false);
    setIsDone(false);
    setConnection("idle");
  }

  return (
    <div className="animate-fade-up">
      <PageHeading
        eyebrow="Gallery operations / Enrollment"
        title="Bulk ingest"
        description="Enroll multiple reference images into a consented gallery identity. Each accepted image contributes one usable face embedding."
      />

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,.92fr)_minmax(440px,1.08fr)]">
        <div className="space-y-5">
          <Card>
            <CardHeader>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <SectionLabel>Step 01 / Identity</SectionLabel>
                  <CardTitle className="mt-2">Configure identity</CardTitle>
                </div>
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary">
                  <Fingerprint className="h-5 w-5" />
                </span>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <label className="block space-y-2 text-sm font-medium">
                Identity name
                <Input
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder="e.g. Alex Morgan"
                  disabled={autoName || useExistingIdentity || processing}
                  required={!autoName && !useExistingIdentity}
                />
              </label>
              <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-border bg-background/40 p-3">
                <input
                  type="checkbox"
                  className="mt-0.5 h-4 w-4 accent-primary"
                  checked={autoName}
                  onChange={(event) => setAutoName(event.target.checked)}
                  disabled={useExistingIdentity || processing}
                />
                <span>
                  <span className="block text-sm font-semibold">Auto-detect from filename</span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">
                    Sends <code className="rounded bg-muted px-1">auto</code>; the API derives one identity name from the uploaded filename.
                  </span>
                </span>
              </label>

              <label className="block space-y-2 text-sm font-medium">
                Source
                <Input
                  value={source}
                  onChange={(event) => setSource(event.target.value)}
                  placeholder="upload"
                  disabled={processing || useExistingIdentity}
                />
              </label>
              <label className="block space-y-2 text-sm font-medium">
                Consent status
                <select
                  className="h-11 w-full rounded-lg border border-input bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                  value={consentStatus}
                  onChange={(event) =>
                    setConsentStatus(
                      event.target.value as
                        | "public_figure"
                        | "dataset_license"
                        | "explicit_consent",
                    )
                  }
                  disabled={processing || useExistingIdentity}
                >
                  <option value="public_figure">Public figure</option>
                  <option value="dataset_license">Dataset license</option>
                  <option value="explicit_consent">Explicit consent</option>
                </select>
              </label>

              <div className="border-t border-border/70 pt-4">
                <label className="flex cursor-pointer items-center gap-3 text-sm font-medium">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-primary"
                    checked={useExistingIdentity}
                    onChange={(event) => {
                      setUseExistingIdentity(event.target.checked);
                      setSelectedIdentityId("");
                    }}
                    disabled={processing}
                  />
                  Add to existing identity
                </label>
                {useExistingIdentity && (
                  <div className="mt-3 space-y-2">
                    <Input
                      value={identityQuery}
                      onChange={(event) => setIdentityQuery(event.target.value)}
                      placeholder="Search identities by name or source"
                      disabled={processing}
                    />
                    <select
                      className="h-11 w-full rounded-lg border border-input bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                      value={selectedIdentityId}
                      onChange={(event) => setSelectedIdentityId(event.target.value)}
                      disabled={loadingIdentities || processing}
                    >
                      <option value="">
                        {loadingIdentities ? "Loading identities..." : "Select an identity"}
                      </option>
                      {filteredIdentities.map((identity) => (
                        <option key={identity.id} value={identity.id}>
                          {identity.name} · {identity.source}
                        </option>
                      ))}
                    </select>
                    {!loadingIdentities && filteredIdentities.length === 0 && (
                      <p className="text-xs text-muted-foreground">No matching identities found.</p>
                    )}
                  </div>
                )}
              </div>
              <details className="group border-t border-border/70 pt-4">
                <summary className="cursor-pointer list-none text-sm font-semibold marker:content-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                  <span className="flex items-center justify-between gap-3">
                    Person details
                    <span className="text-xs font-normal text-muted-foreground group-open:hidden">
                      Optional
                    </span>
                  </span>
                </summary>
                <div className="mt-4">
                  <PersonDetailsForm value={details} onChange={setDetails} disabled={processing} />
                </div>
              </details>
              <div className="flex items-start gap-2 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3 text-xs leading-relaxed text-muted-foreground">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                Only ingest gallery data with a lawful source and documented consent or license.
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <SectionLabel>Step 02 / Images</SectionLabel>
                  <CardTitle className="mt-2">Select files</CardTitle>
                </div>
                <Badge className="normal-case">{files.length} files</Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                multiple
                className="hidden"
                onChange={onPickFiles}
                disabled={processing}
              />
              <input
                ref={folderInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                multiple
                className="hidden"
                onChange={onPickFiles}
                disabled={processing}
              />
              <div
                onDragOver={(event) => {
                  event.preventDefault();
                  if (!processing) setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={onDrop}
                className={`rounded-2xl border border-dashed p-6 text-center transition ${
                  dragging
                    ? "border-primary bg-primary/5 shadow-glow"
                    : "border-border bg-background/35 hover:border-primary/50"
                }`}
              >
                <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                  <Upload className="h-6 w-6" />
                </span>
                <p className="mt-3 text-sm font-semibold">Drop images here or choose files</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  JPEG, PNG, WebP · Multiple images supported
                </p>
                <div className="mt-4 flex flex-wrap justify-center gap-2">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={processing}
                  >
                    <ImagePlus className="h-4 w-4" /> Choose files
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      folderInputRef.current?.setAttribute("webkitdirectory", "");
                      folderInputRef.current?.setAttribute("directory", "");
                      folderInputRef.current?.click();
                    }}
                    disabled={processing}
                  >
                    <FolderOpen className="h-4 w-4" /> Upload folder
                  </Button>
                </div>
              </div>

              {files.length ? (
                <div className="overflow-hidden rounded-xl border border-border">
                  <div className="flex items-center justify-between border-b border-border bg-muted/20 px-3 py-2.5">
                    <p className="text-xs font-semibold">Queued images</p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setFiles([])}
                      disabled={processing}
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Clear all
                    </Button>
                  </div>
                  <div className="max-h-[360px] divide-y divide-border/60 overflow-y-auto">
                    {files.map(({ id, file }) => (
                      <div key={id} className="flex items-center gap-3 px-3 py-2.5">
                        <div className="h-11 w-11 shrink-0 overflow-hidden rounded-lg border border-border bg-muted">
                          {previews[id] && (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img
                              className="h-full w-full object-cover"
                              src={previews[id]}
                              alt={`Preview of ${file.name}`}
                            />
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-xs font-medium">{file.name}</p>
                          {file.webkitRelativePath && (
                            <p className="truncate text-[10px] text-muted-foreground">
                              {file.webkitRelativePath}
                            </p>
                          )}
                          <p className="mt-0.5 text-[10px] text-muted-foreground">
                            {formatBytes(file.size)}
                          </p>
                        </div>
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8"
                          aria-label={`Remove ${file.name}`}
                          onClick={() => removeFile(id)}
                          disabled={processing}
                        >
                          <X className="h-4 w-4" />
                        </Button>
                      </div>
                    ))}
                  </div>
                  <div className="border-t border-border bg-muted/15 px-3 py-2 text-xs text-muted-foreground">
                    Total size · {formatBytes(files.reduce((sum, item) => sum + item.file.size, 0))}
                  </div>
                </div>
              ) : (
                <p className="text-center text-xs text-muted-foreground">
                  No images selected yet.
                </p>
              )}
            </CardContent>
          </Card>
        </div>

        <Card className="xl:sticky xl:top-[96px]">
          <CardHeader className="border-b border-border/70 bg-muted/10">
            <div className="flex items-start justify-between gap-3">
              <div>
                <SectionLabel>Step 03 / Ingest</SectionLabel>
                <CardTitle className="mt-2">Job progress</CardTitle>
                <p className="mt-1 text-xs text-muted-foreground">
                  {job
                    ? `${job.identity_name} · ${connection === "live" ? "Live updates" : connection === "polling" ? "Polling fallback" : "Connecting"}`
                    : "Start a job to monitor each file."}
                </p>
              </div>
              {processing && (
                <Badge className="normal-case">
                  <span className="mr-1.5 h-1.5 w-1.5 animate-pulse rounded-full bg-primary" />
                  {connection === "polling" ? "Polling" : "Processing"}
                </Badge>
              )}
              {isDone && <Badge className="normal-case">Complete</Badge>}
            </div>
          </CardHeader>

          {job ? (
            <CardContent className="space-y-5 pt-5">
              <div>
                <div className="mb-2 flex items-center justify-between text-xs">
                  <span className="font-semibold">Overall progress</span>
                  <span className="font-mono text-primary">
                    {job.processed} / {job.total} · {job.percent}%
                  </span>
                </div>
                <div
                  className="h-2.5 overflow-hidden rounded-full bg-muted"
                  role="progressbar"
                  aria-label="Ingest progress"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={job.percent}
                >
                  <div
                    className="h-full rounded-full bg-primary transition-[width] duration-500 ease-out"
                    style={{ width: `${Math.min(100, Math.max(0, job.percent))}%` }}
                  />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3 text-center">
                  <CheckCircle2 className="mx-auto h-4 w-4 text-emerald-500" />
                  <p className="mt-1.5 text-xl font-bold">{job.succeeded}</p>
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Succeeded</p>
                </div>
                <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-3 text-center">
                  <RefreshCw className="mx-auto h-4 w-4 text-amber-500" />
                  <p className="mt-1.5 text-xl font-bold">{job.skipped}</p>
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Skipped</p>
                </div>
                <div className="rounded-xl border border-rose-500/20 bg-rose-500/5 p-3 text-center">
                  <X className="mx-auto h-4 w-4 text-rose-500" />
                  <p className="mt-1.5 text-xl font-bold">{job.failed}</p>
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Failed</p>
                </div>
              </div>

              <div className="overflow-hidden rounded-xl border border-border">
                <div className="flex items-center justify-between border-b border-border bg-muted/20 px-3 py-2.5">
                  <div className="flex items-center gap-2">
                    <FileImage className="h-4 w-4 text-primary" />
                    <p className="text-xs font-semibold">File results</p>
                  </div>
                  <span className="text-[10px] text-muted-foreground">
                    {results.length} / {job.total}
                  </span>
                </div>
                <div ref={resultsRef} className="max-h-[390px] min-h-[150px] divide-y divide-border/60 overflow-y-auto">
                  {results.length ? results.map((result) => (
                    <div key={result.id} className="flex items-start gap-3 px-3 py-2.5">
                      <span className="mt-0.5">
                        {result.status === "ok" ? (
                          <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                        ) : result.status === "skipped" ? (
                          <RefreshCw className="h-4 w-4 text-amber-500" />
                        ) : (
                          <X className="h-4 w-4 text-rose-500" />
                        )}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-xs font-medium">{result.filename}</p>
                        {result.reason && (
                          <p className="mt-1 break-words text-[11px] leading-relaxed text-muted-foreground">
                            {result.reason}
                          </p>
                        )}
                      </div>
                      <Badge>{result.status}</Badge>
                    </div>
                  )) : (
                    <div className="flex min-h-[145px] flex-col items-center justify-center px-4 text-center">
                      {connection === "polling" ? (
                        <>
                          <RefreshCw className="h-5 w-5 text-amber-500" />
                          <p className="mt-2 text-xs font-medium">Checking job status</p>
                          <p className="mt-1 text-[10px] text-muted-foreground">
                            File-by-file updates are unavailable while polling.
                          </p>
                        </>
                      ) : (
                        <>
                          <Loader2 className="h-5 w-5 animate-spin text-primary" />
                          <p className="mt-2 text-xs text-muted-foreground">Waiting for file results...</p>
                        </>
                      )}
                    </div>
                  )}
                </div>
              </div>

              {isDone && (
                <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-4">
                  <div className="flex items-start gap-3">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-500">
                      <Check className="h-5 w-5" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold">Ingest complete</p>
                      <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                        {job.succeeded} image{job.succeeded === 1 ? "" : "s"} added to {job.identity_name}; {job.skipped} skipped and {job.failed} failed.
                      </p>
                    </div>
                  </div>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <Button size="sm" onClick={resetJob}>
                      <Upload className="h-3.5 w-3.5" /> Ingest another
                    </Button>
                    <Button size="sm" variant="secondary" asChild>
                      <Link href="/gallery">
                        View identity <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </Button>
                  </div>
                </div>
              )}

              {job.status === "failed" && (
                <div className="rounded-xl border border-rose-500/20 bg-rose-500/5 p-3 text-xs text-rose-600 dark:text-rose-300">
                  The ingest job ended unexpectedly. Check the per-file outcomes and retry the remaining images.
                </div>
              )}
            </CardContent>
          ) : (
            <CardContent className="space-y-5 pt-5">
              <div className="flex min-h-[220px] flex-col items-center justify-center rounded-xl border border-dashed border-border bg-background/30 px-5 text-center">
                <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                  <FolderOpen className="h-6 w-6" />
                </span>
                <p className="mt-4 text-sm font-semibold">Ready to process images</p>
                <p className="mt-1 max-w-xs text-xs leading-relaxed text-muted-foreground">
                  Confirm the identity source and consent basis, then start ingestion to generate face embeddings.
                </p>
              </div>
              <Button
                className="w-full"
                size="lg"
                onClick={() => void startIngest()}
                disabled={
                  processing ||
                  files.length === 0 ||
                  (useExistingIdentity && !selectedIdentityId) ||
                  (!useExistingIdentity && !autoName && !name.trim())
                }
              >
                {processing ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Upload className="h-4 w-4" />
                )}
                Start ingest · {files.length} {files.length === 1 ? "image" : "images"}
              </Button>
              <p className="text-center text-[11px] leading-relaxed text-muted-foreground">
                Images containing multiple usable faces are rejected to prevent incorrect identity assignments.
              </p>
            </CardContent>
          )}
        </Card>
      </div>
    </div>
  );
}
