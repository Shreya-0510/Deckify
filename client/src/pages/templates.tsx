import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { Layout } from "@/components/layout-sidebar";
import { useTemplates, useCreateTemplate, useDeleteTemplate } from "@/hooks/use-templates";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { 
  FileUp, 
  Trash2, 
  File, 
  Loader2, 
  Download,
  AlertCircle
} from "lucide-react";
import { format } from "date-fns";
import { cn } from "@/lib/utils";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function Templates() {
  const { data: templates, isLoading } = useTemplates();
  const createTemplate = useCreateTemplate();
  const deleteTemplate = useDeleteTemplate();
  const [templateName, setTemplateName] = useState("");

  const onDrop = useCallback((acceptedFiles: File[]) => {
    if (acceptedFiles.length > 0 && templateName) {
      const file = acceptedFiles[0];
      const formData = new FormData();
      formData.append("file", file);
      formData.append("name", templateName);
      
      // Default placeholder schema for now - in production this would be parsed or user-defined
      formData.append("placeholderSchema", JSON.stringify({ title: "text", content: "text" }));
      
      createTemplate.mutate(formData);
      setTemplateName(""); // Reset name after upload
    }
  }, [createTemplate, templateName]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({ 
    onDrop,
    accept: {
      'application/vnd.openxmlformats-officedocument.presentationml.presentation': ['.pptx']
    },
    maxFiles: 1,
    disabled: !templateName // Disable dropzone until name is entered
  });

  return (
    <Layout>
      <div className="mb-8">
        <h1 className="text-3xl font-bold font-display">Templates</h1>
        <p className="text-muted-foreground mt-1">Upload and manage PowerPoint templates.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Upload Area */}
        <div className="lg:col-span-1 space-y-4">
          <Card className="border-2 border-dashed border-border shadow-sm overflow-hidden">
            <CardContent className="p-6">
              <div className="space-y-4 mb-4">
                <div className="space-y-2">
                  <Label htmlFor="template-name">Template Name</Label>
                  <Input 
                    id="template-name"
                    placeholder="e.g. Q4 Executive Summary" 
                    value={templateName}
                    onChange={(e) => setTemplateName(e.target.value)}
                  />
                  {!templateName && (
                    <p className="text-xs text-muted-foreground flex items-center gap-1">
                      <AlertCircle className="w-3 h-3" />
                      Enter a name to enable upload
                    </p>
                  )}
                </div>
              </div>

              <div
                {...getRootProps()}
                className={cn(
                  "flex flex-col items-center justify-center p-8 text-center rounded-lg transition-colors border-2 border-transparent",
                  isDragActive ? "bg-primary/10 border-primary" : "bg-muted/50 hover:bg-muted",
                  !templateName && "opacity-50 cursor-not-allowed"
                )}
              >
                <input {...getInputProps()} />
                {createTemplate.isPending ? (
                  <div className="flex flex-col items-center py-4">
                    <Loader2 className="w-10 h-10 text-primary animate-spin mb-4" />
                    <p className="font-medium">Uploading...</p>
                  </div>
                ) : (
                  <>
                    <div className="w-12 h-12 bg-background rounded-full flex items-center justify-center shadow-sm mb-4">
                      <FileUp className="w-6 h-6 text-primary" />
                    </div>
                    <p className="font-medium mb-1">
                      {isDragActive ? "Drop the file here" : "Click or drag to upload"}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Only .pptx files supported
                    </p>
                  </>
                )}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Templates List */}
        <div className="lg:col-span-2">
          <Card>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead>Date Added</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {isLoading ? (
                  <TableRow>
                    <TableCell colSpan={3} className="text-center py-8">
                      <Loader2 className="w-6 h-6 animate-spin mx-auto text-muted-foreground" />
                    </TableCell>
                  </TableRow>
                ) : templates?.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={3} className="text-center py-8 text-muted-foreground">
                      No templates found. Upload one to get started.
                    </TableCell>
                  </TableRow>
                ) : (
                  templates?.map((template) => (
                    <TableRow key={template.id}>
                      <TableCell className="font-medium">
                        <div className="flex items-center gap-2">
                          <div className="p-2 rounded bg-orange-100 dark:bg-orange-900/20 text-orange-600 dark:text-orange-400">
                            <File className="w-4 h-4" />
                          </div>
                          {template.name}
                        </div>
                      </TableCell>
                      <TableCell>{format(new Date(template.createdAt!), "MMM d, yyyy")}</TableCell>
                      <TableCell className="text-right">
                        <div className="flex justify-end gap-2">
                          <Button variant="ghost" size="icon">
                            <Download className="w-4 h-4 text-muted-foreground" />
                          </Button>
                          
                          <AlertDialog>
                            <AlertDialogTrigger asChild>
                              <Button variant="ghost" size="icon" className="hover:text-destructive">
                                <Trash2 className="w-4 h-4" />
                              </Button>
                            </AlertDialogTrigger>
                            <AlertDialogContent>
                              <AlertDialogHeader>
                                <AlertDialogTitle>Delete Template?</AlertDialogTitle>
                                <AlertDialogDescription>
                                  This action cannot be undone. This will permanently delete the 
                                  "{template.name}" template.
                                </AlertDialogDescription>
                              </AlertDialogHeader>
                              <AlertDialogFooter>
                                <AlertDialogCancel>Cancel</AlertDialogCancel>
                                <AlertDialogAction 
                                  onClick={() => deleteTemplate.mutate(template.id)}
                                  className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
                                >
                                  Delete
                                </AlertDialogAction>
                              </AlertDialogFooter>
                            </AlertDialogContent>
                          </AlertDialog>
                        </div>
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </Card>
        </div>
      </div>
    </Layout>
  );
}
