import type { AgentSetup, CodingAgent, CodingAgentList, CodingClient, ProjectCodingAgents, TicketType } from '@/types';
import { api } from './http';

const project = (projectId: string) => `/projects/${encodeURIComponent(projectId)}`;

export type SetupRequest = { client: CodingClient; repositoryId?: string; transport: 'stdio' | 'http'; mcpUrl?: string; mcpDir?: string };

/** Coding agents: the tools that write code in a developer's repository and work tickets through the AAE MCP server. */
export const codingAgentService = {
  /** Admin: every coding agent (enabled or not) and the tools a coding agent can be. */
  list(): Promise<CodingAgentList> {
    return api<CodingAgentList>('/settings/coding-agents');
  },
  add(body: { name: string; client: CodingClient; description?: string; ticketTypes?: TicketType[] }): Promise<CodingAgent> {
    return api<CodingAgent>('/settings/coding-agents', { method: 'POST', body });
  },
  update(id: string, body: { client?: CodingClient; description?: string; ticketTypes?: TicketType[]; enabled?: boolean }): Promise<CodingAgent> {
    return api<CodingAgent>(`/settings/coding-agents/${encodeURIComponent(id)}`, { method: 'PATCH', body });
  },
  /** The coding agents and which of them the project supports. */
  forProject(projectId: string): Promise<ProjectCodingAgents> {
    return api<ProjectCodingAgents>(`${project(projectId)}/coding-agents`);
  },
  /** Choose the agents a project supports; `null` = every enabled coding agent again. */
  setForProject(projectId: string, agentIds: string[] | null, by: string): Promise<ProjectCodingAgents> {
    return api<ProjectCodingAgents>(`${project(projectId)}/coding-agents`, { method: 'PUT', body: { agentIds, by } });
  },
  /** The instruction file and MCP configuration to copy into a repository. */
  setup(projectId: string, request: SetupRequest): Promise<AgentSetup> {
    const { client, repositoryId, transport, mcpUrl, mcpDir } = request;
    return api<AgentSetup>(`${project(projectId)}/agent-setup`, { query: { client, repositoryId, transport, mcpUrl: transport === 'http' ? mcpUrl : undefined, mcpDir: transport === 'stdio' ? mcpDir : undefined } });
  },
};
