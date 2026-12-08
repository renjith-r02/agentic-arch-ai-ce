import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ meta: vi.fn(), list: vi.fn(), agents: vi.fn() }));
vi.mock('@/services/ticketService', () => ({ ticketService: svc }));
vi.mock('@/services/projectService', () => ({ projectService: { getOnboardingOptions: () => Promise.resolve({ users: [] }) } }));
const can = vi.hoisted(() => vi.fn());
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae', name: 'AAE' }, user: { id: 'u', name: 'Jamie Lin', role: 'Engineer' }, can, projectsError: undefined, refreshProjects: vi.fn() }) }));

import TicketsPage from './TicketsPage';

describe('Tickets for a read-only user', () => {
  it('cannot create tickets or change assignees', async () => {
    can.mockImplementation((area: string, level = 'write') => area === 'tickets' && level === 'read');
    svc.meta.mockResolvedValue({ types: [], statuses: [], priorities: [], linkTypes: [], counts: {} });
    svc.agents.mockResolvedValue([]);
    svc.list.mockResolvedValue([{ projectId: 'aae', key: 'AAE-1', number: 1, type: 'task', title: 'A task', description: '', status: 'incoming', priority: 'Medium', assignee: null, assigneeType: null, reporter: 'x', parentKey: null, labels: [], architecture: {}, artifacts: [], source: {}, createdAt: '2026-11-15T10:00:00+00:00', updatedAt: '2026-11-15T10:00:00+00:00', resolvedAt: null }]);
    render(<MemoryRouter><TicketsPage /></MemoryRouter>);
    expect(await screen.findByRole('link', { name: 'AAE-1' })).toBeInTheDocument();  // can still read
    expect(screen.getByRole('button', { name: /Create Ticket/ })).toBeDisabled();
    expect(screen.getByLabelText('Assignee of AAE-1')).toBeDisabled();
    expect(can).toHaveBeenCalledWith('tickets', 'write');
  });
});
