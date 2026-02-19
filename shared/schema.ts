import { pgTable, text, serial, integer, boolean, timestamp, jsonb, date, varchar } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod";
import { users } from "./models/auth";
import { relations } from "drizzle-orm";

export * from "./models/auth";

// --- Enums ---
export const userRoleEnum = z.enum(["admin", "member"]);
export type UserRole = z.infer<typeof userRoleEnum>;

export const ingestionStatusEnum = z.enum(["pending", "processing", "completed", "failed"]);
export type IngestionStatus = z.infer<typeof ingestionStatusEnum>;

// --- Tables ---

// Extend user with role (separate table to avoid modifying auth module)
export const userRoles = pgTable("user_roles", {
  id: serial("id").primaryKey(),
  userId: varchar("user_id").notNull().references(() => users.id),
  role: text("role").$type<UserRole>().default("member").notNull(),
});

export const projects = pgTable("projects", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  department: text("department").notNull(),
  description: text("description"),
  createdAt: timestamp("created_at").defaultNow(),
});

export const templates = pgTable("templates", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  // Defines the structure of placeholders expected in this template
  placeholderSchema: jsonb("placeholder_schema").notNull(), 
  filePath: text("file_path").notNull(),
  uploadedBy: varchar("uploaded_by").notNull().references(() => users.id),
  createdAt: timestamp("created_at").defaultNow(),
});

export const updates = pgTable("updates", {
  id: serial("id").primaryKey(),
  projectId: integer("project_id").references(() => projects.id),
  department: text("department").notNull(),
  // The raw extracted data from AI
  extractedJson: jsonb("extracted_json").notNull(),
  confidenceScore: integer("confidence_score").default(0),
  date: date("date").notNull(),
  createdAt: timestamp("created_at").defaultNow(),
});

export const ingestionLogs = pgTable("ingestion_logs", {
  id: serial("id").primaryKey(),
  sourceEmail: text("source_email").notNull(),
  status: text("status").$type<IngestionStatus>().default("pending").notNull(),
  timestamp: timestamp("timestamp").defaultNow(),
  errorMessage: text("error_message"),
});

export const attachments = pgTable("attachments", {
  id: serial("id").primaryKey(),
  updateId: integer("update_id").references(() => updates.id),
  filename: text("filename").notNull(),
  type: text("type").notNull(), // 'csv', 'excel', 'docx'
  contentBlob: text("content_blob"), // For POC, storing base64 or path. Production would use S3/Blob storage
  createdAt: timestamp("created_at").defaultNow(),
});

// --- Relations ---
export const userRolesRelations = relations(userRoles, ({ one }) => ({
  user: one(users, {
    fields: [userRoles.userId],
    references: [users.id],
  }),
}));

export const projectsRelations = relations(projects, ({ many }) => ({
  updates: many(updates),
}));

export const templatesRelations = relations(templates, ({ one }) => ({
  uploader: one(users, {
    fields: [templates.uploadedBy],
    references: [users.id],
  }),
}));

export const updatesRelations = relations(updates, ({ one, many }) => ({
  project: one(projects, {
    fields: [updates.projectId],
    references: [projects.id],
  }),
  attachments: many(attachments),
}));

export const attachmentsRelations = relations(attachments, ({ one }) => ({
  update: one(updates, {
    fields: [attachments.updateId],
    references: [updates.id],
  }),
}));


// --- Schemas ---

export const insertProjectSchema = createInsertSchema(projects).omit({ id: true, createdAt: true });
export const insertTemplateSchema = createInsertSchema(templates).omit({ id: true, createdAt: true });
export const insertUpdateSchema = createInsertSchema(updates).omit({ id: true, createdAt: true });
export const insertIngestionLogSchema = createInsertSchema(ingestionLogs).omit({ id: true, timestamp: true });
export const insertAttachmentSchema = createInsertSchema(attachments).omit({ id: true, createdAt: true });
export const insertUserRoleSchema = createInsertSchema(userRoles).omit({ id: true });

// --- Types ---

export type Project = typeof projects.$inferSelect;
export type InsertProject = z.infer<typeof insertProjectSchema>;

export type Template = typeof templates.$inferSelect;
export type InsertTemplate = z.infer<typeof insertTemplateSchema>;

export type Update = typeof updates.$inferSelect;
export type InsertUpdate = z.infer<typeof insertUpdateSchema>;

export type IngestionLog = typeof ingestionLogs.$inferSelect;
export type InsertIngestionLog = z.infer<typeof insertIngestionLogSchema>;

export type Attachment = typeof attachments.$inferSelect;
export type InsertAttachment = z.infer<typeof insertAttachmentSchema>;

export type UserRoleEntry = typeof userRoles.$inferSelect;
export type InsertUserRole = z.infer<typeof insertUserRoleSchema>;

// Request Types
export type CreateProjectRequest = InsertProject;
export type UpdateProjectRequest = Partial<InsertProject>;

// Template upload request needs to handle file upload separately in routes, 
// but the metadata payload looks like this (minus filePath which is set by server)
export type CreateTemplateMetadata = Omit<InsertTemplate, "filePath" | "uploadedBy">;

