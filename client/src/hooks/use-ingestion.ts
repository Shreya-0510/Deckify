import { useQuery } from "@tanstack/react-query";
import { api } from "@shared/routes";

export function useIngestionLogs() {
  return useQuery({
    queryKey: [api.ingestion.logs.path],
    queryFn: async () => {
      const res = await fetch(api.ingestion.logs.path, { credentials: "include" });
      if (!res.ok) throw new Error("Failed to fetch ingestion logs");
      return api.ingestion.logs.responses[200].parse(await res.json());
    },
    refetchInterval: 5000, // Poll every 5 seconds for status updates
  });
}

export function useUpdates() {
  return useQuery({
    queryKey: [api.updates.list.path],
    queryFn: async () => {
      const res = await fetch(api.updates.list.path, { credentials: "include" });
      if (!res.ok) throw new Error("Failed to fetch updates");
      return api.updates.list.responses[200].parse(await res.json());
    },
  });
}
