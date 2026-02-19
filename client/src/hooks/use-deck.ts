import { useMutation } from "@tanstack/react-query";
import { api } from "@shared/routes";
import { useToast } from "@/hooks/use-toast";
import { z } from "zod";

type GenerateDeckInput = z.infer<typeof api.deck.generate.input>;

export function useGenerateDeck() {
  const { toast } = useToast();

  return useMutation({
    mutationFn: async (data: GenerateDeckInput) => {
      const validated = api.deck.generate.input.parse(data);
      const res = await fetch(api.deck.generate.path, {
        method: api.deck.generate.method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(validated),
        credentials: "include",
      });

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
      // Trigger download
      window.open(data.downloadUrl, "_blank");
    },
    onError: (error) => {
      toast({
        title: "Generation Failed",
        description: error.message,
        variant: "destructive",
      });
    },
  });
}
