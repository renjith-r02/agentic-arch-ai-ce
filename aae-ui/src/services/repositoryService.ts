import type { AnalysisJob, ClassList, ClassPurpose, GraphSummary, RelatedCode, Repository, RequirementMatch, StackInfo, Traceability } from '@/types';

export interface RepositorySettings {
  name?: string;
  branch?: string;
  stacks?: string[];
  description?: string;
  visibility?: Repository['visibility'];
  indexMarkdown?: boolean;
  includeSubdirectories?: boolean;
  autoSync?: boolean;
}

export interface AddRepositoryInput extends RepositorySettings {
  location: string;
  scan?: boolean;
}
import { api } from './http';

const base = (projectId: string) => `/projects/${encodeURIComponent(projectId)}`;

export const repositoryService = {
  /** The project's classes with their purpose (embedded by purpose when a repository is scanned). */
  classes(projectId: string, query: { category?: string; q?: string; repositoryId?: string } = {}): Promise<ClassList> {
    return api<ClassList>(`${base(projectId)}/code/classes`, { query: { ...query } });
  },
  /** Requirements whose embedding is closest to a class's purpose. */
  requirementsForClass(projectId: string, name: string, path?: string): Promise<{ class: ClassPurpose; requirements: RequirementMatch[] }> {
    return api(`${base(projectId)}/code/classes/requirements`, { query: { name, path, limit: '5' } });
  },
  relatedCode(projectId: string, ref: string, limit = 8): Promise<RelatedCode> {
    return api<RelatedCode>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/related-code`, { query: { limit: String(limit) } });
  },
  traceability(projectId: string): Promise<Traceability> {
    return api<Traceability>(`${base(projectId)}/traceability`);
  },
  /** Rebuild the class-purpose embeddings from the code graph, without rescanning (free: local embeddings). */
  describe(projectId: string, repoId: string): Promise<{ classes: number; embedded: number; unchanged: number; removed: number }> {
    return api(`${base(projectId)}/repositories/${encodeURIComponent(repoId)}/purposes/describe`, { method: 'POST' });
  },
  /** OPTIONAL and token-costly: the LLM writes better one-line purposes for classes without a docstring (job). */
  refine(projectId: string, repoId: string, limit = 120): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/repositories/${encodeURIComponent(repoId)}/purposes/refine`, { method: 'POST', query: { limit: String(limit) } });
  },
  stacks(): Promise<StackInfo[]> {
    return api<StackInfo[]>('/stacks');
  },
  list(projectId: string): Promise<Repository[]> {
    return api<Repository[]>(`${base(projectId)}/repositories`);
  },
  /** Onboard a repository; `scan` starts a scan right away. Writes .aae-repo.config into it. */
  add(projectId: string, input: AddRepositoryInput): Promise<{ repository: Repository; job: AnalysisJob | null }> {
    return api(`${base(projectId)}/repositories`, { method: 'POST', body: input });
  },
  scan(projectId: string, repoId: string): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/repositories/${encodeURIComponent(repoId)}/scan`, { method: 'POST' });
  },
  setStacks(projectId: string, repoId: string, stacks: string[]): Promise<Repository> {
    return repositoryService.update(projectId, repoId, { stacks });
  },
  /** Change name, branch, stacks, description, visibility and ingestion settings (applied on the next scan). */
  update(projectId: string, repoId: string, settings: RepositorySettings): Promise<Repository> {
    return api<Repository>(`${base(projectId)}/repositories/${encodeURIComponent(repoId)}`, { method: 'PATCH', body: settings });
  },
  /** Structured Markdown overview generated from the repository's knowledge graph. */
  generateMarkdown(projectId: string, repoId: string): Promise<{ markdown: string; path: string; filename: string }> {
    return api(`${base(projectId)}/repositories/${encodeURIComponent(repoId)}/outputs/markdown`, { method: 'POST' });
  },
  remove(projectId: string, repoId: string): Promise<void> {
    return api<void>(`${base(projectId)}/repositories/${encodeURIComponent(repoId)}`, { method: 'DELETE' });
  },
  graph(projectId: string): Promise<GraphSummary> {
    return api<GraphSummary>(`${base(projectId)}/graph`);
  },
};
