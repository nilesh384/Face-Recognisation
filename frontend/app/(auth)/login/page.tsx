"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Fingerprint, Loader2, ShieldCheck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      await login(email, password);
      router.replace("/search");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="relative z-10 w-full max-w-[440px] animate-fade-up border-white/10 shadow-glow">
      <CardHeader className="pb-2 pt-8 text-center">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary ring-1 ring-primary/20">
          <Fingerprint className="h-7 w-7" />
        </div>
        <p className="text-xs font-bold uppercase tracking-[.22em] text-primary">
          Lumen / Field Intelligence
        </p>
        <CardTitle className="mt-3 text-2xl">Welcome back</CardTitle>
        <p className="text-sm text-muted-foreground">
          Sign in to your investigation workspace.
        </p>
      </CardHeader>
      <CardContent className="pt-6">
        <form className="space-y-4" onSubmit={submit}>
          <label className="block space-y-2 text-sm font-medium">
            Email address
            <Input
              autoComplete="email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="investigator@example.com"
              required
            />
          </label>
          <label className="block space-y-2 text-sm font-medium">
            Password
            <Input
              autoComplete="current-password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Your password"
              required
            />
          </label>
          <Button className="mt-2 w-full" size="lg" disabled={busy}>
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
            Secure sign in
          </Button>
        </form>
        <p className="mt-6 text-center text-sm text-muted-foreground">
          New to the platform?{" "}
          <Link className="font-semibold text-primary hover:underline" href="/register">
            Create an account
          </Link>
        </p>
        <p className="mt-7 border-t border-border pt-5 text-center text-xs leading-relaxed text-muted-foreground">
          Access is restricted to authorized investigations and properly sourced
          gallery data.
        </p>
      </CardContent>
    </Card>
  );
}
