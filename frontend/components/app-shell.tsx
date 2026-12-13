"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import {
  Activity,
  Archive,
  ChevronDown,
  CircleHelp,
  Command,
  FileImage,
  FolderKanban,
  Fingerprint,
  LogOut,
  Moon,
  ScanSearch,
  Shield,
  Sun,
  Upload,
  Users,
} from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { useTheme } from "@/components/theme-provider";
import { api } from "@/lib/api";
import type { Health } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

const navigation = [
  { href: "/search", label: "Face search", icon: ScanSearch },
  { href: "/gallery", label: "Identity gallery", icon: Users },
  { href: "/ingest", label: "Bulk ingest", icon: Upload },
  { href: "/cases", label: "Case files", icon: FolderKanban },
  { href: "/cluster", label: "Image clustering", icon: FileImage },
];

function HealthIndicator() {
  const [health, setHealth] = useState<Health | null>(null);

  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        const value = await api<Health>("/health", { silent: true });
        if (active) setHealth(value);
      } catch {
        if (active) setHealth(null);
      }
    };
    void check();
    const timer = window.setInterval(check, 30_000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const healthy = health?.status === "ok" && health.db === "ok";
  return (
    <div className="flex items-center gap-2 rounded-full border border-border px-3 py-1.5 text-xs text-muted-foreground">
      <span
        className={cn(
          "relative h-2 w-2 rounded-full",
          healthy ? "bg-emerald-500" : "bg-rose-500",
        )}
      >
        {healthy && (
          <span className="absolute inset-0 animate-ping rounded-full bg-emerald-500 opacity-40" />
        )}
      </span>
      {healthy ? "Systems online" : "API unavailable"}
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const { user, authenticated, logout } = useAuth();
  const { dark, toggle } = useTheme();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!authenticated) router.replace("/login");
  }, [authenticated, router]);

  if (!authenticated) return null;

  const activeHref =
    navigation.find(
      (item) => pathname === item.href || pathname.startsWith(`${item.href}/`),
    )?.href || "/search";

  return (
    <div className="min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[252px] flex-col border-r border-border/70 bg-card/60 px-4 py-5 backdrop-blur-xl lg:flex">
        <Link href="/search" className="flex items-center gap-3 px-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-glow">
            <Fingerprint className="h-5 w-5" />
          </span>
          <span>
            <span className="block text-sm font-bold tracking-wide">LUMEN</span>
            <span className="block text-[10px] uppercase tracking-[.2em] text-muted-foreground">
              Investigation suite
            </span>
          </span>
        </Link>

        <div className="mt-9 px-3 text-[10px] font-bold uppercase tracking-[.2em] text-muted-foreground">
          Workspace
        </div>
        <nav className="mt-3 space-y-1">
          {navigation.map(({ href, label, icon: Icon }) => {
            const active = activeHref === href;
            return (
              <Link
                key={href}
                href={href}
                className={cn(
                  "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition",
                  active
                    ? "bg-primary/10 text-primary ring-1 ring-primary/15"
                    : "text-muted-foreground hover:bg-accent hover:text-foreground",
                )}
              >
                <Icon className="h-[18px] w-[18px]" />
                {label}
                {active && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-primary" />}
              </Link>
            );
          })}
        </nav>

        <div className="mt-auto space-y-4">
          <div className="rounded-2xl border border-border bg-background/70 p-4">
            <div className="mb-3 flex items-center gap-2 text-xs font-semibold">
              <Shield className="h-4 w-4 text-primary" />
              Responsible use
            </div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              Use only authorized, consented, and properly sourced gallery data.
              Matches are investigative leads, not identity confirmation.
            </p>
          </div>
          <div className="flex items-center gap-2 px-2 text-[11px] text-muted-foreground">
            <Command className="h-3.5 w-3.5" />
            <span>Private investigation workspace</span>
          </div>
        </div>
      </aside>

      <div className="lg:pl-[252px]">
        <header className="sticky top-0 z-20 border-b border-border/70 bg-background/80 backdrop-blur-xl">
          <div className="flex h-[72px] items-center justify-between gap-4 px-4 sm:px-7">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-border bg-card text-primary lg:hidden">
                <Fingerprint className="h-5 w-5" />
              </div>
              <div>
                <p className="text-[10px] font-bold uppercase tracking-[.18em] text-muted-foreground">
                  Investigation workspace
                </p>
                <p className="text-sm font-semibold">
                  {navigation.find((item) => item.href === activeHref)?.label}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 sm:gap-4">
              <HealthIndicator />
              <Button
                variant="ghost"
                size="icon"
                aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
                onClick={toggle}
              >
                {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </Button>
              <div className="hidden items-center gap-2 border-l border-border pl-4 sm:flex">
                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 text-xs font-bold text-primary">
                  {user?.email.slice(0, 1).toUpperCase()}
                </div>
                <div className="max-w-[180px]">
                  <p className="truncate text-xs font-semibold">{user?.email}</p>
                  <p className="text-[10px] capitalize text-muted-foreground">
                    {user?.role}
                  </p>
                </div>
              </div>
              <Button
                variant="ghost"
                size="icon"
                aria-label="Log out"
                onClick={() => void logout().catch(() => undefined)}
              >
                <LogOut className="h-4 w-4" />
              </Button>
            </div>
          </div>
          <div className="flex gap-1 overflow-x-auto border-t border-border/50 px-3 py-2 lg:hidden">
            {navigation.map(({ href, label, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                className={cn(
                  "flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium",
                  activeHref === href
                    ? "bg-primary/10 text-primary"
                    : "text-muted-foreground hover:bg-accent",
                )}
              >
                <Icon className="h-4 w-4" />
                {label}
              </Link>
            ))}
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] px-4 py-7 sm:px-7 lg:px-9">
          {children}
        </main>

        <footer className="px-7 pb-6 text-center text-[11px] text-muted-foreground lg:text-left">
          Lumen · Face matching is probabilistic. Verify every lead independently.
        </footer>
      </div>
    </div>
  );
}
