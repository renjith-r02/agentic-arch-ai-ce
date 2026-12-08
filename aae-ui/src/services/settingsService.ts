import type { AccessArea, AccessLevel, AccessRole, AccessView, Me, ModelSettings, ProviderId } from '@/types';
import { api } from './http';

/** There is no login yet: the signed-in user's id identifies the caller, and the API serves Admins only. */
const as = (userId: string) => ({ 'X-AAE-User': userId });

export const settingsService = {
  get(userId: string): Promise<ModelSettings> {
    return api<ModelSettings>('/settings/models', { headers: as(userId) });
  },
  /** `apiKey` omitted keeps the saved key; `clearKey` removes it. */
  saveProvider(userId: string, provider: ProviderId, body: { apiKey?: string; clearKey?: boolean; inferenceModel?: string }): Promise<ModelSettings> {
    return api<ModelSettings>(`/settings/providers/${provider}`, { method: 'PUT', body, headers: as(userId) });
  },
  testProvider(userId: string, provider: ProviderId): Promise<{ ok: boolean; model: string | null; message: string }> {
    return api(`/settings/providers/${provider}/test`, { method: 'POST', headers: as(userId) });
  },
  saveDefault(userId: string, provider: ProviderId | null, model?: string): Promise<ModelSettings> {
    return api<ModelSettings>('/settings/default', { method: 'PUT', body: { provider, model }, headers: as(userId) });
  },
  saveEmbedding(userId: string, body: { provider: string; model: string; dim?: number }): Promise<ModelSettings> {
    return api<ModelSettings>('/settings/embedding', { method: 'PUT', body, headers: as(userId) });
  },
  saveAgentModel(userId: string, role: string, provider: ProviderId | null, model?: string): Promise<ModelSettings> {
    return api<ModelSettings>(`/settings/agents/${encodeURIComponent(role)}`, { method: 'PUT', body: { provider, model }, headers: as(userId) });
  },

  // ---- access: users, groups, project members (the acting user is sent by the http layer) ----
  me(): Promise<Me> {
    return api<Me>('/me');
  },
  access(): Promise<AccessView> {
    return api<AccessView>('/settings/access');
  },
  createUser(body: { name: string; email: string; title?: string; platformAdmin?: boolean }): Promise<AccessView> {
    return api<AccessView>('/settings/access/users', { method: 'POST', body });
  },
  updateUser(id: string, body: { name?: string; title?: string; platformAdmin?: boolean; active?: boolean }): Promise<AccessView> {
    return api<AccessView>(`/settings/access/users/${encodeURIComponent(id)}`, { method: 'PATCH', body });
  },
  createGroup(body: { name: string; description?: string; memberIds?: string[] }): Promise<AccessView> {
    return api<AccessView>('/settings/access/groups', { method: 'POST', body });
  },
  setGroupMembers(id: string, userIds: string[]): Promise<AccessView> {
    return api<AccessView>(`/settings/access/groups/${encodeURIComponent(id)}/members`, { method: 'PUT', body: { userIds } });
  },
  deleteGroup(id: string): Promise<AccessView> {
    return api<AccessView>(`/settings/access/groups/${encodeURIComponent(id)}`, { method: 'DELETE' });
  },
  setMember(projectId: string, body: { subjectType: 'user' | 'group'; subjectId: string; role: AccessRole; access?: Partial<Record<AccessArea, AccessLevel>> }): Promise<AccessView> {
    return api<AccessView>(`/settings/access/projects/${encodeURIComponent(projectId)}/members`, { method: 'PUT', body });
  },
  removeMember(projectId: string, subjectType: 'user' | 'group', subjectId: string): Promise<AccessView> {
    return api<AccessView>(`/settings/access/projects/${encodeURIComponent(projectId)}/members/${subjectType}/${encodeURIComponent(subjectId)}`, { method: 'DELETE' });
  },
  setEnforce(enabled: boolean): Promise<AccessView> {
    return api<AccessView>('/settings/access/enforce', { method: 'PUT', body: { enabled } });
  },
};
