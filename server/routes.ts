import type { Express } from "express";
import { createServer, type Server } from "http";
import { storage } from "./storage";
import { api } from "@shared/routes";
import { setupAuth, registerAuthRoutes, isAuthenticated } from "./replit_integrations/auth";
import { z } from "zod";
import multer from "multer";
import path from "path";
import fs from "fs";
import { InsertProject, InsertUpdate } from "@shared/schema";

// Ensure uploads directory exists
const uploadDir = path.join(process.cwd(), "uploads");
if (!fs.existsSync(uploadDir)) {
  fs.mkdirSync(uploadDir, { recursive: true });
}

// Multer setup for template uploads
const storageConfig = multer.diskStorage({
  destination: function (req, file, cb) {
    cb(null, uploadDir)
  },
  filename: function (req, file, cb) {
    const uniqueSuffix = Date.now() + '-' + Math.round(Math.random() * 1E9)
    cb(null, file.fieldname + '-' + uniqueSuffix + path.extname(file.originalname))
  }
});
const upload = multer({ storage: storageConfig });

export async function registerRoutes(
  httpServer: Server,
  app: Express
): Promise<Server> {
  // Authentication Setup
  await setupAuth(app);
  registerAuthRoutes(app);

  // --- API Routes ---

  // Projects
  app.get(api.projects.list.path, isAuthenticated, async (req, res) => {
    const projects = await storage.getProjects();
    res.json(projects);
  });

  app.post(api.projects.create.path, isAuthenticated, async (req, res) => {
    try {
      const input = api.projects.create.input.parse(req.body);
      const project = await storage.createProject(input);
      res.status(201).json(project);
    } catch (err) {
      if (err instanceof z.ZodError) {
        return res.status(400).json({ message: err.errors[0].message });
      }
      res.status(500).json({ message: "Internal Server Error" });
    }
  });

  app.get(api.projects.get.path, isAuthenticated, async (req, res) => {
    const project = await storage.getProject(Number(req.params.id));
    if (!project) return res.status(404).json({ message: "Project not found" });
    res.json(project);
  });

  // Templates
  app.get(api.templates.list.path, isAuthenticated, async (req, res) => {
    const templates = await storage.getTemplates();
    res.json(templates);
  });

  app.post(api.templates.create.path, isAuthenticated, upload.single('file'), async (req, res) => {
    if (!req.file) {
      return res.status(400).json({ message: "No file uploaded" });
    }
    
    // In a real app, we'd parse the PPTX here to extract placeholders
    // For MVP Phase 1, we use a mock schema
    const mockPlaceholderSchema = {
      placeholders: ["{{project_name}}", "{{status}}", "{{progress}}", "{{updates}}"]
    };

    try {
      // req.body contains other fields like 'name'
      const template = await storage.createTemplate({
        name: req.body.name || req.file.originalname,
        placeholderSchema: mockPlaceholderSchema,
        filePath: req.file.path,
        uploadedBy: (req.user as any).claims.sub, // User ID from Replit Auth
      });
      res.status(201).json(template);
    } catch (err) {
      console.error(err);
      res.status(500).json({ message: "Failed to create template" });
    }
  });

  app.delete(api.templates.delete.path, isAuthenticated, async (req, res) => {
    await storage.deleteTemplate(Number(req.params.id));
    res.status(204).send();
  });

  // Updates
  app.get(api.updates.list.path, isAuthenticated, async (req, res) => {
    const updates = await storage.getUpdates();
    res.json(updates);
  });

  // Ingestion Logs
  app.get(api.ingestion.logs.path, isAuthenticated, async (req, res) => {
    const logs = await storage.getIngestionLogs();
    res.json(logs);
  });

  // Deck Generation (Mock for Phase 1)
  app.post(api.deck.generate.path, isAuthenticated, async (req, res) => {
    try {
      const { templateId, startDate, endDate, projectId } = req.body;
      
      const template = await storage.getTemplate(templateId);
      if (!template) return res.status(404).json({ message: "Template not found" });

      // Mock generation logic
      // In Phase 5, this will use pptxgenjs or python-pptx to fill the template
      // For now, return a success message and a mock download URL
      
      console.log(`Generating deck using template ${template.name} for project ${projectId || 'ALL'}`);

      // Simulate processing time
      await new Promise(resolve => setTimeout(resolve, 1000));

      res.json({
        downloadUrl: "#", // Mock URL
        filename: `Deck_${Date.now()}.pptx`
      });
    } catch (err) {
      console.error(err);
      res.status(500).json({ message: "Failed to generate deck" });
    }
  });

  // Seed Data function
  await seedDatabase();

  return httpServer;
}

async function seedDatabase() {
  const existingProjects = await storage.getProjects();
  if (existingProjects.length === 0) {
    const p1 = await storage.createProject({
      name: "Project Alpha",
      department: "Engineering",
      description: "Core infrastructure overhaul"
    });
    const p2 = await storage.createProject({
      name: "Project Beta",
      department: "Marketing",
      description: "Q3 Campaign Launch"
    });

    // Seed some updates
    await storage.createUpdate({
      projectId: p1.id,
      department: "Engineering",
      extractedJson: {
        status: "On Track",
        progress_percentage: 75,
        key_updates: ["Database migration complete", "API latency reduced by 20%"],
        blockers: [],
        risks: ["Third-party API rate limits"],
        next_steps: ["Load testing", "Security audit"]
      },
      date: new Date().toISOString(),
      confidenceScore: 95
    });

    await storage.createUpdate({
      projectId: p2.id,
      department: "Marketing",
      extractedJson: {
        status: "At Risk",
        progress_percentage: 40,
        key_updates: ["Ad creatives finalized"],
        blockers: ["Budget approval pending"],
        risks: ["Competitor launch"],
        next_steps: ["Launch social media campaign"]
      },
      date: new Date().toISOString(),
      confidenceScore: 88
    });

    await storage.createIngestionLog({
      sourceEmail: "updates@company.com",
      status: "completed",
      errorMessage: null,
      // timestamp is defaultNow()
    });
  }
}
