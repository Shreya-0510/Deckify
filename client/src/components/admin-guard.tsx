import type { ReactNode } from "react";

import { useAuth } from "@/hooks/use-auth";

type AdminGuardProps = {
  children: ReactNode;
  fallback?: ReactNode;
};

export function AdminGuard({ children, fallback = null }: AdminGuardProps) {
  const { isAdmin } = useAuth();

  if (!isAdmin) {
    return <>{fallback}</>;
  }

  return <>{children}</>;
}