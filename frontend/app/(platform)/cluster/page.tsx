"use client";

import { useEffect, useState } from "react";
import { Boxes, Fingerprint, Layers3, Loader2, ScanFace, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { FileDropzone } from "@/components/file-dropzone";
import { PageHeading, SectionLabel } from "@/components/page-heading";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { ClusterResponse } from "@/lib/types";

export default function ClusterPage() {
  const [files, setFiles] = useState<File[]>([]);
  const [threshold, setThreshold] = useState(0.55);
  const [result, setResult] = useState<ClusterResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [previews, setPreviews] = useState<string[]>([]);

  useEffect(() => {
    const urls = files.map((file) => URL.createObjectURL(file));
    setPreviews(urls);
    return () => urls.forEach((url) => URL.revokeObjectURL(url));
  }, [files]);

  function updateFiles(next: File[]) {
    if (next.length > 20) {
      toast.error("Choose no more than 20 images.");
      setFiles(next.slice(0, 20));
      setResult(null);
      return;
    }
    setFiles(next);
    setResult(null);
  }

  async function cluster() {
    if (!files.length) {
      toast.error("Choose at least one image.");
      return;
    }
    setBusy(true);
    try {
      const body = new FormData();
      files.forEach((file) => body.append("files", file));
      const response = await api<ClusterResponse>(
        `/cases/cluster?threshold=${encodeURIComponent(threshold)}`,
        { method: "POST", body },
      );
      setResult(response);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="animate-fade-up">
      <PageHeading
        eyebrow="Batch analysis / Similarity grouping"
        title="Image clustering"
        description="Group faces across a small batch using embedding similarity. Clusters are hypotheses for review, not confirmed identities."
      />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(360px,.9fr)]">
        <Card>
          <CardHeader>
            <SectionLabel>Batch upload</SectionLabel>
            <CardTitle className="mt-2">Select up to 20 images</CardTitle>
          </CardHeader>
          <CardContent className="space-y-5">
            <FileDropzone
              file={files}
              onChange={(value) => updateFiles(Array.isArray(value) ? value : [])}
              multiple
              hint="JPEG, PNG or WebP · Up to 20 files"
            />
            <label className="block space-y-3 rounded-xl border border-border bg-background/40 p-4 text-sm font-medium">
              <span className="flex items-center justify-between">
                Grouping threshold <span className="font-mono text-primary">{threshold.toFixed(2)}</span>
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
                <span>Looser groups</span><span>Stricter groups</span>
              </span>
            </label>
            <div className="flex items-center justify-between gap-4 border-t border-border pt-4">
              <p className="text-xs text-muted-foreground">
                {files.length} / 20 images selected
              </p>
              <Button onClick={() => void cluster()} disabled={!files.length || busy}>
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                {busy ? "Analyzing batch..." : "Group faces"}
              </Button>
            </div>
            {files.length > 0 && (
              <div className="grid grid-cols-4 gap-2 sm:grid-cols-5">
                {files.map((file, index) => (
                  <div key={`${file.name}-${index}`} className="overflow-hidden rounded-lg border border-border bg-muted">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={previews[index]} alt={file.name} className="aspect-square w-full object-cover" />
                    <p className="truncate px-1.5 py-1 text-[10px] text-muted-foreground">
                      {index}: {file.name}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="overflow-hidden">
          <CardHeader className="border-b border-border/70 bg-muted/15">
            <SectionLabel>Analysis output</SectionLabel>
            <CardTitle className="mt-2">Detected clusters</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            {!result ? (
              <div className="flex min-h-[360px] flex-col items-center justify-center px-8 text-center">
                <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                  <Boxes className="h-6 w-6" />
                </span>
                <p className="mt-4 font-semibold">No batch analyzed</p>
                <p className="mt-2 max-w-xs text-sm text-muted-foreground">
                  Upload images to find groups of faces that may be similar.
                </p>
              </div>
            ) : (
              <div>
                <div className="grid grid-cols-3 divide-x divide-border/70 border-b border-border/70 bg-muted/15">
                  {[
                    { label: "Images", value: files.length, icon: Layers3 },
                    { label: "Faces", value: result.total_faces, icon: ScanFace },
                    { label: "Groups", value: result.total_clusters, icon: Boxes },
                  ].map(({ label, value, icon: Icon }) => (
                    <div key={label} className="p-4 text-center">
                      <Icon className="mx-auto h-4 w-4 text-primary" />
                      <p className="mt-2 text-xl font-bold">{value}</p>
                      <p className="text-[10px] uppercase tracking-wider text-muted-foreground">{label}</p>
                    </div>
                  ))}
                </div>
                {result.groups.length ? (
                  <div className="max-h-[480px] space-y-3 overflow-y-auto p-4">
                    {result.groups.map((group) => (
                      <article key={group.cluster_id} className="flex items-center gap-4 rounded-xl border border-border bg-background/45 p-3">
                        <div className="h-16 w-16 shrink-0 overflow-hidden rounded-xl border border-border bg-muted">
                          {previews[group.representative_image_index] ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img
                              className="h-full w-full object-cover"
                              src={previews[group.representative_image_index]}
                              alt={`Representative image for group ${group.cluster_id}`}
                            />
                          ) : (
                            <div className="flex h-full items-center justify-center text-muted-foreground">
                              <Fingerprint className="h-6 w-6" />
                            </div>
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-2">
                            <p className="text-sm font-semibold">Cluster {group.cluster_id + 1}</p>
                            <span className="rounded-full bg-primary/10 px-2.5 py-1 text-xs font-semibold text-primary">
                              {group.face_count} {group.face_count === 1 ? "face" : "faces"}
                            </span>
                          </div>
                          <p className="mt-1 text-xs text-muted-foreground">
                            Representative image {group.representative_image_index + 1}
                          </p>
                          <p className="mt-2 text-[10px] text-muted-foreground">
                            Similarity grouping · threshold {threshold.toFixed(2)}
                          </p>
                        </div>
                      </article>
                    ))}
                  </div>
                ) : (
                  <div className="p-10 text-center text-sm text-muted-foreground">
                    No faces were grouped for this batch.
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
