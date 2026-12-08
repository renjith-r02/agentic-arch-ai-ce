import type { DraftInput, GroupedImportResult, ImportPreview, StandardCategory, StandardDetail, StandardSummary, StandardVersion, StandardsMeta } from '@/types';
import { api } from './http';

const path = (id: string) => `/standards/${encodeURIComponent(id)}`;

export const standardsService = {
  meta(): Promise<StandardsMeta> {
    return api<StandardsMeta>('/standards/meta');
  },
  list(category?: StandardCategory): Promise<StandardSummary[]> {
    return api<StandardSummary[]>('/standards', { query: { category } });
  },
  get(id: string): Promise<StandardDetail> {
    return api<StandardDetail>(path(id));
  },
  getVersion(id: string, versionId: number): Promise<StandardVersion> {
    return api<StandardVersion>(`${path(id)}/versions/${versionId}`);
  },
  /** New standard, e.g. a coding standard for another technology. */
  create(input: { category: StandardCategory; techStack?: string; title?: string; description?: string; by: string }): Promise<StandardDetail> {
    return api<StandardDetail>('/standards', { method: 'POST', body: input });
  },
  saveDraft(id: string, input: DraftInput): Promise<StandardDetail> {
    return api<StandardDetail>(`${path(id)}/draft`, { method: 'PUT', body: input });
  },
  /** Open a draft from the latest published version (or an older one to roll back to it). */
  startDraft(id: string, by: string, fromVersion?: number): Promise<StandardDetail> {
    return api<StandardDetail>(`${path(id)}/draft`, { method: 'POST', body: { by, fromVersion } });
  },
  /** Read rules from pasted text WITHOUT saving anything. `useAi` lets the model structure free-form prose (costs tokens); the default parser is free. */
  previewImport(id: string, text: string, useAi = false): Promise<ImportPreview> {
    return api<ImportPreview>(`${path(id)}/import/preview`, { method: 'POST', body: { text, useAi } });
  },
  /** File reviewed rules under their category's standard (the technology's when given), in each one's draft. Nothing is published. */
  importGrouped(rules: { title: string; description: string; level: string; category: StandardCategory }[], techStack: string | undefined, by: string): Promise<GroupedImportResult> {
    return api<GroupedImportResult>('/standards/import-grouped', { method: 'POST', body: { rules, techStack, by } });
  },
  discardDraft(id: string): Promise<StandardDetail> {
    return api<StandardDetail>(`${path(id)}/draft`, { method: 'DELETE' });
  },
  publish(id: string, input: { by: string; changeType?: string; versionNotes?: string; reviewers?: string[] }): Promise<StandardDetail> {
    return api<StandardDetail>(`${path(id)}/publish`, { method: 'POST', body: input });
  },
};
