import { ShieldAlert } from "lucide-react";
import { Link } from "wouter";

import { Button } from "@/components/ui/button";

export default function ForbiddenPage() {
  return (
    <div className="min-h-screen bg-background flex items-center justify-center p-6">
      <div className="max-w-md w-full text-center space-y-5">
        <div className="mx-auto w-14 h-14 rounded-full bg-destructive/10 flex items-center justify-center">
          <ShieldAlert className="w-7 h-7 text-destructive" />
        </div>
        <h1 className="text-3xl font-bold font-display">403 – Admin access required</h1>
        <p className="text-muted-foreground">
          You are signed in, but this section is only available to admin users.
        </p>
        <div className="flex justify-center">
          <Link href="/">
            <Button>Back to Dashboard</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}