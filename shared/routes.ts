import { z } from 'zod';
import { 
  insertProjectSchema, 
  projects, 
  templates, 
  updates, 
  ingestionLogs,
  insertTemplateSchema,
  insertUpdateSchema
} from './schema';

export const errorSchemas = {
  validation: z.object({
    message: z.string(),
    field: z.string().optional(),
  }),
  notFound: z.object({
    message: z.string(),
  }),
  internal: z.object({
    message: z.string(),
  }),
  unauthorized: z.object({
    message: z.string(),
  }),
};

export const api = {
  projects: {
    list: {
      method: 'GET' as const,
      path: '/api/projects' as const,
      responses: {
        200: z.array(z.custom<typeof projects.$inferSelect>()),
      },
    },
    create: {
      method: 'POST' as const,
      path: '/api/projects' as const,
      input: insertProjectSchema,
      responses: {
        201: z.custom<typeof projects.$inferSelect>(),
        400: errorSchemas.validation,
        401: errorSchemas.unauthorized,
      },
    },
    get: {
      method: 'GET' as const,
      path: '/api/projects/:id' as const,
      responses: {
        200: z.custom<typeof projects.$inferSelect>(),
        404: errorSchemas.notFound,
      },
    },
  },
  templates: {
    list: {
      method: 'GET' as const,
      path: '/api/templates' as const,
      responses: {
        200: z.array(z.custom<typeof templates.$inferSelect>()),
      },
    },
    create: {
      method: 'POST' as const,
      path: '/api/templates' as const,
      // Input is FormData, so we don't strictly validate strict JSON schema here in the route definition for the body,
      // but the server will validate the fields.
      input: z.any(), 
      responses: {
        201: z.custom<typeof templates.$inferSelect>(),
        400: errorSchemas.validation,
        401: errorSchemas.unauthorized,
      },
    },
    delete: {
      method: 'DELETE' as const,
      path: '/api/templates/:id' as const,
      responses: {
        204: z.void(),
        404: errorSchemas.notFound,
        401: errorSchemas.unauthorized,
      },
    },
  },
  updates: {
    list: {
      method: 'GET' as const,
      path: '/api/updates' as const,
      responses: {
        200: z.array(z.custom<typeof updates.$inferSelect>()),
      },
    },
    get: {
      method: 'GET' as const,
      path: '/api/updates/:id' as const,
      responses: {
        200: z.custom<typeof updates.$inferSelect>(),
        404: errorSchemas.notFound,
      },
    }
  },
  ingestion: {
    logs: {
      method: 'GET' as const,
      path: '/api/ingestion/logs' as const,
      responses: {
        200: z.array(z.custom<typeof ingestionLogs.$inferSelect>()),
      },
    }
  },
  deck: {
    generate: {
      method: 'POST' as const,
      path: '/api/deck/generate' as const,
      input: z.object({
        templateId: z.number(),
        startDate: z.string().optional(), // ISO date
        endDate: z.string().optional(), // ISO date
        projectId: z.number().optional(), // Optional filter
      }),
      responses: {
        200: z.object({
          downloadUrl: z.string(),
          filename: z.string(),
        }),
        400: errorSchemas.validation,
        404: errorSchemas.notFound,
      }
    }
  }
};

export function buildUrl(path: string, params?: Record<string, string | number>): string {
  let url = path;
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (url.includes(`:${key}`)) {
        url = url.replace(`:${key}`, String(value));
      }
    });
  }
  return url;
}
