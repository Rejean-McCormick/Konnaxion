// FILE: frontend/services/projects.ts
// services/projects.ts
// Thin service layer around the backend /api/keenkonnect/projects/ endpoints.

import { get, post, put, del } from './_request';

export type ProjectId = number | string;

export type ProjectStatusApi = 'idea' | 'progress' | 'completed' | 'validated';

export interface ApiProject {
  id: number;
  creator: string;
  title: string;
  description: string;
  category: string;
  status: ProjectStatusApi;
  created_at: string;
  updated_at: string;
  tags: number[];
}

type ListEnvelope<T> = {
  results?: T[];
  items?: T[];
  count?: number;
  total?: number;
};

export interface ProjectListFilters {
  status?: ProjectStatusApi;
  category?: string;
  tag?: number | string;
  creator?: string;
  search?: string;
  page?: number;
  page_size?: number;
}

export interface CreateProjectPayload {
  title: string;
  description?: string;
  category?: string;
  status?: ProjectStatusApi;
  tags?: number[];
}

const PROJECTS_ENDPOINT = 'keenkonnect/projects/';

function projectPath(id: ProjectId): string {
  return `${PROJECTS_ENDPOINT}${encodeURIComponent(String(id))}/`;
}

function normalizeProjectList(
  payload: ApiProject[] | ListEnvelope<ApiProject> | null | undefined,
): ApiProject[] {
  if (Array.isArray(payload)) {
    return payload;
  }

  if (!payload || typeof payload !== 'object') {
    return [];
  }

  if (Array.isArray(payload.results)) {
    return payload.results;
  }

  if (Array.isArray(payload.items)) {
    return payload.items;
  }

  return [];
}

/**
 * Fetch list of collaborative projects.
 * Canonical backend: GET /api/keenkonnect/projects/
 */
export async function fetchProjects(
  filters: ProjectListFilters = {},
): Promise<ApiProject[]> {
  const payload = await get<ApiProject[] | ListEnvelope<ApiProject>>(
    PROJECTS_ENDPOINT,
    { params: filters },
  );

  return normalizeProjectList(payload);
}

/**
 * Fetch a single project by id.
 * Backend: GET /api/keenkonnect/projects/:id/
 */
export async function fetchProject(id: ProjectId): Promise<ApiProject> {
  return get<ApiProject>(projectPath(id));
}

/**
 * Create a new project.
 * Backend: POST /api/keenkonnect/projects/
 * The authenticated user is taken from the session/cookie.
 */
export async function createProject(
  payload: CreateProjectPayload,
): Promise<ApiProject> {
  return post<ApiProject>(PROJECTS_ENDPOINT, payload);
}

/**
 * Update an existing project.
 * Backend: PUT /api/keenkonnect/projects/:id/
 */
export async function updateProject(
  id: ProjectId,
  payload: Partial<CreateProjectPayload>,
): Promise<ApiProject> {
  return put<ApiProject>(projectPath(id), payload);
}

/**
 * Delete an existing project.
 * Backend: DELETE /api/keenkonnect/projects/:id/
 */
export async function deleteProject(id: ProjectId): Promise<void> {
  await del<void>(projectPath(id));
}