"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Fingerprint, Loader2, Plus, Search, Users } from "lucide-react";
import { toast } from "sonner";
import { PageHeading, SectionLabel } from "@/components/page-heading";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { Identity, IdentityList } from "@/lib/types";

const pageSize = 50;

export default function GalleryPage() {
  const [data, setData] = useState<IdentityList | null>(null);
  const [page, setPage] = useState(1);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [source, setSource] = useState("");
  const [consentStatus, setConsentStatus] = useState("dataset_license");

  const load = useCallback(async () => {
    setBusy(true);
    try {
      const response = await api<IdentityList>(
        `/gallery/identities?page=${page}&page_size=${pageSize}`,
      );
      setData(response);
    } finally {
      setBusy(false);
    }
  }, [page]);

  useEffect(() => {
    void load().catch(() => undefined);
  }, [load]);

  async function createIdentity(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      await api<Identity>("/gallery/identities", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          source: source.trim(),
          consent_status: consentStatus,
        }),
      });
      toast.success("Identity created.");
      setName("");
      setSource("");
      setConsentStatus("dataset_license");
      setOpen(false);
      setPage(1);
      if (page === 1) await load();
    } finally {
      setBusy(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil((data?.total || 0) / pageSize));

  return (
    <div className="animate-fade-up">
      <PageHeading
        eyebrow="Authorized records / Gallery"
        title="Identity gallery"
        description="Browse gallery identities and their enrollment records. Maintain a documented source and consent basis for every identity."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button><Plus className="h-4 w-4" /> Create identity</Button>
            </DialogTrigger>
            <DialogContent>
              <DialogTitle>Add gallery identity</DialogTitle>
              <DialogDescription>
                Only add data you are entitled to use. Source and consent status are required.
              </DialogDescription>
              <form className="mt-5 space-y-4" onSubmit={createIdentity}>
                <label className="block space-y-2 text-sm font-medium">
                  Name
                  <Input value={name} onChange={(event) => setName(event.target.value)} required maxLength={255} />
                </label>
                <label className="block space-y-2 text-sm font-medium">
                  Source
                  <Input
                    value={source}
                    onChange={(event) => setSource(event.target.value)}
                    required
                    maxLength={255}
                    placeholder="Dataset, license, or consent record"
                  />
                </label>
                <label className="block space-y-2 text-sm font-medium">
                  Consent status
                  <select
                    className="h-11 w-full rounded-lg border border-input bg-background px-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                    value={consentStatus}
                    onChange={(event) => setConsentStatus(event.target.value)}
                  >
                    <option value="public_figure">Public figure</option>
                    <option value="dataset_license">Dataset license</option>
                    <option value="explicit_consent">Explicit consent</option>
                  </select>
                </label>
                <div className="flex justify-end gap-2 pt-2">
                  <Button type="button" variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
                  <Button disabled={busy}>
                    {busy && <Loader2 className="h-4 w-4 animate-spin" />}
                    Create record
                  </Button>
                </div>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <div className="mb-5 grid gap-4 sm:grid-cols-3">
        <Card className="sm:col-span-1">
          <CardContent className="flex items-center gap-4 p-5">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <Users className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Gallery identities</p>
              <p className="text-2xl font-bold">{data?.total ?? "—"}</p>
            </div>
          </CardContent>
        </Card>
        <Card className="sm:col-span-2">
          <CardContent className="flex h-full items-center gap-3 p-5">
            <span className="rounded-lg bg-emerald-500/10 p-2 text-emerald-600 dark:text-emerald-300">
              <Fingerprint className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-semibold">Data provenance matters</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Use only approved public datasets or self-collected data with recorded consent.
              </p>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between border-b border-border/70">
          <div>
            <SectionLabel>People records</SectionLabel>
            <CardTitle className="mt-2">Gallery entries</CardTitle>
          </div>
          <span className="text-xs text-muted-foreground">
            Page {page} of {totalPages}
          </span>
        </CardHeader>
        {busy && !data ? (
          <div className="flex justify-center p-16"><Loader2 className="h-6 w-6 animate-spin text-primary" /></div>
        ) : data?.items.length ? (
          <>
            <div className="divide-y divide-border/60">
              {data.items.map((identity) => (
                <Link
                  key={identity.id}
                  href={`/gallery/${identity.id}`}
                  className="flex items-center gap-4 px-5 py-4 transition hover:bg-muted/20 sm:px-6"
                >
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-border bg-muted/50 text-primary">
                    <Fingerprint className="h-5 w-5" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold">{identity.name}</p>
                    <p className="mt-1 truncate text-xs text-muted-foreground">
                      {identity.source} · Added {new Date(identity.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="hidden items-center gap-2 sm:flex">
                    <Badge>{identity.consent_status.replaceAll("_", " ")}</Badge>
                    <Badge className="normal-case">{identity.embedding_count} embeddings</Badge>
                  </div>
                  <ArrowRight className="h-4 w-4 text-muted-foreground" />
                </Link>
              ))}
            </div>
            <CardContent className="flex items-center justify-between border-t border-border/70 py-4">
              <span className="text-xs text-muted-foreground">
                Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, data.total)} of {data.total}
              </span>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page <= 1 || busy}
                  onClick={() => setPage((value) => Math.max(1, value - 1))}
                >
                  <ArrowLeft className="h-4 w-4" /> Previous
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page >= totalPages || busy}
                  onClick={() => setPage((value) => value + 1)}
                >
                  Next <ArrowRight className="h-4 w-4" />
                </Button>
              </div>
            </CardContent>
          </>
        ) : (
          <div className="flex flex-col items-center px-6 py-16 text-center">
            <Search className="h-7 w-7 text-muted-foreground/60" />
            <p className="mt-3 font-semibold">No identities in this gallery yet</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Create an identity record and add an image to enroll its face.
            </p>
          </div>
        )}
      </Card>
    </div>
  );
}
