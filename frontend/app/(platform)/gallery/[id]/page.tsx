"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, CalendarDays, Fingerprint, ImagePlus, Loader2, Pencil, ShieldCheck, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";
import { PersonDetailsForm, PersonDetailsView } from "@/components/person-details";
import { PageHeading, SectionLabel } from "@/components/page-heading";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { api } from "@/lib/api";
import { changedPersonDetails } from "@/lib/person-details";
import type { Identity, PersonDetails } from "@/lib/types";

export default function IdentityDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [identity, setIdentity] = useState<Identity | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [editOpen, setEditOpen] = useState(false);
  const [editDetails, setEditDetails] = useState<PersonDetails>({});
  const [originalDetails, setOriginalDetails] = useState<PersonDetails>({});

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setIdentity(await api<Identity>(`/gallery/identities/${params.id}`));
    } finally {
      setLoading(false);
    }
  }, [params.id]);

  useEffect(() => {
    void load().catch(() => undefined);
  }, [load]);

  async function uploadImage(file?: File) {
    if (!file) return;
    setBusy(true);
    try {
      const body = new FormData();
      body.append("file", file);
      await api(`/gallery/identities/${params.id}/images`, {
        method: "POST",
        body,
      });
      toast.success("Image and face embedding added.");
      await load();
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  async function deleteIdentity() {
    if (!window.confirm(`Delete ${identity?.name ?? "this identity"} and all associated images and embeddings? This cannot be undone.`)) {
      return;
    }
    setBusy(true);
    try {
      await api(`/gallery/identities/${params.id}`, { method: "DELETE" });
      toast.success("Identity and associated data deleted.");
      router.replace("/gallery");
    } finally {
      setBusy(false);
    }
  }

  function openDetailsEditor() {
    const details = identity?.details ?? {};
    setOriginalDetails(details);
    setEditDetails(details);
    setEditOpen(true);
  }

  async function saveDetails() {
    const details = changedPersonDetails(originalDetails, editDetails);
    setBusy(true);
    try {
      const updated = await api<Identity>(`/gallery/identities/${params.id}`, {
        method: "PATCH",
        body: JSON.stringify({ details }),
      });
      setIdentity(updated);
      setEditOpen(false);
      toast.success("Person details updated.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="animate-fade-up">
      <Link href="/gallery" className="mb-5 inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to gallery
      </Link>
      {loading ? (
        <div className="flex justify-center py-24"><Loader2 className="h-6 w-6 animate-spin text-primary" /></div>
      ) : identity ? (
        <>
          <PageHeading
            eyebrow="Gallery / Identity record"
            title={identity.name}
            description="Review the source and consent basis, manage enrolled images, or remove this identity and its associated face data."
            actions={
              <>
                <input
                  ref={inputRef}
                  className="hidden"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(event) => void uploadImage(event.target.files?.[0])}
                />
                <Button variant="destructive" onClick={() => void deleteIdentity()} disabled={busy}>
                  <Trash2 className="h-4 w-4" /> Delete identity
                </Button>
              </>
            }
          />

          <Card className="mb-5">
            <CardHeader className="flex flex-row items-start justify-between gap-4">
              <div>
                <SectionLabel>Person record</SectionLabel>
                <CardTitle className="mt-2">Details</CardTitle>
              </div>
              <Button variant="secondary" onClick={openDetailsEditor} disabled={busy}>
                <Pencil className="h-4 w-4" /> Edit details
              </Button>
            </CardHeader>
            <CardContent>
              <PersonDetailsView details={identity.details} />
            </CardContent>
          </Card>

          <div className="grid gap-5 lg:grid-cols-[1fr_1.25fr]">
            <Card>
              <CardHeader>
                <SectionLabel>Identity metadata</SectionLabel>
                <CardTitle className="mt-2">Record details</CardTitle>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="flex items-center gap-4 rounded-xl border border-border bg-muted/20 p-4">
                  <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary">
                    <Fingerprint className="h-6 w-6" />
                  </span>
                  <div>
                    <p className="font-semibold">{identity.name}</p>
                    <p className="mt-1 text-xs text-muted-foreground">Identity ID · {identity.id}</p>
                  </div>
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <SectionLabel>Data source</SectionLabel>
                    <p className="text-sm font-medium">{identity.source}</p>
                  </div>
                  <div className="space-y-2">
                    <SectionLabel>Consent basis</SectionLabel>
                    <Badge>{identity.consent_status.replaceAll("_", " ")}</Badge>
                  </div>
                  <div className="space-y-2">
                    <SectionLabel>Face embeddings</SectionLabel>
                    <p className="text-sm font-semibold">{identity.embedding_count}</p>
                  </div>
                  <div className="space-y-2">
                    <SectionLabel>Created</SectionLabel>
                    <p className="flex items-center gap-1.5 text-sm">
                      <CalendarDays className="h-3.5 w-3.5 text-muted-foreground" />
                      {new Date(identity.created_at).toLocaleString()}
                    </p>
                  </div>
                </div>
                <div className="flex gap-2 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3 text-xs leading-relaxed text-muted-foreground">
                  <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                  Use this identity only within the documented source and consent scope.
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <SectionLabel>Enrollment</SectionLabel>
                <CardTitle className="mt-2">Add a reference image</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="flex min-h-[230px] flex-col items-center justify-center rounded-2xl border border-dashed border-border bg-muted/10 px-6 text-center">
                  <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                    <ImagePlus className="h-6 w-6" />
                  </span>
                  <p className="mt-4 font-semibold">Upload a single-face image</p>
                  <p className="mt-1 max-w-sm text-sm text-muted-foreground">
                    Images containing multiple usable faces are rejected to prevent assigning the wrong person to this identity.
                  </p>
                  <Button className="mt-5" onClick={() => inputRef.current?.click()} disabled={busy}>
                    {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
                    Choose image
                  </Button>
                  <p className="mt-3 text-[11px] text-muted-foreground">JPEG, PNG, WebP · One face per image</p>
                </div>
              </CardContent>
            </Card>
          </div>

          <Dialog open={editOpen} onOpenChange={setEditOpen}>
            {editOpen && (
              <DialogContent className="max-w-2xl">
                <DialogTitle>Edit person details</DialogTitle>
                <DialogDescription>
                  Add or update details recorded for this identity. Empty fields are left unchanged.
                </DialogDescription>
                <div className="mt-5 max-h-[60vh] overflow-y-auto pr-2">
                  <PersonDetailsForm value={editDetails} onChange={setEditDetails} disabled={busy} />
                </div>
                <div className="mt-5 flex justify-end gap-2">
                  <Button variant="secondary" onClick={() => setEditOpen(false)} disabled={busy}>
                    Cancel
                  </Button>
                  <Button onClick={() => void saveDetails()} disabled={busy}>
                    {busy && <Loader2 className="h-4 w-4 animate-spin" />}
                    Save details
                  </Button>
                </div>
              </DialogContent>
            )}
          </Dialog>
        </>
      ) : (
        <p className="py-16 text-center text-sm text-muted-foreground">Identity record unavailable.</p>
      )}
    </div>
  );
}
