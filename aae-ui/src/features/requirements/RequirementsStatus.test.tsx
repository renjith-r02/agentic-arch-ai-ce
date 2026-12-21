import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ list: vi.fn(), summary: vi.fn(), exportUrl: vi.fn(() => '/export') }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae', name: 'AAE' }, projectsError: undefined, refreshProjects: vi.fn(), can: () => true }) }));

import RequirementsPage from './RequirementsPage';

const row = (id: string, rank: number, status: string, over = {}) => ({
  id, externalId: id, title: `Title ${id}`, moscow: 'Must', priority: 'High', impact: 'High', effort: 'Low', quadrant: 'Q1', summary: 's', module: 'm', owner: 'o',
  wiegers: { score: 1, band: 'High', benefit: 1, penalty: 1, cost: 1, risk: 1 }, tasks: [], acceptanceCriteria: [], runId: 'r', rank, statement: 's', subModule: 'x', effortTokens: 1,
  quadrantLabel: 'q', taskDetails: [], impactRationale: '', priorityRationale: '', agentPriority: 'High', agentRank: rank, humanPriority: null, humanRank: null, overridden: false, qualityIssues: [],
  history: [], status, tasksDone: 0, tasksTotal: 0, suggestedStatus: null, ...over });
const byStatus = { 'In Review': 1, Approved: 1, 'In Progress': 1, Implemented: 1, Deferred: 0 };

beforeEach(() => {
  vi.clearAllMocks();
  svc.list.mockResolvedValue([row('R1', 1, 'In Review'), row('R2', 2, 'Approved'), row('R3', 3, 'In Progress', { tasksDone: 1, tasksTotal: 4, suggestedStatus: null }), row('R4', 4, 'Implemented', { tasksDone: 2, tasksTotal: 2 })]);
  svc.summary.mockResolvedValue({ runId: 'r', runName: 'run', total: 4, byMoscow: { Must: 4, Should: 0, Could: 0, "Won't": 0 }, byStatus, avgWiegers: 1, highImpact: 4, estimatedEffort: 4, estimatedEffortUnit: 'coding tokens', overridden: 0, lastUpdated: null, summary: '', documentSummary: '', assumptions: {}, sourceIssues: {} });
});
const open = () => render(<MemoryRouter><RequirementsPage /></MemoryRouter>);

describe('Requirements status', () => {
  it('shows each requirement\'s status with its task progress and the suggestion from its tickets', async () => {
    svc.list.mockResolvedValue([row('R3', 1, 'Approved', { tasksDone: 0, tasksTotal: 4, suggestedStatus: 'In Progress' }), row('R4', 2, 'In Progress', { tasksDone: 2, tasksTotal: 2, suggestedStatus: 'Implemented' })]);
    open();
    const table = await screen.findByRole('table');
    expect(within(table).getByRole('columnheader', { name: 'Status' })).toBeInTheDocument();
    const r3 = within(table).getByText('R3').closest('tr')!;
    expect(within(r3).getByText('Approved')).toBeInTheDocument();
    expect(r3).toHaveTextContent('0/4 tasks');
    expect(r3).toHaveTextContent('→ In Progress?');
    expect(within(within(table).getByText('R4').closest('tr')!).getByText('In Progress')).toBeInTheDocument();
  });

  it('filters by status, with the counts of each status, and "Clear all" resets it', async () => {
    open();
    await screen.findByText('Title R1');
    const group = screen.getByRole('group', { name: 'Status' });
    expect(within(group).getByLabelText('In Review (1)')).toBeChecked();
    expect(within(group).getByLabelText('Implemented (1)')).toBeChecked();
    fireEvent.click(within(group).getByLabelText('Implemented (1)'));
    fireEvent.click(within(group).getByLabelText('In Review (1)'));
    expect(screen.queryByText('Title R4')).not.toBeInTheDocument();
    expect(screen.queryByText('Title R1')).not.toBeInTheDocument();
    expect(screen.getByText('Title R2')).toBeInTheDocument();
    expect(screen.getByText('Title R3')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Clear all' }));
    expect(screen.getByText('Title R4')).toBeInTheDocument();
    expect(screen.getByText('Title R1')).toBeInTheDocument();
  });

  it('treats requirements from older runs without a status as Draft', async () => {
    svc.list.mockResolvedValue([{ ...row('R1', 1, 'In Review'), status: undefined }]);
    open();
    const r1 = (await screen.findByText('R1')).closest('tr')!;
    expect(within(r1).getByText('In Review')).toBeInTheDocument();
  });
});

describe('Hide filters', () => {
  it('hides the filter column so the table gets the full width, and remembers it', async () => {
    localStorage.removeItem('aae.requirements.showFilters');
    const { unmount } = render(<MemoryRouter><RequirementsPage /></MemoryRouter>);
    await screen.findByText('Title R1');
    expect(screen.getByRole('group', { name: 'Status' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Hide filters' }));
    expect(screen.queryByRole('group', { name: 'Status' })).not.toBeInTheDocument();
    expect(screen.getByText('Title R1')).toBeInTheDocument();
    unmount();
    render(<MemoryRouter><RequirementsPage /></MemoryRouter>);
    await screen.findByText('Title R1');
    expect(screen.queryByRole('group', { name: 'Status' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Show filters' }));
    expect(screen.getByRole('group', { name: 'Status' })).toBeInTheDocument();
    localStorage.removeItem('aae.requirements.showFilters');
  });
});

describe('Imported requirements', () => {
  it('are offered next to the analysis, listed last whatever the sorting, and shown without scores', async () => {
    svc.list.mockResolvedValue([row('OLD', 9, 'Implemented', { imported: true, moscow: "Won't", priority: 'High' }), row('LOW', 2, 'In Review', { priority: 'Low' })]);
    open();
    const old = (await screen.findByText('OLD')).closest('tr')!;
    expect(old).toHaveTextContent('Implemented');
    expect(old).toHaveTextContent('not scored');
    expect(within(old).queryByText('High')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Priority' }));
    expect(screen.getAllByText(/^Title /).map((e) => e.textContent)).toEqual(['Title LOW', 'Title OLD']);
    expect(screen.getByRole('link', { name: 'Import existing requirements' })).toHaveAttribute('href', '/requirements/import');
  });
});
