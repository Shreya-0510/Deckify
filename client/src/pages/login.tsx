import { useState } from "react";
import { Link, useLocation } from "wouter";
import { ArrowRight, File, Loader2 } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuthContext } from "@/context/auth-context";

export default function Login() {
  const [, setLocation] = useLocation();
  const { login, loginWithGoogle } = useAuthContext();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const onSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      await login(email, password);
      setLocation("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-background flex flex-col md:flex-row">
      <div className="flex-1 bg-slate-900 text-white relative overflow-hidden flex flex-col justify-center p-12 lg:p-24">
        <div className="absolute inset-0 bg-gradient-to-br from-blue-900/50 to-slate-900/90" />
        <div className="relative z-10 max-w-lg">
          <div className="w-16 h-16 bg-blue-500/20 rounded-2xl flex items-center justify-center backdrop-blur-sm mb-8 border border-blue-500/30">
            <File className="w-8 h-8 text-blue-400" />
          </div>

          <h1 className="text-5xl font-bold font-display tracking-tight mb-6 leading-tight">
            Automate your <br />
            <span className="text-blue-400">Executive Decks</span>
          </h1>

          <p className="text-lg text-slate-300 leading-relaxed mb-8">
            Sign in with your account to run async deck generation and monitor live job progress.
          </p>
        </div>
      </div>

      <div className="w-full md:w-[480px] bg-background flex flex-col justify-center p-8 lg:p-12 border-l border-border">
        <div className="max-w-sm w-full mx-auto space-y-6">
          <div className="text-center">
            <h2 className="text-2xl font-bold tracking-tight">Welcome back</h2>
            <p className="text-muted-foreground mt-2">Sign in with email/password or Google</p>
          </div>

          {error && (
            <Alert variant="destructive">
              <AlertTitle>Login failed</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          <form className="space-y-4" onSubmit={onSubmit}>
            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                placeholder="you@company.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                placeholder="Your password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
            </div>

            <Button type="submit" className="w-full h-12 text-base" disabled={isSubmitting}>
              {isSubmitting ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Signing in...
                </>
              ) : (
                <>
                  Sign In <ArrowRight className="w-4 h-4 ml-2" />
                </>
              )}
            </Button>
          </form>

          <Button
            type="button"
            className="w-full h-12 text-base border"
            onClick={loginWithGoogle}
          >
            Continue with Google
          </Button>

          <p className="text-sm text-center text-muted-foreground">
            Need an account?{" "}
            <Link href="/register">
              <span className="text-primary underline underline-offset-4 cursor-pointer">Create one</span>
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
