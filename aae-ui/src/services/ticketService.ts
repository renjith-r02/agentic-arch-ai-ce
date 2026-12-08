import type { AnalysisJob, Agent, CreateTicketRequest, Ticket, TicketDetail, TicketLinkType, TicketMeta, TicketStatus, TicketSuggestion, TicketType } from '@/types';
import { api } from './http';

const base = (projectId: string) => `/projects/${encodeURIComponent(projectId)}/tickets`;
const one = (projectId: string, key: string) => `${base(projectId)}/${encodeURIComponent(key)}`;

export interface TicketQuery {
  status?: TicketStatus;
  type?: TicketType;
  assignee?: string;
  reporter?: string;
  parentKey?: string;
  q?: string;
}

export const ticketService = {
  /** Analyze a Task or Bug and save the result on the ticket (`analysis` of the ticket). Job. */
  analyze(projectId: string, key: string): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${one(projectId, key)}/analysis`, { method: 'POST' });
  },
  /** AI agents that can be assigned tickets. */
  agents(): Promise<Agent[]> {
    return api<Agent[]>('/agents');
  },
  meta(projectId: string): Promise<TicketMeta> {
    return api<TicketMeta>(`${base(projectId)}/meta`);
  },
  list(projectId: string, query: TicketQuery = {}): Promise<Ticket[]> {
    return api<Ticket[]>(base(projectId), { query: { ...query } });
  },
  get(projectId: string, key: string): Promise<TicketDetail> {
    return api<TicketDetail>(one(projectId, key));
  },
  create(projectId: string, body: CreateTicketRequest): Promise<Ticket> {
    return api<Ticket>(base(projectId), { method: 'POST', body });
  },
  /** AA-RAG preview: impacted systems, related decisions, technology / standards and artifacts to link. */
  suggest(projectId: string, type: TicketType, description: string): Promise<TicketSuggestion> {
    return api<TicketSuggestion>(`${base(projectId)}/suggest`, { method: 'POST', body: { type, description } });
  },
  update(projectId: string, key: string, patch: Partial<Pick<Ticket, 'title' | 'description' | 'priority' | 'assignee' | 'assigneeType' | 'labels'>> & { standards?: Array<{ id: string; version?: string }>; by?: string }): Promise<TicketDetail> {
    return api<TicketDetail>(one(projectId, key), { method: 'PATCH', body: patch });
  },
  transition(projectId: string, key: string, status: TicketStatus, by?: string): Promise<TicketDetail> {
    return api<TicketDetail>(`${one(projectId, key)}/transition`, { method: 'POST', body: { status, by } });
  },
  comment(projectId: string, key: string, body: string, by?: string): Promise<unknown> {
    return api(`${one(projectId, key)}/comments`, { method: 'POST', body: { body, by } });
  },
  link(projectId: string, key: string, other: string, type: TicketLinkType, by?: string): Promise<TicketDetail> {
    return api<TicketDetail>(`${one(projectId, key)}/links`, { method: 'POST', body: { key: other, type, by } });
  },
  unlink(projectId: string, key: string, other: string): Promise<void> {
    return api<void>(`${one(projectId, key)}/links/${encodeURIComponent(other)}`, { method: 'DELETE' });
  },
  remove(projectId: string, key: string): Promise<void> {
    return api<void>(one(projectId, key), { method: 'DELETE' });
  },
};
