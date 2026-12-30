import type { OnboardingData, Project, ProjectDeletionPreview, ProjectCreated, ProjectStatus, RepositoryInspect, StandardOption, User, FolderListing } from '@/types';
import { api } from './http';

export interface ProjectQuery {
  search?: string;
  status?: ProjectStatus | 'All';
  sortBy?: 'updatedAt' | 'name';
  direction?: 'asc' | 'desc';
}

export interface OnboardingOptions {
  users: User[];
  techStackOptions: string[];
  standardOptions: StandardOption[];
  branches: string[];
}

export const projectService = {
  list(query: ProjectQuery = {}): Promise<Project[]> {
    return api<Project[]>('/projects', { query: { search: query.search, status: query.status, sortBy: query.sortBy, direction: query.direction } });
  },
  get(id: string): Promise<Project> {
    return api<Project>(`/projects/${encodeURIComponent(id)}`);
  },
  /** What deleting the project would remove. */
  deletionPreview(id: string): Promise<ProjectDeletionPreview> {
    return api<ProjectDeletionPreview>(`/projects/${encodeURIComponent(id)}/deletion-preview`);
  },
  /** PERMANENTLY deletes the project and everything linked to it. `confirm` must be the project name. */
  remove(id: string, confirm: string): Promise<{ deleted: { id: string; name: string }; removed: Record<string, number | null> }> {
    return api(`/projects/${encodeURIComponent(id)}`, { method: 'DELETE', query: { confirm } });
  },
  getOnboardingOptions(): Promise<OnboardingOptions> {
    return api<OnboardingOptions>('/onboarding/options');
  },
  /** Checks a local path or git URL: exists, branch, detected stacks, and whether it already belongs to a project. */
  /** The sub-folders of a folder on the API machine (the first allowed root when omitted), to pick a repository. */
  browseFolders(path?: string): Promise<FolderListing> {
    return api<FolderListing>(`/repositories/browse${path ? `?path=${encodeURIComponent(path)}` : ''}`);
  },
  inspectRepository(location: string): Promise<RepositoryInspect> {
    return api<RepositoryInspect>('/repositories/inspect', { method: 'POST', body: { location } });
  },
  /** Creates the project and onboards its repositories (each gets a .aae-repo.config with the project id). */
  create(data: OnboardingData): Promise<ProjectCreated> {
    const { repositories, ...rest } = data;
    return api<ProjectCreated>('/projects', {
      method: 'POST',
      body: {
        ...rest,
        repositories: repositories
          .filter((r) => r.location.trim())
          .map((r) => ({ location: r.location.trim(), name: r.name?.trim() || undefined, branch: r.branch?.trim() || undefined, stacks: r.stacks })),
      },
    });
  },
};
