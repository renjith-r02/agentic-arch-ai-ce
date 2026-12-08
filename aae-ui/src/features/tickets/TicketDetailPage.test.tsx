import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ meta: vi.fn(), list: vi.fn(), get: vi.fn(), update: vi.fn(), transition: vi.fn(), comment: vi.fn(), link: vi.fn(), unlink: vi.fn(), remove: vi.fn(), agents: vi.fn() }))
const stdSvc = vi.hoisted(() => ({ list: vi.fn(), get: vi.fn() }));
vi.mock('@/services/standardsService', () => ({ standardsService: stdSvc }));;
vi.mock('@/services/ticketService', () => ({ ticketService: svc }));
vi.mock('@/services/projectService', () => ({ projectService: { getOnboardingOptions: () => Promise.resolve({ users: [{ id: 'u1', name: 'Arjun Kumar', email: '', role: '' }] }) } }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae', name: 'AAE' }, user: { id: 'u1', name: 'Arjun Kumar' }, projectsError: undefined, refreshProjects: vi.fn() }) }));

import TicketDetailPage from './TicketDetailPage';

const detail = {
  projectId: 'aae', key: 'AAE-2', number: 2, type: 'task', title: 'Add endpoint', description: 'Create POST /orders', status: 'incoming', priority: 'High', assignee: null, assigneeType: null, reporter: 'analysis',
  parentKey: 'AAE-1', labels: ['M1'], architecture: {}, standards: [{ id: 'security', version: '1.0', title: 'Security Standards', category: 'security', techStack: null, available: true, latestVersion: '1.1', outdated: true, rules: [{ level: 'Required', title: 'Never log secrets', description: 'No tokens in logs' }] }], artifacts: [{ kind: 'brief', title: 'Implementation brief v1', subtitle: 'M1', ref: '/requirements/BR-0001' }],
  source: { kind: 'brief', briefVersion: 1 }, createdAt: '2026-11-15T10:00:00+00:00', updatedAt: '2026-11-15T10:00:00+00:00', resolvedAt: null,
  parent: { key: 'AAE-1', title: 'Gift cards', type: 'architecture-change-request' }, children: [], links: [{ type: 'blocks', key: 'AAE-5', title: 'Bug', status: 'incoming', ticketType: 'bug' }],
  comments: [{ id: 1, author: 'ann', body: 'looks fine', createdAt: '2026-11-15T10:00:00+00:00' }], activity: [{ actor: 'analysis', action: 'created', detail: 'Task: Add endpoint', at: '2026-11-15T10:00:00+00:00' }], transitions: ['triaged', 'in-progress', 'done'],
};
beforeEach(() => {
  vi.clearAllMocks();
  svc.get.mockResolvedValue(detail);
  stdSvc.list.mockResolvedValue([{ id: 'security', title: 'Security Standards', latestPublished: '1.1' }, { id: 'coding-python', title: 'Python Coding Standards', latestPublished: '1.0' }]);
  stdSvc.get.mockImplementation((id: string) => Promise.resolve({ versions: id === 'security' ? [{ status: 'published', version: '1.1' }, { status: 'published', version: '1.0' }] : [{ status: 'published', version: '1.0' }, { status: 'draft', version: null }] }));
  svc.update.mockResolvedValue(detail);
  svc.agents.mockResolvedValue([{ id: 'code-generation', name: 'Code Generation Agent', description: '', ticketTypes: [], enabled: true, createdAt: '' }]);
  svc.meta.mockResolvedValue({ types: [], priorities: ['Highest', 'High', 'Medium', 'Low', 'Lowest'], linkTypes: ['blocks', 'is blocked by', 'relates to'], statuses: [], counts: {} });
  svc.list.mockResolvedValue([{ ...detail, key: 'AAE-5', title: 'Bug' }, { ...detail, key: 'AAE-1', title: 'Gift cards', type: 'architecture-change-request' }]);
});
const open = () => render(<MemoryRouter initialEntries={['/tickets/AAE-2']}><Routes><Route path="/tickets/:key" element={<TicketDetailPage />} /></Routes></MemoryRouter>);

describe('Ticket detail', () => {
  it('shows the ticket, its parent, links, artifacts, comments and the audit trail', async () => {
    open();
    expect(await screen.findByRole('heading', { name: 'Add endpoint' })).toBeInTheDocument();
    expect(screen.getByText('Create POST /orders')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'AAE-1' })).toHaveAttribute('href', '/tickets/AAE-1');
    expect(screen.getByText(/Generated from the implementation brief v1/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Open' })).toHaveAttribute('href', '/requirements/BR-0001');
    expect(screen.getByText('looks fine')).toBeInTheDocument();
    expect(screen.getByText('Task: Add endpoint', { exact: false })).toBeInTheDocument();
  });

  it('moves the ticket through the workflow, comments and reports a rejected transition', async () => {
    svc.transition.mockResolvedValueOnce(detail).mockRejectedValueOnce(new Error('finish the child tickets first: AAE-3'));
    svc.comment.mockResolvedValue({});
    open();
    const status = await screen.findByLabelText('Status');
    expect(Array.from((status as HTMLSelectElement).options).map((o) => o.value)).toEqual(['incoming', 'triaged', 'in-progress', 'done']);
    fireEvent.change(status, { target: { value: 'in-progress' } });
    await waitFor(() => expect(svc.transition).toHaveBeenCalledWith('aae', 'AAE-2', 'in-progress', 'Arjun Kumar'));
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'done' } });
    expect(await screen.findByRole('alert')).toHaveTextContent('finish the child tickets first');
    fireEvent.change(screen.getByLabelText('Add a comment'), { target: { value: 'on it' } });
    fireEvent.click(screen.getByRole('button', { name: 'Comment' }));
    await waitFor(() => expect(svc.comment).toHaveBeenCalledWith('aae', 'AAE-2', 'on it', 'Arjun Kumar'));
  });

  it('edits fields, links another ticket and removes a link', async () => {
    svc.update.mockResolvedValue(detail);
    svc.link.mockResolvedValue(detail);
    svc.unlink.mockResolvedValue(undefined);
    open();
    fireEvent.change(await screen.findByLabelText('Assignee'), { target: { value: 'user:Arjun Kumar' } });
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('aae', 'AAE-2', { assignee: 'Arjun Kumar', assigneeType: 'user', by: 'Arjun Kumar' }));
    fireEvent.change(screen.getByLabelText('Assignee'), { target: { value: 'agent:Code Generation Agent' } });
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('aae', 'AAE-2', { assignee: 'Code Generation Agent', assigneeType: 'agent', by: 'Arjun Kumar' }));
    fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Add orders endpoint' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('aae', 'AAE-2', { title: 'Add orders endpoint', description: 'Create POST /orders', by: 'Arjun Kumar' }));
    fireEvent.change(screen.getByLabelText('Ticket to link'), { target: { value: 'AAE-1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Link' }));
    await waitFor(() => expect(svc.link).toHaveBeenCalledWith('aae', 'AAE-2', 'AAE-1', 'relates to', 'Arjun Kumar'));
    fireEvent.click(screen.getByRole('button', { name: 'Remove link to AAE-5' }));
    await waitFor(() => expect(svc.unlink).toHaveBeenCalledWith('aae', 'AAE-2', 'AAE-5'));
  });

  it('shows the tagged standards at their version with rules, offers the newer one, and tags another at a chosen version', async () => {
    open();
    const sec = await screen.findByText('Security Standards');
    expect(sec.closest('details')).toHaveTextContent('v1.0');
    expect(sec.closest('details')).toHaveTextContent('v1.1 available');
    expect(sec.closest('details')).toHaveTextContent('Never log secrets');
    fireEvent.click(screen.getByRole('button', { name: 'Move to v1.1' }));
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('aae', 'AAE-2', expect.objectContaining({ standards: [{ id: 'security', version: '1.1' }] })));

    fireEvent.change(await screen.findByLabelText('Standard'), { target: { value: 'coding-python' } });
    await waitFor(() => expect(screen.getByLabelText('Version')).toHaveValue('1.0'));  // only published versions are offered; the draft is not
    fireEvent.click(screen.getByRole('button', { name: 'Tag standard' }));
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('aae', 'AAE-2', expect.objectContaining({ standards: [{ id: 'security', version: '1.0' }, { id: 'coding-python', version: '1.0' }] })));
    fireEvent.click(screen.getByRole('button', { name: 'Remove Security Standards' }));
    await waitFor(() => expect(svc.update).toHaveBeenLastCalledWith('aae', 'AAE-2', expect.objectContaining({ standards: [] })));
  });
});

describe('Ticket tags', () => {
  it('shows the tags, adds a custom tag (sprint, release date) and keeps the existing ones', async () => {
    svc.get.mockResolvedValue({ ...detail, labels: ['M1', 'layer:ui'] });
    open();
    const tags = await screen.findByRole('list', { name: 'Tags' });
    expect(tags).toHaveTextContent('M1');
    expect(tags).toHaveTextContent('layer:ui');
    fireEvent.change(screen.getByLabelText('Add tag'), { target: { value: ' sprint:24 ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add' }));
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('aae', 'AAE-2', expect.objectContaining({ labels: ['M1', 'layer:ui', 'sprint:24'] })));
  });

  it('removes a tag', async () => {
    svc.get.mockResolvedValue({ ...detail, labels: ['M1', 'release:2026-12-15'] });
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Remove tag release:2026-12-15' }));
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('aae', 'AAE-2', expect.objectContaining({ labels: ['M1'] })));
  });

  it('does not add an empty or duplicate tag', async () => {
    svc.get.mockResolvedValue({ ...detail, labels: ['sprint:24'] });
    open();
    const add = await screen.findByRole('button', { name: 'Add' });
    expect(add).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Add tag'), { target: { value: 'Sprint:24' } });
    expect(add).toBeDisabled();
    expect(svc.update).not.toHaveBeenCalled();
  });
});
