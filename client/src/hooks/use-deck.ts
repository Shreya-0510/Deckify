import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@shared/routes";
import { useToast } from "@/hooks/use-toast";
import { z } from "zod";
import { buildAuthHeaders } from "@/lib/auth-token";
import type {
  DeckGenerateImmediateResponse,
  DeckGenerateProcessingResponse,
  JobStatusResponse,
} from "@/lib/api-types";

type GenerateDeckInput = z.infer<typeof api.deck.generate.input>;

const processingResponseSchema = z.object({
  jobId: z.string(),
  status: z.literal("processing"),
});

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export function useGenerateDeck() {
  const { toast } = useToast();
  const [isProcessing, setIsProcessing] = useState(false);

  const mutation = useMutation({
    mutationFn: async (data: GenerateDeckInput): Promise<DeckGenerateImmediateResponse> => {
      setIsProcessing(false);
      const validated = api.deck.generate.input.parse(data);
      const res = await fetch(api.deck.generate.path, {
        method: api.deck.generate.method,
        headers: buildAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(validated),
      });

      if (res.status === 202) {
        const processingPayload: DeckGenerateProcessingResponse = processingResponseSchema.parse(await res.json());
        setIsProcessing(true);

        const maxWaitMs = 120000;
        const pollIntervalMs = 2000;
        let elapsed = 0;

        while (elapsed < maxWaitMs) {
          await sleep(pollIntervalMs);
          elapsed += pollIntervalMs;

          const pollRes = await fetch(`/api/jobs/${processingPayload.jobId}`, {
            headers: buildAuthHeaders(),
          });

          if (!pollRes.ok) {
            const error = await pollRes.json().catch(() => ({ message: "Failed to poll job status" }));
            throw new Error(error.message || "Failed to poll job status");
          }

          const job: JobStatusResponse = await pollRes.json();

          if (job.status === "failed") {
            throw new Error(job.error_text || "Deck generation failed");
          }

          if (job.status === "succeeded") {
            const downloadUrl = job.downloadUrl || job.result_json?.downloadUrl;
            const filename = job.result_json?.filename;

            if (!downloadUrl || !filename) {
              throw new Error("Deck generation finished without download details");
            }

            return { downloadUrl, filename };
          }
        }

        throw new Error("Deck generation is taking longer than expected");
      }

      if (!res.ok) {
        if (res.status === 404) throw new Error("Template or data not found");
        const error = await res.json();
        throw new Error(error.message || "Failed to generate deck");
      }

      return api.deck.generate.responses[200].parse(await res.json());
    },
    onSuccess: (data) => {
      toast({
        title: "Deck Generated!",
        description: `Downloading ${data.filename}...`,
      });
      window.open(data.downloadUrl, "_blank");
    },
    onError: (error) => {
      toast({
        title: "Generation Failed",
        description: error.message,
        variant: "destructive",
      });
    },
    onSettled: () => {
      setIsProcessing(false);
    },
  });

  return {
    ...mutation,
    isProcessing,
  };
}
