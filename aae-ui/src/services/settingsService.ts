import type { Me, ModelSettings, ProviderId } from '@/types';
import { api } from './http';

export const settingsService = {
  get(): Promise<ModelSettings> {
    return api<ModelSettings>('/settings/models');
  },
  /** `apiKey` omitted keeps the saved key; `clearKey` removes it. */
  saveProvider(provider: ProviderId, body: { apiKey?: string; clearKey?: boolean; inferenceModel?: string }): Promise<ModelSettings> {
    return api<ModelSettings>(`/settings/providers/${provider}`, { method: 'PUT', body });
  },
  testProvider(provider: ProviderId): Promise<{ ok: boolean; model: string | null; message: string }> {
    return api(`/settings/providers/${provider}/test`, { method: 'POST' });
  },
  saveDefault(provider: ProviderId | null, model?: string): Promise<ModelSettings> {
    return api<ModelSettings>('/settings/default', { method: 'PUT', body: { provider, model } });
  },
  saveEmbedding(body: { provider: string; model: string; dim?: number }): Promise<ModelSettings> {
    return api<ModelSettings>('/settings/embedding', { method: 'PUT', body });
  },
  saveAgentModel(role: string, provider: ProviderId | null, model?: string): Promise<ModelSettings> {
    return api<ModelSettings>(`/settings/agents/${encodeURIComponent(role)}`, { method: 'PUT', body: { provider, model } });
  },

  /** The local user (AAE runs on your machine for one developer: no login, full access). */
  me(): Promise<Me> {
    return api<Me>('/me');
  },
};
