import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ meta: vi.fn(), list: vi.fn(), create: vi.fn(), suggest: vi.fn(), transition: vi.fn(), update: vi.fn(), agents: vi.fn() }));
vi.mock('@/services/ticketService', () => ({ ticketService: svc }));
vi.mock('@/services/projectService', () => ({ projectService: { getOnboardingOptions: () => Promise.resolve({ users: [{ id: 'u1', name: 'Arjun Kumar', email: '', role: '' }] }) } }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae', name: 'Agentic Architecture Evolution' }, user: { id: 'u1', name: 'Arjun Kumar' }, projectsError: undefined, refreshProjects: vi.fn() }) }));
const navigate = vi.hoisted(() => vi.fn());
vi.mock('react-router-dom', async (orig) => ({ ...(await orig<Record<string, unknown>>()), useNavigate: () => navigate }));

import TicketsPage from './TicketsPage';

const types = [
  ['architecture-change-request', 'Architecture Change Request', []], ['impact-analysis-task', 'Impact Analysis Task', []], ['governance-review', 'Governance Review', []],
  ['task', 'Task', ['architecture-change-request']], ['bug', 'Bug', ['architecture-change-request']],
].map(([id, label, parents]) => ({ id, label, description: `${label} desc`, parents }));
const meta = {
  types, priorities: ['Highest', 'High', 'Medium', 'Low', 'Lowest'], linkTypes: ['blocks', 'is blocked by', 'relates to'], counts: {},
  statuses: [['incoming', 'Incoming', ['triaged', 'in-progress', 'done']], ['triaged', 'Triaged', ['in-progress']], ['in-progress', 'In Progress', ['done']], ['awaiting-input', 'Awaiting Input', ['in-progress']], ['done', 'Done', ['in-progress']]]
    .map(([id, label, transitions]) => ({ id, label, transitions })),
};
const ticket = (o = {}) => ({ projectId: 'aae', key: 'AAE-1', number: 1, type: 'architecture-change-request', title: 'Gift cards', description: '', status: 'incoming', priority: 'Medium', assignee: null, assigneeType: null, reporter: 'analysis', parentKey: null, labels: [], architecture: {}, artifacts: [], source: {}, createdAt: '2026-11-15T10:00:00+00:00', updatedAt: '2026-11-15T10:00:00+00:00', resolvedAt: null, ...o });
const open = () => render(<MemoryRouter><TicketsPage /></MemoryRouter>);

beforeEach(() => {
  vi.clearAllMocks();
  svc.meta.mockResolvedValue(meta);
  svc.agents.mockResolvedValue([{ id: 'code-generation', name: 'Code Generation Agent', description: '', ticketTypes: ['task'], enabled: true, createdAt: '' }, { id: 'old', name: 'Old Agent', description: '', ticketTypes: [], enabled: false, createdAt: '' }]);
  svc.list.mockResolvedValue([
    ticket(),
    ticket({ key: 'AAE-2', number: 2, type: 'task', title: 'Add endpoint', parentKey: 'AAE-1', assignee: 'Arjun Kumar', assigneeType: 'user', status: 'in-progress', priority: 'High' }),
    ticket({ key: 'AAE-4', number: 4, type: 'task', title: 'Generate code', parentKey: 'AAE-1', assignee: 'Code Generation Agent', assigneeType: 'agent' }),
    ticket({ key: 'AAE-3', number: 3, type: 'task', title: 'Write tests', parentKey: 'AAE-1', status: 'done' }),
  ]);
});

describe('Tickets page', () => {
  it('lists tickets with queue counts and filters by queue, type and search', async () => {
    open();
    expect(await screen.findByRole('link', { name: 'AAE-2' })).toHaveAttribute('href', '/tickets/AAE-2');
    const rail = screen.getByLabelText('Ticket queues');
    expect(within(rail).getByRole('button', { name: /All Tickets\s*4/ })).toBeInTheDocument();
    expect(within(rail).getByRole('button', { name: /My Open Tickets\s*1/ })).toBeInTheDocument();
    fireEvent.click(within(rail).getByRole('button', { name: /^Done/ }));
    expect(screen.queryByRole('link', { name: 'AAE-2' })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'AAE-3' })).toBeInTheDocument();
    fireEvent.click(within(rail).getByRole('button', { name: /All Tickets/ }));
    fireEvent.change(screen.getByLabelText('Filter by type'), { target: { value: 'architecture-change-request' } });
    expect(screen.getAllByRole('link', { name: /AAE-\d/ })).toHaveLength(1);
    fireEvent.change(screen.getByLabelText('Filter by type'), { target: { value: '' } });
    fireEvent.change(screen.getByLabelText('Search tickets'), { target: { value: 'endpoint' } });
    expect(screen.getAllByRole('link', { name: /AAE-\d/ }).map((a) => a.textContent)).toEqual(['AAE-2']);
  });

  it('assigns a ticket to a user or an agent straight from the list, and shows each agent queue', async () => {
    svc.update.mockResolvedValue({});
    open();
    const sel = await screen.findByLabelText('Assignee of AAE-1');
    const groups = Array.from(sel.querySelectorAll('optgroup')).map((g) => [g.label, Array.from(g.querySelectorAll('option')).map((o) => o.textContent)]);
    expect(groups).toEqual([['Users', ['Arjun Kumar']], ['Agents', ['Code Generation Agent']]]);  // the disabled agent is not offered
    fireEvent.change(sel, { target: { value: 'agent:Code Generation Agent' } });
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('aae', 'AAE-1', { assignee: 'Code Generation Agent', assigneeType: 'agent', by: 'Arjun Kumar' }));
    fireEvent.change(screen.getByLabelText('Assignee of AAE-2'), { target: { value: '' } });
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('aae', 'AAE-2', { assignee: null, assigneeType: null, by: 'Arjun Kumar' }));
    const rail = screen.getByLabelText('Ticket queues');
    expect(within(rail).queryByRole('button', { name: /Old Agent/ })).not.toBeInTheDocument();
    fireEvent.click(within(rail).getByRole('button', { name: /Code Generation Agent\s*1/ }));
    expect(screen.getAllByRole('link', { name: /AAE-\d/ }).map((a) => a.textContent)).toEqual(['AAE-4']);
  });

  it('shows the board and moves a ticket through the workflow', async () => {
    svc.transition.mockResolvedValue({});
    open();
    fireEvent.click(await screen.findByRole('button', { name: /Board/ }));
    const col = screen.getByLabelText('In Progress column');
    expect(within(col).getByText('Add endpoint')).toBeInTheDocument();
    fireEvent.change(within(col).getByLabelText('Move AAE-2'), { target: { value: 'done' } });
    await waitFor(() => expect(svc.transition).toHaveBeenCalledWith('aae', 'AAE-2', 'done', 'Arjun Kumar'));
  });

  it('creates a ticket: type cards, AA-RAG preview with linkable artifacts, parent rules', async () => {
    svc.suggest.mockResolvedValue({
      title: 'Support gift cards', impact: 'High', impactedSystems: [{ name: 'app/orders.py', detail: 'function create_order', repository: 'shop' }],
      technology: ['Python'], standards: [{ id: 'security', title: 'Security Standard', version: '1.0' }], totalArtifacts: 5,
      artifacts: [{ kind: 'diagram', title: 'Component view: M1', subtitle: 'Mermaid diagram', ref: '/requirements/BR-1' }], allArtifacts: [],
    });
    svc.create.mockResolvedValue(ticket({ key: 'AAE-4' }));
    open();
    fireEvent.click(await screen.findByRole('button', { name: /Create Ticket/ }));
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getAllByRole('radio')).toHaveLength(5);
    expect(within(dialog).getByRole('radio', { name: 'Task' })).toBeChecked();
    expect(within(dialog).getByRole('button', { name: /Generate with AA-RAG/ })).toBeDisabled();
    fireEvent.change(within(dialog).getByPlaceholderText(/Describe the requirement/), { target: { value: 'Support gift card payments.' } });
    fireEvent.click(within(dialog).getByRole('button', { name: /Generate with AA-RAG/ }));
    expect(await within(dialog).findByText('High Impact')).toBeInTheDocument();
    expect(within(dialog).queryByText(/Related Decisions/)).not.toBeInTheDocument();
    expect(within(dialog).getByLabelText(/^Title/)).toHaveValue('Support gift cards');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Link Component view: M1' }));
    expect(within(dialog).getByRole('button', { name: 'Remove Component view: M1' })).toHaveAttribute('aria-pressed', 'true');
    expect(within(dialog).getByRole('button', { name: /View all suggested artifacts \(5\)/ })).toBeInTheDocument();

    expect(within(dialog).queryByRole('radio', { name: /Requirement|Sub-task|ADR|Artifact Update/ })).not.toBeInTheDocument();
    fireEvent.change(within(dialog).getByLabelText(/^Parent/), { target: { value: 'AAE-1' } });
    fireEvent.change(within(dialog).getByLabelText('Assignee'), { target: { value: 'agent:Code Generation Agent' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Create Ticket' }));
    await waitFor(() => expect(svc.create).toHaveBeenCalledWith('aae', expect.objectContaining({ type: 'task', title: 'Support gift cards', parentKey: 'AAE-1', priority: 'Medium', by: 'Arjun Kumar', assignee: 'Code Generation Agent', assigneeType: 'agent',
      artifacts: [expect.objectContaining({ title: 'Component view: M1' })] })));
    await waitFor(() => expect(navigate).toHaveBeenCalledWith('/tickets/AAE-4'));
  });
});
