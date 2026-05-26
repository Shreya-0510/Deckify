import { useState } from "react";
import { Link, useLocation } from "wouter";
import { ArrowRight, File, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { useAuthContext } from "@/context/auth-context";

export default function Register() {
  const [, setLocation] = useLocation();
  const { register } = useAuthContext();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const onSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      await register(email, password);
      setLocation("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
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
            Create your <br />
            <span className="text-blue-400">Deckify Account</span>
          </h1>
          <p className="text-lg text-slate-300 leading-relaxed">
            Start generating executive decks with async job orchestration and live progress updates.
          </p>
        </div>
      </div>

      <div className="w-full md:w-[480px] bg-background flex flex-col justify-center p-8 lg:p-12 border-l border-border">
        <div className="max-w-sm w-full mx-auto space-y-6">
          <div className="text-center">
            <h2 className="text-2xl font-bold tracking-tight">Create account</h2>
            <p className="text-muted-foreground mt-2">Sign up with email and password</p>
          </div>

          {error && (
            <Alert variant="destructive">
              <AlertTitle>Registration failed</AlertTitle>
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
                placeholder="At least 8 characters"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                minLength={8}
                required
              />
            </div>

            <Button type="submit" className="w-full h-12 text-base" disabled={isSubmitting}>
              {isSubmitting ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Creating account...
                </>
              ) : (
                <>
                  Register <ArrowRight className="w-4 h-4 ml-2" />
                </>
              )}
            </Button>
          </form>

          <p className="text-sm text-center text-muted-foreground">
            Already have an account?{" "}
            <Link href="/login">
              <span className="text-primary underline underline-offset-4 cursor-pointer">Sign in</span>
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
