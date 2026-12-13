"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowRight, BriefcaseBusiness, CalendarDays, FolderPlus, Loader2, Plus } from "lucide-react";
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
import type { CaseList, CaseRecord } from "@/lib/types";

export default function CasesPage() {
  const [data, setData] = useState<CaseList | null>(null);
  const [busy, setBusy] = useState(true);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");

  const load = useCallback(async () => {
    setBusy(true);
    try {
      setData(await api<CaseList>("/cases?page=1&page_size=100"));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void load().catch(() => undefined);
  }, [load]);

  async function createCase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      await api<CaseRecord>("/cases", {
        method: "POST",
        body: JSON.stringify({ title: title.trim(), description: description.trim() || null }),
      });
      toast.success("Case file created.");
      setOpen(false);
      setTitle("");
      setDescription("");
      await load();
    } finally {
      setBusy(false);
    }
  }

  const counts = {
    open: data?.items.filter((item) => item.status === "open").length || 0,
    closed: data?.items.filter((item) => item.status === "closed").length || 0,
    archived: data?.items.filter((item) => item.status === "archived").length || 0,
  };

  return (
    <div className="animate-fade-up">
      <PageHeading
        eyebrow="Investigation management / Cases"
        title="Case files"
        description="Organize searches, investigator notes, and evidence exports within a documented case workflow."
        actions={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button><Plus className="h-4 w-4" /> New case</Button>
            </DialogTrigger>
            <DialogContent>
              <DialogTitle>Create case file</DialogTitle>
              <DialogDescription>
                Establish a case record before attaching searches or investigative notes.
              </DialogDescription>
              <form className="mt-5 space-y-4" onSubmit={createCase}>
                <label className="block space-y-2 text-sm font-medium">
                  Case title
                  <Input
                    value={title}
                    onChange={(event) => setTitle(event.target.value)}
                    required
                    maxLength={255}
                    placeholder="Case title"
                  />
                </label>
                <label className="block space-y-2 text-sm font-medium">
                  Description <span className="font-normal text-muted-foreground">(optional)</span>
                  <textarea
                    className="min-h-28 w-full rounded-lg border border-input bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                    value={description}
                    onChange={(event) => setDescription(event.target.value)}
                    placeholder="Purpose, context, or relevant notes"
                  />
                </label>
                <div className="flex justify-end gap-2 pt-2">
                  <Button type="button" variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
                  <Button disabled={busy}>
                    {busy && <Loader2 className="h-4 w-4 animate-spin" />}
                    <FolderPlus className="h-4 w-4" /> Create case
                  </Button>
                </div>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      <div className="mb-5 grid gap-4 sm:grid-cols-3">
        {[
          { label: "Total cases", value: data?.total ?? "—", status: "default" },
          { label: "Open", value: counts.open, status: "open" },
          { label: "Closed / archived", value: counts.closed + counts.archived, status: "closed" },
        ].map((item) => (
          <Card key={item.label}>
            <CardContent className="flex items-center justify-between p-5">
              <div>
                <p className="text-xs text-muted-foreground">{item.label}</p>
                <p className="mt-1 text-2xl font-bold">{item.value}</p>
              </div>
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-muted/60">
                <BriefcaseBusiness className="h-5 w-5 text-primary" />
              </span>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader className="border-b border-border/70">
          <SectionLabel>Workspace records</SectionLabel>
          <CardTitle className="mt-2">Your cases</CardTitle>
        </CardHeader>
        {busy && !data ? (
          <div className="flex justify-center p-16"><Loader2 className="h-6 w-6 animate-spin text-primary" /></div>
        ) : data?.items.length ? (
          <div className="grid gap-3 p-4 sm:grid-cols-2 xl:grid-cols-3">
            {data.items.map((item) => (
              <Link
                key={item.id}
                href={`/cases/${item.id}`}
                className="group rounded-xl border border-border bg-background/45 p-4 transition hover:border-primary/40 hover:bg-accent/30"
              >
                <div className="flex items-start justify-between gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary">
                    <BriefcaseBusiness className="h-5 w-5" />
                  </span>
                  <Badge>{item.status}</Badge>
                </div>
                <h3 className="mt-4 line-clamp-1 text-sm font-semibold group-hover:text-primary">{item.title}</h3>
                <p className="mt-1 line-clamp-2 min-h-10 text-xs leading-relaxed text-muted-foreground">
                  {item.description || "No description provided."}
                </p>
                <div className="mt-4 flex items-center justify-between border-t border-border/60 pt-3">
                  <span className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                    <CalendarDays className="h-3.5 w-3.5" />
                    Updated {new Date(item.updated_at).toLocaleDateString()}
                  </span>
                  <ArrowRight className="h-4 w-4 text-muted-foreground transition group-hover:translate-x-1 group-hover:text-primary" />
                </div>
              </Link>
            ))}
          </div>
        ) : (
          <div className="flex flex-col items-center px-6 py-16 text-center">
            <BriefcaseBusiness className="h-7 w-7 text-muted-foreground/60" />
            <p className="mt-3 font-semibold">No case files yet</p>
            <p className="mt-1 text-sm text-muted-foreground">
              Create a case to group searches, notes, and report exports.
            </p>
          </div>
        )}
        {data && (
          <CardContent className="border-t border-border/70 py-3 text-xs text-muted-foreground">
            Showing {data.items.length} of {data.total} cases
          </CardContent>
        )}
      </Card>
    </div>
  );
}
