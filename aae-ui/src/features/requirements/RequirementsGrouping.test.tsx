import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ list: vi.fn(), summary: vi.fn(), exportUrl: vi.fn(() => '/export') }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
const project = vi.hoisted(() => ({ id: 'aae' }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: project.id, name: 'Project' }, projectsError: undefined, refreshProjects: vi.fn(), can: () => true }) }));

import RequirementsPage from './RequirementsPage';

const row = (id: string, rank: number, module: string | undefined) => ({
  id, externalId: id, title: `Title ${id}`, moscow: 'Must', priority: 'High', impact: 'High', effort: 'Low', quadrant: 'Q1', summary: 's', module, owner: 'o',
  wiegers: { score: 1, band: 'High', benefit: 1, penalty: 1, cost: 1, risk: 1 }, tasks: [], acceptanceCriteria: [], runId: 'r', rank, statement: 's', subModule: 'x', effortTokens: 1,
  quadrantLabel: 'q', taskDetails: [], impactRationale: '', priorityRationale: '', agentPriority: 'High', agentRank: rank, humanPriority: null, humanRank: null, overridden: false, qualityIssues: [],
  history: [], status: 'In Review', tasksDone: 0, tasksTotal: 0, suggestedStatus: null });

const open = () => render(<MemoryRouter><RequirementsPage /></MemoryRouter>);
/** The text of the table rows in order: group headers show as "# Module (n)", requirements as their id. */
const outline = () => within(screen.getByRole('table')).getAllByRole('row').slice(1).map((tr) => (tr.querySelector('th') ? `# ${tr.textContent}` : tr.querySelectorAll('td')[1]?.textContent ?? ''));
const header = (name: RegExp) => screen.getByRole('button', { name });

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  project.id = 'aae';
  svc.list.mockResolvedValue([row('R1', 1, 'Orders'), row('R2', 2, 'Billing'), row('R3', 3, 'Orders'), row('R4', 4, undefined), row('R5', 5, 'Accounts')]);
  svc.summary.mockResolvedValue({ runId: 'r', runName: 'run', total: 5, byMoscow: { Must: 5, Should: 0, Could: 0, "Won't": 0 }, avgWiegers: 1, highImpact: 5, estimatedEffort: 5, estimatedEffortUnit: 'coding tokens', overridden: 0, lastUpdated: null, summary: '', documentSummary: '', assumptions: {}, sourceIssues: {} });
});

describe('Group requirements by module', () => {
  it('offers a grouping selector, off by default (the plain ranked list)', async () => {
    open();
    const select = await screen.findByLabelText('Group by');
    expect(select).toHaveValue('none');
    expect(Array.from((select as HTMLSelectElement).options).map((o) => o.text)).toEqual(['None', 'Module']);
    expect(outline()).toHaveLength(5);  // one row per requirement
    expect(outline().some((o) => o.startsWith('# '))).toBe(false);  // no module headers
    expect(screen.queryByRole('button', { name: /Collapse all/ })).not.toBeInTheDocument();
  });

  it('groups under module headers: sorted alphabetically, "Unassigned" last, with counts, keeping the listing order inside a group', async () => {
    open();
    fireEvent.change(await screen.findByLabelText('Group by'), { target: { value: 'module' } });
    expect(outline()).toEqual(['# Accounts1 requirement', 'R5', '# Billing1 requirement', 'R2', '# Orders2 requirements', 'R1', 'R3', '# Unassigned1 requirement', 'R4']);
    expect(header(/Orders/)).toHaveAttribute('aria-expanded', 'true');
  });

  it('collapses and expands each module section', async () => {
    open();
    fireEvent.change(await screen.findByLabelText('Group by'), { target: { value: 'module' } });
    fireEvent.click(header(/Orders/));
    expect(header(/Orders/)).toHaveAttribute('aria-expanded', 'false');
    expect(outline()).toEqual(['# Accounts1 requirement', 'R5', '# Billing1 requirement', 'R2', '# Orders2 requirements', '# Unassigned1 requirement', 'R4']);
    fireEvent.click(header(/Orders/));
    expect(outline()).toContain('R3');
    // collapse / expand all
    fireEvent.click(screen.getByRole('button', { name: 'Collapse all' }));
    expect(outline().every((o) => o.startsWith('# '))).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Expand all' }));
    expect(outline()).toHaveLength(9);
  });

  it('never shows an empty module: filtering removes the groups that have nothing left', async () => {
    open();
    fireEvent.change(await screen.findByLabelText('Group by'), { target: { value: 'module' } });
    fireEvent.change(screen.getByPlaceholderText('Search requirements...'), { target: { value: 'R3' } });
    expect(outline()).toEqual(['# Orders1 requirement', 'R3']);
    fireEvent.change(screen.getByPlaceholderText('Search requirements...'), { target: { value: 'nothing matches' } });
    expect(screen.getByText('No requirements match the current filters.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Orders/ })).not.toBeInTheDocument();
  });

  it('remembers the grouping and the collapsed sections after a reload, per project', async () => {
    open();
    fireEvent.change(await screen.findByLabelText('Group by'), { target: { value: 'module' } });
    fireEvent.click(header(/Billing/));
    cleanup();  // "reload the page"
    open();
    await screen.findByLabelText('Group by');
    expect(screen.getByLabelText('Group by')).toHaveValue('module');
    expect(header(/Billing/)).toHaveAttribute('aria-expanded', 'false');
    expect(header(/Orders/)).toHaveAttribute('aria-expanded', 'true');
    cleanup();
    project.id = 'other';  // another project has its own collapsed sections, but keeps the chosen grouping
    open();
    await screen.findByLabelText('Group by');
    expect(header(/Billing/)).toHaveAttribute('aria-expanded', 'true');
    fireEvent.change(screen.getByLabelText('Group by'), { target: { value: 'none' } });
    expect(outline().some((o) => o.startsWith('# '))).toBe(false);
  });
});
