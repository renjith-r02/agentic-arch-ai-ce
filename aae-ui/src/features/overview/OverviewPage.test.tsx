import { fireEvent, render, screen, within } from '@testing-library/react';
import type * as Router from 'react-router-dom';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ get: vi.fn() }));
const session = vi.hoisted(() => ({ setCurrentProject: vi.fn() }));
const nav = vi.hoisted(() => vi.fn());
vi.mock('@/services/overviewService', () => ({ overviewService: svc }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae' }, setCurrentProject: session.setCurrentProject }) }));
vi.mock('react-router-dom', async (orig) => ({ ...(await orig<typeof Router>()), useNavigate: () => nav }));

import OverviewPage from './OverviewPage';

const project = (id: string, name: string) => ({ id, name, description: `${name} description`, status: 'Active', team: 'Platform Team', updatedAt: '2026-11-10', updatedBy: 'Ann', icon: 'folder', accent: 'blue' });
const repo = (over = {}) => ({ id: 'aae-api', name: 'aae-api', path: '/code/aae-api', branch: 'main', source: 'local', stacks: ['python', 'docker'], status: 'scanned', visibility: 'internal', autoSync: true,
  lastScanAt: '2026-11-16T10:00:00+00:00', lastScanError: null, graphNodes: 686, graphRelationships: 965, codeIndexPoints: 180, readiness: 82, ...over });
const reqs = (over = {}) => ({ total: 12, byMoscow: { Must: 5, Should: 4, Could: 2, "Won't": 1 }, highImpact: 6, estimatedEffortTokens: 90000, analyzed: 3, withDiagrams: 3, withImpact: 2, overridden: 1, runName: 'r', lastUpdated: '2026-11-16T10:00:00+00:00', ...over });
const overview = {
  totals: { projects: 2, projectsByStatus: { Active: 2 }, repositories: 2, repositoriesScanned: 1, graphNodes: 686, codeIndexPoints: 180, requirements: 12, requirementsAnalyzed: 3,
    byMoscow: { Must: 5, Should: 4, Could: 2, "Won't": 1 }, briefs: 3, standards: 3, standardsPublished: 3, standardsWithDraft: 1, stacks: ['docker', 'node', 'python'] },
  projects: [
    { project: project('aae', 'Agentic Architecture Evolution'), repositories: [repo(), repo({ id: 'aae-ui', name: 'aae-ui', stacks: ['node'], status: 'registered', autoSync: false, lastScanAt: null, graphNodes: 0, codeIndexPoints: 0, readiness: 40 })],
      requirements: reqs(), briefs: 3, standards: [] },
    { project: project('stylesync', 'StyleSync Wardrobe'), repositories: [], requirements: reqs({ total: 0, analyzed: 0, runName: null, lastUpdated: null }), briefs: 0, standards: [] },
  ],
  standards: [
    { id: 'security', category: 'security', categoryLabel: 'Security Standards', techStack: null, title: 'Security Standards', latestPublished: '1.1', hasDraft: false, ruleCount: 6, updatedAt: '2026-11-10T09:00:00+00:00', appliesTo: ['aae', 'stylesync'] },
    { id: 'coding-python', category: 'coding', categoryLabel: 'Coding Standards', techStack: 'Python', title: 'Python Coding Standards', latestPublished: '1.0', hasDraft: true, ruleCount: 6, updatedAt: '2026-11-12T09:00:00+00:00', appliesTo: ['aae'] },
    { id: 'coding-java', category: 'coding', categoryLabel: 'Coding Standards', techStack: 'Java', title: 'Java Coding Standards', latestPublished: null, hasDraft: false, ruleCount: 0, updatedAt: '2026-11-12T09:00:00+00:00', appliesTo: [] },
  ],
};
const open = () => render(<MemoryRouter><OverviewPage /></MemoryRouter>);
beforeEach(() => { vi.clearAllMocks(); svc.get.mockResolvedValue(overview); });

describe('Overview', () => {
  it('shows portfolio totals', async () => {
    open();
    expect(await screen.findByRole('heading', { name: /Projects \(2\)/ })).toBeInTheDocument();
    expect(screen.getByText('2 active')).toBeInTheDocument();
    expect(screen.getByText('1 scanned · 3 stacks')).toBeInTheDocument();
    expect(screen.getByText('180 chunks in the code index')).toBeInTheDocument();
    expect(screen.getByText('3 analyzed · 3 briefs saved')).toBeInTheDocument();
    expect(screen.getByText('3 published · 1 draft')).toBeInTheDocument();
  });

  it('lists all projects with their counts and opens one', async () => {
    open();
    const table = (await screen.findByRole('heading', { name: /Projects \(2\)/ })).closest('section')!;
    expect(within(table).getByText('Agentic Architecture Evolution')).toBeInTheDocument();
    expect(within(table).getByText('current')).toBeInTheDocument();
    expect(within(table).getByText('3/12')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Open StyleSync Wardrobe' }));
    expect(session.setCurrentProject).toHaveBeenCalledWith(expect.objectContaining({ id: 'stylesync' }));
    expect(nav).toHaveBeenCalledWith('/requirements');
  });

  it('shows the knowledge repositories of each project', async () => {
    open();
    const card = (await screen.findByLabelText('Repositories of Agentic Architecture Evolution'));
    expect(within(card).getByText('aae-api')).toBeInTheDocument();
    expect(within(card).getByText('python')).toBeInTheDocument();
    expect(within(card).getByText('686')).toBeInTheDocument();
    expect(within(card).getByText('82%')).toBeInTheDocument();
    expect(within(card).getByText('auto-sync')).toBeInTheDocument();
    expect(within(card).getByText('registered')).toBeInTheDocument();
    expect(within(card).getByText('never')).toBeInTheDocument();
    expect(screen.getByLabelText('Repositories of StyleSync Wardrobe')).toHaveTextContent('No repositories onboarded yet.');
    fireEvent.click(within(card).getByRole('button', { name: 'Manage repositories' }));
    expect(nav).toHaveBeenCalledWith('/repositories');
  });

  it('lists the standards by category with where they apply', async () => {
    open();
    expect(await screen.findByText('Python Coding Standards')).toHaveAttribute('href', '/standards?category=coding&std=coding-python');
    expect(screen.getByText('Coding Standards', { selector: 'th' })).toBeInTheDocument();
    expect(screen.getByText('Security Standards', { selector: 'th' })).toBeInTheDocument();
    expect(screen.getByText('v1.1')).toBeInTheDocument();
    expect(screen.getByText('draft')).toBeInTheDocument();
    expect(screen.getByText('Agentic Architecture Evolution, StyleSync Wardrobe')).toBeInTheDocument(); // security applies to everyone
    expect(screen.getByText('unpublished')).toBeInTheDocument();
    expect(screen.getByText('no project yet')).toBeInTheDocument();
  });

  it('reports a load failure with a retry', async () => {
    svc.get.mockRejectedValueOnce(new Error('Cannot reach the AAE API.'));
    open();
    expect(await screen.findByText(/Cannot reach the AAE API/)).toBeInTheDocument();
  });
});
