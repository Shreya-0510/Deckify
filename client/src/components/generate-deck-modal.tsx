import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from "@/components/ui/form";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { useTemplates } from "@/hooks/use-templates";
import { useProjects } from "@/hooks/use-projects";
import { useGenerateDeck } from "@/hooks/use-deck";
import { File, Loader2, Sparkles } from "lucide-react";

const formSchema = z.object({
  templateId: z.coerce.number().min(1, "Template is required"),
  projectId: z.coerce.number().optional(),
  startDate: z.string().optional(),
  endDate: z.string().optional(),
});

export function GenerateDeckModal() {
  const [open, setOpen] = useState(false);
  const { data: templates } = useTemplates();
  const { data: projects } = useProjects();
  const generateDeck = useGenerateDeck();

  const form = useForm<z.infer<typeof formSchema>>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      templateId: undefined,
      projectId: undefined,
      startDate: "",
      endDate: "",
    },
  });

  async function onSubmit(values: z.infer<typeof formSchema>) {
    try {
      // Filter out empty strings for optional fields
      const payload = {
        templateId: values.templateId,
        projectId: values.projectId || undefined,
        startDate: values.startDate || undefined,
        endDate: values.endDate || undefined,
      };
      
      await generateDeck.mutateAsync(payload);
      setOpen(false);
      form.reset();
    } catch (error) {
      // Error handled by hook toast
    }
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button size="lg" className="shadow-lg hover:shadow-primary/25 font-semibold group">
          <Sparkles className="w-4 h-4 mr-2 group-hover:text-yellow-300 transition-colors" />
          Generate Deck
        </Button>
      </DialogTrigger>
      <DialogContent className="w-[calc(100vw-2rem)] sm:max-w-[500px] max-h-[calc(100vh-2rem)] p-0 overflow-hidden">
        <div className="flex h-full flex-col max-h-[calc(100vh-4rem)] overflow-hidden">
        <DialogHeader className="px-6 pt-6 pb-2">
          <DialogTitle className="flex items-center gap-2 text-xl">
            <div className="p-2 bg-primary/10 rounded-lg">
              <File className="w-6 h-6 text-primary" />
            </div>
            Generate Executive Deck
          </DialogTitle>
          <DialogDescription>
            Select a template and data source to auto-generate your presentation.
          </DialogDescription>
        </DialogHeader>

        <div className="flex-1 min-h-0 overflow-y-auto px-6 pb-6">
        <Form {...form}>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6 py-4">
            <FormField
              control={form.control}
              name="templateId"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Template</FormLabel>
                  <Select 
                    onValueChange={field.onChange} 
                    defaultValue={field.value?.toString()}
                  >
                    <FormControl>
                      <SelectTrigger>
                        <SelectValue placeholder="Select a template..." />
                      </SelectTrigger>
                    </FormControl>
                    <SelectContent>
                      {templates?.map((t) => (
                        <SelectItem key={t.id} value={t.id.toString()}>
                          {t.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <FormMessage />
                </FormItem>
              )}
            />

            <div className="grid grid-cols-2 gap-4">
              <FormField
                control={form.control}
                name="startDate"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Start Date (Optional)</FormLabel>
                    <FormControl>
                      <Input type="date" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="endDate"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>End Date (Optional)</FormLabel>
                    <FormControl>
                      <Input type="date" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
            </div>

            <FormField
              control={form.control}
              name="projectId"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Project Scope (Optional)</FormLabel>
                  <Select 
                    onValueChange={field.onChange} 
                    defaultValue={field.value?.toString()}
                  >
                    <FormControl>
                      <SelectTrigger>
                        <SelectValue placeholder="All Projects" />
                      </SelectTrigger>
                    </FormControl>
                    <SelectContent>
                      <SelectItem value="0">All Projects</SelectItem>
                      {projects?.map((p) => (
                        <SelectItem key={p.id} value={p.id.toString()}>
                          {p.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <FormMessage />
                </FormItem>
              )}
            />

            <Button 
              type="submit" 
              className="w-full h-11 text-base" 
              disabled={generateDeck.isPending}
            >
              {generateDeck.isPending ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  {generateDeck.isProcessing ? "Processing..." : "Generating..."}
                </>
              ) : (
                "Generate Presentation"
              )}
            </Button>

            {generateDeck.isProcessing && (
              <div className="text-sm text-muted-foreground flex items-center gap-2 justify-center">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Processing...
              </div>
            )}
          </form>
        </Form>
        </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
