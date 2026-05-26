import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { buildAuthHeaders } from "@/lib/auth-token";
import { useToast } from "@/hooks/use-toast";

export type Project = {
  id: number;
  name: string;
  department: string;
  description: string | null;
  created_by: number;
  created_at: string;
};

export type CreateProjectInput = {
  name: string;
  department: string;
  description?: string;
};

const PROJECTS_QUERY_KEY = ["/api/v1/projects"];

export function useProjects() {
  return useQuery({
    queryKey: PROJECTS_QUERY_KEY,
    queryFn: async (): Promise<Project[]> => {
      const res = await fetch("/api/v1/projects", {
        headers: buildAuthHeaders(),
      });

      if (!res.ok) {
        throw new Error("Failed to fetch projects");
      }

      return (await res.json()) as Project[];
    },
  });
}

export function useCreateProject() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  return useMutation({
    mutationFn: async (data: CreateProjectInput): Promise<Project> => {
      const res = await fetch("/api/v1/projects", {
        method: "POST",
        headers: buildAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          name: data.name,
          department: data.department,
          description: data.description || null,
        }),
      });

      if (!res.ok) {
        if (res.status === 403) throw new Error("Admin access required");
        if (res.status === 401) throw new Error("Unauthorized");
        const error = await res.json().catch(() => ({ detail: "Failed to create project" }));
        throw new Error(error.detail || "Failed to create project");
      }

      return (await res.json()) as Project;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: PROJECTS_QUERY_KEY });
      toast({
        title: "Success",
        description: "Project created successfully",
      });
    },
    onError: (error) => {
      toast({
        title: "Error",
        description: error.message,
        variant: "destructive",
      });
    },
  });
}

export function useDeleteProject() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  return useMutation({
    mutationFn: async (id: number): Promise<void> => {
      const res = await fetch(`/api/v1/projects/${id}`, {
        method: "DELETE",
        headers: buildAuthHeaders(),
      });

      if (!res.ok) {
        if (res.status === 403) throw new Error("Admin access required");
        if (res.status === 401) throw new Error("Unauthorized");
        if (res.status === 404) throw new Error("Project not found");
        const error = await res.json().catch(() => ({ detail: "Failed to delete project" }));
        throw new Error(error.detail || "Failed to delete project");
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: PROJECTS_QUERY_KEY });
      toast({
        title: "Project deleted",
        description: "The project was removed successfully.",
      });
    },
    onError: (error) => {
      toast({
        title: "Error",
        description: error.message,
        variant: "destructive",
      });
    },
  });
}
