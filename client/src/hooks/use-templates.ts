import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useToast } from "@/hooks/use-toast";
import { buildAuthHeaders } from "@/lib/auth-token";

const TEMPLATES_API_PATH = "/api/v1/templates";

export type TemplateItem = {
  id: number;
  name: string;
  fileUrl?: string | null;
  filePath?: string | null;
  storageBackend?: string;
  status?: string;
  inferenceTaskId?: string | null;
  inferenceError?: string | null;
  createdAt?: string;
  uploadedBy?: number;
};

function normalizeTemplate(input: unknown): TemplateItem | null {
  if (!input || typeof input !== "object") return null;

  const record = input as Record<string, unknown>;
  const idRaw = record.id;
  if (typeof idRaw !== "number") return null;

  return {
    id: idRaw,
    name: typeof record.name === "string" ? record.name : `Template ${idRaw}`,
    fileUrl: typeof record.file_url === "string" ? record.file_url : null,
    filePath: typeof record.file_path === "string" ? record.file_path : null,
    storageBackend: typeof record.storage_backend === "string" ? record.storage_backend : undefined,
    status: typeof record.status === "string" ? record.status : undefined,
    inferenceTaskId: typeof record.inference_task_id === "string" ? record.inference_task_id : null,
    inferenceError: typeof record.inference_error === "string" ? record.inference_error : null,
    createdAt: typeof record.created_at === "string" ? record.created_at : undefined,
    uploadedBy: typeof record.uploaded_by === "number" ? record.uploaded_by : undefined,
  };
}

type UseTemplatesOptions = {
  includeAll?: boolean;
};

export function useTemplates(options?: UseTemplatesOptions) {
  const includeAll = Boolean(options?.includeAll);
  const endpoint = includeAll ? `${TEMPLATES_API_PATH}?include_all=true` : TEMPLATES_API_PATH;

  return useQuery({
    queryKey: [TEMPLATES_API_PATH, includeAll ? "all" : "ready"],
    queryFn: async () => {
      const res = await fetch(endpoint, { headers: buildAuthHeaders() });
      if (!res.ok) throw new Error("Failed to fetch templates");
      const payload = await res.json().catch(() => []);
      if (!Array.isArray(payload)) return [];
      return payload.map(normalizeTemplate).filter((item): item is TemplateItem => Boolean(item));
    },
  });
}

export function useCreateTemplate() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  return useMutation({
    mutationFn: async (formData: FormData) => {
      const res = await fetch(TEMPLATES_API_PATH, {
        method: "POST",
        body: formData,
        headers: buildAuthHeaders(),
      });

      if (!res.ok) {
        if (res.status === 401) throw new Error("Unauthorized");
        const error = await res.json().catch(() => ({}));
        throw new Error(error.detail || error.message || "Failed to upload template");
      }
      return normalizeTemplate(await res.json());
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [TEMPLATES_API_PATH] });
      toast({
        title: "Success",
        description: "Template uploaded successfully",
      });
    },
    onError: (error) => {
      toast({
        title: "Upload Failed",
        description: error.message,
        variant: "destructive",
      });
    },
  });
}

export function useDeleteTemplate() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  return useMutation({
    mutationFn: async (id: number) => {
      const url = `${TEMPLATES_API_PATH}/${id}`;
      const res = await fetch(url, {
        method: "DELETE",
        headers: buildAuthHeaders(),
      });

      if (!res.ok) {
        if (res.status === 404) throw new Error("Template not found");
        throw new Error("Failed to delete template");
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [TEMPLATES_API_PATH] });
      toast({
        title: "Success",
        description: "Template deleted successfully",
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
