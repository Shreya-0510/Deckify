import { db } from "./db";
import { 
  projects, templates, updates, ingestionLogs, attachments, userRoles,
  ingestionStatusEnum, userRoleEnum,
  type IngestionStatus, type UserRole,
  type Project, type InsertProject, 
  type Template, type InsertTemplate, 
  type Update, type InsertUpdate,
  type IngestionLog, type InsertIngestionLog,
  type Attachment, type InsertAttachment,
  type UserRoleEntry, type InsertUserRole
} from "@shared/schema";
import { eq, desc, and, gte, lte } from "drizzle-orm";

export interface IStorage {
  // Projects
  getProjects(): Promise<Project[]>;
  getProject(id: number): Promise<Project | undefined>;
  createProject(project: InsertProject): Promise<Project>;

  // Templates
  getTemplates(): Promise<Template[]>;
  getTemplate(id: number): Promise<Template | undefined>;
  createTemplate(template: InsertTemplate): Promise<Template>;
  deleteTemplate(id: number): Promise<void>;

  // Updates
  getUpdates(projectId?: number): Promise<Update[]>;
  getUpdate(id: number): Promise<Update | undefined>;
  createUpdate(update: InsertUpdate): Promise<Update>;

  // Ingestion Logs
  getIngestionLogs(): Promise<IngestionLog[]>;
  createIngestionLog(log: InsertIngestionLog): Promise<IngestionLog>;

  // User Roles
  getUserRole(userId: string): Promise<UserRoleEntry | undefined>;
  setUserRole(role: InsertUserRole): Promise<UserRoleEntry>;
}

export class DatabaseStorage implements IStorage {
  // Projects
  async getProjects(): Promise<Project[]> {
    return await db.select().from(projects).orderBy(desc(projects.createdAt));
  }

  async getProject(id: number): Promise<Project | undefined> {
    const [project] = await db.select().from(projects).where(eq(projects.id, id));
    return project;
  }

  async createProject(project: InsertProject): Promise<Project> {
    const [newProject] = await db.insert(projects).values(project).returning();
    return newProject;
  }

  // Templates
  async getTemplates(): Promise<Template[]> {
    return await db.select().from(templates).orderBy(desc(templates.createdAt));
  }

  async getTemplate(id: number): Promise<Template | undefined> {
    const [template] = await db.select().from(templates).where(eq(templates.id, id));
    return template;
  }

  async createTemplate(template: InsertTemplate): Promise<Template> {
    const [newTemplate] = await db.insert(templates).values(template).returning();
    return newTemplate;
  }

  async deleteTemplate(id: number): Promise<void> {
    await db.delete(templates).where(eq(templates.id, id));
  }

  // Updates
  async getUpdates(projectId?: number): Promise<Update[]> {
    if (projectId) {
      return await db.select().from(updates).where(eq(updates.projectId, projectId)).orderBy(desc(updates.date));
    }
    return await db.select().from(updates).orderBy(desc(updates.date));
  }

  async getUpdate(id: number): Promise<Update | undefined> {
    const [update] = await db.select().from(updates).where(eq(updates.id, id));
    return update;
  }

  async createUpdate(update: InsertUpdate): Promise<Update> {
    const [newUpdate] = await db.insert(updates).values(update).returning();
    return newUpdate;
  }

  // Ingestion Logs
  async getIngestionLogs(): Promise<IngestionLog[]> {
    return await db.select().from(ingestionLogs).orderBy(desc(ingestionLogs.timestamp));
  }

  async createIngestionLog(log: InsertIngestionLog): Promise<IngestionLog> {
    const normalizedStatus: IngestionStatus | undefined = log.status
      ? ingestionStatusEnum.parse(log.status)
      : undefined;

    const normalizedLog: typeof ingestionLogs.$inferInsert = {
      sourceEmail: log.sourceEmail,
      status: normalizedStatus,
      errorMessage: log.errorMessage ?? null,
    };

    const [newLog] = await db.insert(ingestionLogs).values(normalizedLog).returning();
    return newLog;
  }

  // User Roles
  async getUserRole(userId: string): Promise<UserRoleEntry | undefined> {
    const [role] = await db.select().from(userRoles).where(eq(userRoles.userId, userId));
    return role;
  }

  async setUserRole(role: InsertUserRole): Promise<UserRoleEntry> {
    const normalizedUserRole: UserRole | undefined = role.role
      ? userRoleEnum.parse(role.role)
      : undefined;

    const normalizedRole: typeof userRoles.$inferInsert = {
      userId: role.userId,
      role: normalizedUserRole,
    };

    const [newRole] = await db.insert(userRoles).values(normalizedRole)
      .onConflictDoUpdate({ 
        target: userRoles.userId,
        set: { role: normalizedRole.role }
      })
      .returning();
    return newRole;
  }
}

export const storage = new DatabaseStorage();
