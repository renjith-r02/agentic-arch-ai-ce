import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const analysis = {
  id: 'REQ-AAE-02', externalId: 'M1', title: 'Pay with gift cards', moscow: 'Must', priority: 'High', impact: 'High', effort: 'Medium', quadrant: 'Q1',
  summary: 's', module: 'Orders', owner: 'Ann', wiegers: { score: 1.2, band: 'High', benefit: 5, penalty: 5, cost: 3, risk: 3 }, tasks: [], acceptanceCriteria: [],
  runId: 'r', rank: 1, statement: 'The system shall accept gift cards.', subModule: 'Payment', effortTokens: 9000, quadrantLabel: 'Quick win', taskDetails: [], impactRationale: '', priorityRationale: '',
  agentPriority: 'High', agentRank: 1, humanPriority: null, humanRank: null, overridden: false, qualityIssues: [], history: [],
};
const detail = { id: 'REQ-AAE-02', title: 'Pay with gift cards', status: 'In Review', statement: 'The system shall accept gift cards.', priority: 'High', source: 'x', owner: 'Ann', updatedAt: '2026-11-15T10:00:00+00:00',
  architect: { decisions: '', constraints: '', rationale: '' }, diagrams: [], checklist: [], quality: [], lastEvaluatedAt: '2026-11-15T10:00:00+00:00', analysis };
const plan = (overview: string) => ({
  title: 'Pay with gift cards', externalId: 'M1', description: 'd', generatedAt: '2026-11-15T10:00:00+00:00', source: 'llm', risk: 'Medium', estimatedEffortTokens: 24000, overview, alreadyCovered: '', relations: [],
  changes: [{ kind: 'modify', layer: 'service', repository: 'shop', component: 'app/orders.py:create_order', description: 'Accept a gift card payment method', details: [], effortTokens: 6000, evidence: [] }],
  dataModelChanges: [], apiChanges: [], configChanges: [], testChanges: [], steps: [], risks: [], assumptions: [], openQuestions: [], warnings: [], similarRequirements: [], impacted: [], endpoints: [], files: [], standardsUsed: [],
  context: { qdrantHits: 5, graphExpansions: 2 },
});

const svc = vi.hoisted(() => ({ get: vi.fn(), getImpact: vi.fn(), runImpact: vi.fn(), getPlan: vi.fn(), runPlan: vi.fn(), deletePlan: vi.fn(), getJob: vi.fn(), getDiagrams: vi.fn(), getArchitectInputs: vi.fn(), saveArchitectInputs: vi.fn(), regenerateDiagrams: vi.fn(), getBrief: vi.fn(), briefVersions: vi.fn(), saveBrief: vi.fn(), qualityTasks: vi.fn(), testCases: vi.fn(), designTestCases: vi.fn(), runTestCases: vi.fn(), generateTasks: vi.fn(), setStatus: vi.fn(), assign: vi.fn() }));
const repo = vi.hoisted(() => ({ relatedCode: vi.fn() }));
vi.mock('@/services/repositoryService', () => ({ repositoryService: repo }));
vi.mock('./MermaidDiagram', () => ({ MermaidDiagram: ({ source, title }: { source: string; title: string }) => <pre aria-label={`diagram ${title}`}>{source}</pre> }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
const people = vi.hoisted(() => ({ agents: vi.fn() }));
vi.mock('@/services/ticketService', () => ({ ticketService: people }));
vi.mock('@/services/projectService', () => ({ projectService: { getOnboardingOptions: () => Promise.resolve({ users: [{ id: 'u1', name: 'Ann' }] }) } }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae', name: 'AAE' }, user: { id: 'u', name: 'Ann', email: '', role: '' } }) }));

import RequirementDetailPage from './RequirementDetailPage';
const open = () => render(<MemoryRouter initialEntries={['/requirements/REQ-AAE-02']}><Routes><Route path="/requirements/:id" element={<RequirementDetailPage />} /></Routes></MemoryRouter>);

beforeEach(() => {
  vi.clearAllMocks();
  people.agents.mockResolvedValue([{ id: 'claude', name: 'Claude', description: '', ticketTypes: ['task'], enabled: true, createdAt: '', client: 'claude' }]);
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  svc.get.mockResolvedValue(detail);
  svc.getImpact.mockResolvedValue(null);
  svc.getDiagrams.mockResolvedValue({ items: [], generatedAt: null, source: null, warnings: [], stale: false, staleReasons: [], planAvailable: false });
  svc.getBrief.mockResolvedValue(null);
  svc.briefVersions.mockResolvedValue([]);
  svc.qualityTasks.mockResolvedValue([]);
  svc.testCases.mockResolvedValue(undefined);
  repo.relatedCode.mockResolvedValue({ requirement: { id: 'REQ-AAE-02', externalId: 'M1', title: 't', kind: 'requirement' }, classes: [] });
  HTMLElement.prototype.scrollIntoView = vi.fn();
  svc.getArchitectInputs.mockResolvedValue({ decisions: '', constraints: '', rationale: '', updatedAt: null, updatedBy: null, revision: 0 });
});

describe('change plan on the requirement screen', () => {
  it('offers to analyze when no plan is saved, then shows and saves the result', async () => {
    svc.getPlan.mockResolvedValueOnce(null).mockResolvedValue({ plan: plan('Gift cards are a new payment method.'), markdown: '# Change plan' });
    svc.runPlan.mockResolvedValue({ id: 'j1', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j1', status: 'succeeded', progress: ['saved against the project'], error: null });
    open();
    expect(await screen.findByText(/No change plan yet/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Analyze' }));
    await waitFor(() => expect(svc.runPlan).toHaveBeenCalledWith('aae', 'REQ-AAE-02'));
    expect(await screen.findByText('Gift cards are a new payment method.', {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getByText('app/orders.py:create_order')).toBeInTheDocument();
    expect(screen.getByText(/Saved .* written by LLM/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Re-analyze' })).toBeInTheDocument();
  });

  it('tells when the architect inputs changed after the saved plan was written', async () => {
    svc.getPlan.mockResolvedValue({ plan: plan('Saved overview.'), markdown: '# md', stale: true, staleReasons: ['The architect inputs changed after this plan was written. Re-analyze to apply them.'] });
    open();
    expect(await screen.findByText('Saved overview.')).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('architect inputs changed after this plan was written');
  });

  it('does not warn when the plan is current', async () => {
    svc.getPlan.mockResolvedValue({ plan: plan('Saved overview.'), markdown: '# md', stale: false, staleReasons: [] });
    open();
    expect(await screen.findByText('Saved overview.')).toBeInTheDocument();
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
  });

  it('shows a saved plan immediately and can delete it', async () => {
    svc.getPlan.mockResolvedValueOnce({ plan: plan('Saved overview.'), markdown: '# md' }).mockResolvedValue(null);
    svc.deletePlan.mockResolvedValue(undefined);
    open();
    expect(await screen.findByText('Saved overview.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Delete' }));
    await waitFor(() => expect(svc.deletePlan).toHaveBeenCalledWith('aae', 'REQ-AAE-02'));
    expect(await screen.findByText(/No change plan yet/)).toBeInTheDocument();
  });

  it('reports a failed analysis', async () => {
    svc.getPlan.mockResolvedValue(null);
    svc.runPlan.mockResolvedValue({ id: 'j2', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j2', status: 'failed', progress: [], error: 'RuntimeError: llm down' });
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Analyze' }));
    expect(await screen.findByText(/llm down/, {}, { timeout: 5000 })).toBeInTheDocument();
  });
});

describe('tasks and test cases on the requirement screen', () => {
  const analysed = {
    ...analysis,
    acceptanceCriteria: ['Gift card pays the order'],
    taskDetails: [{ id: 'TSK-AAE-05', title: 'Add gift card model', description: 'gift_cards table', estCodingTokens: 4000 }],
    testCases: [{ id: 'TC-AAE-03', title: 'Verify: Gift card pays the order', criterion: 'Gift card pays the order' }],
  };

  it('lists the tasks created by the analysis, with their ids', async () => {
    svc.get.mockResolvedValue({ ...detail, analysis: analysed });
    svc.getPlan.mockResolvedValue(null);
    open();
    const tasks = await screen.findByRole('table', { name: 'Tasks' });
    expect(tasks).toHaveTextContent('TSK-AAE-05');
    expect(tasks).toHaveTextContent('Add gift card model');
    expect(tasks).toHaveTextContent('4,000');
  });

  it('shows the automatic layer tags of each task', async () => {
    svc.get.mockResolvedValue({ ...detail, analysis: { ...analysed, taskDetails: [{ ...analysed.taskDetails[0], tags: ['layer:ui', 'layer:service'] }] } });
    svc.getPlan.mockResolvedValue(null);
    open();
    const tasks = await screen.findByRole('table', { name: 'Tasks' });
    expect(within(tasks).getByText('layer:ui')).toBeInTheDocument();
    expect(within(tasks).getByText('layer:service')).toBeInTheDocument();
  });

  it('shows the test cases in the Quality Engineering section (BUG-AAE-01), not under Tasks', async () => {
    svc.get.mockResolvedValue({ ...detail, analysis: analysed });
    svc.getPlan.mockResolvedValue(null);
    open();
    const cases = await screen.findByRole('table', { name: 'Test cases' });
    expect(cases).toHaveTextContent('TC-AAE-03');
    expect(cases).toHaveTextContent('Gift card pays the order');
    const quality = cases.closest('#sec-quality') as HTMLElement;
    expect(quality).not.toBeNull();
    expect(within(quality).getByRole('heading', { name: 'Quality Engineering' })).toBeInTheDocument();
    expect(within(quality).getByText('Quality evaluation')).toBeInTheDocument(); // the evaluation lives in the same section
    expect(screen.getByRole('table', { name: 'Tasks' }).closest('#sec-tasks')).not.toContainElement(cases);
  });

  it('says so when the analysis produced no tasks or test cases', async () => {
    svc.getPlan.mockResolvedValue(null);
    open();
    expect(await screen.findByText(/No tasks yet/)).toBeInTheDocument();
    expect(screen.getByText(/No test cases yet/)).toBeInTheDocument();
  });
});
