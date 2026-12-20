import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({
  get: vi.fn(), getImpact: vi.fn(), runImpact: vi.fn(), getPlan: vi.fn(), runPlan: vi.fn(), deletePlan: vi.fn(), getJob: vi.fn(), getDiagrams: vi.fn(), getArchitectInputs: vi.fn(),
  saveArchitectInputs: vi.fn(), regenerateDiagrams: vi.fn(), getBrief: vi.fn(), briefVersions: vi.fn(), saveBrief: vi.fn(), qualityTasks: vi.fn(), testCases: vi.fn(), designTestCases: vi.fn(), runTestCases: vi.fn(), generateTasks: vi.fn(), setStatus: vi.fn(), assign: vi.fn(),
}));
const repo = vi.hoisted(() => ({ relatedCode: vi.fn() }));
vi.mock('./MermaidDiagram', () => ({ MermaidDiagram: () => null }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
const people = vi.hoisted(() => ({ agents: vi.fn() }));
vi.mock('@/services/ticketService', () => ({ ticketService: people }));
vi.mock('@/services/projectService', () => ({ projectService: { getOnboardingOptions: () => Promise.resolve({ users: [{ id: 'u1', name: 'Ann' }] }) } }));
vi.mock('@/services/repositoryService', () => ({ repositoryService: repo }));
vi.mock('@/services/standardsService', () => ({ standardsService: { list: () => Promise.resolve([]) } }));
vi.mock('@/features/attachments/Attachments', () => ({ Attachments: () => null }));
vi.mock('@/app/useCan', () => ({ useCan: () => true }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae', name: 'AAE' }, user: { id: 'u', name: 'Ann', email: '', role: '' } }) }));

import RequirementDetailPage from './RequirementDetailPage';

const analysis = {
  id: 'REQ-AAE-02', externalId: 'M1', title: 'Pay with gift cards', moscow: 'Must', priority: 'High', impact: 'High', effort: 'Medium', quadrant: 'Q1', summary: 's', module: 'Orders', owner: 'Ann',
  wiegers: { score: 1.2, band: 'High', benefit: 5, penalty: 5, cost: 3, risk: 3 }, tasks: [], acceptanceCriteria: ['Gift card pays the order'], runId: 'r', rank: 1, statement: 'The system shall accept gift cards.',
  subModule: 'Payment', effortTokens: 7000, quadrantLabel: 'Quick win', status: 'In Review', impactRationale: 'core', priorityRationale: '', agentPriority: 'High', agentRank: 1, humanPriority: null, humanRank: null,
  overridden: false, qualityIssues: [], history: [], testCases: [{ id: 'TC-AAE-01', title: 'Verify: Gift card pays the order', criterion: 'Gift card pays the order' }],
  taskDetails: [
    { id: 'TSK-AAE-05', title: 'Add gift card model', description: 'gift_cards table and balance', estCodingTokens: 3000, tags: ['layer:service'] },
    { id: 'TSK-AAE-06', title: 'Gift card checkout screen', description: 'the checkout page', estCodingTokens: 4000, tags: ['layer:ui'] },
  ],
};
const detail = { id: 'REQ-AAE-02', title: 'Pay with gift cards', status: 'In Review', statement: 'The system shall accept gift cards.', priority: 'High', source: 'x', owner: 'Ann', updatedAt: '2026-11-15T10:00:00+00:00',
  architect: { decisions: '', constraints: '', rationale: '' }, diagrams: [], checklist: [], quality: [], lastEvaluatedAt: '2026-11-15T10:00:00+00:00', analysis };
const impact = {
  requirementId: 'REQ-AAE-02', requirementExternalId: 'M1', risk: 'High', summary: 'Touches the order service.', source: 'llm', generatedAt: '2026-11-15T10:00:00+00:00', warnings: [], endpoints: [], files: [], newComponents: [], testsToUpdate: [], risks: [],
  context: { qdrant_hits: 3, graph_expansions: 1 },
  components: [
    { repository: 'shop', path: 'app/gift_cards.py', symbol: 'GiftCardService', kind: 'class', relation: 'similar', why: 'handles gift card balance', changeNeeded: 'Add the gift card model', score: 0.9, line: 3 },
    { repository: 'shop', path: 'app/auth.py', symbol: 'LoginForm', kind: 'class', relation: 'caller', why: 'unrelated', changeNeeded: '', score: 0.4, line: 9 },
  ],
};
const related = { requirement: { id: 'REQ-AAE-02', externalId: 'M1', title: 't', kind: 'requirement' }, classes: [
  { repositoryId: 'r1', repository: 'shop', path: 'web/checkout.tsx', line: 1, name: 'CheckoutPage', summary: 'The checkout page of an order', category: 'ui', score: 0.8, relevance: 3 }] };
const open = () => render(<MemoryRouter initialEntries={['/requirements/REQ-AAE-02']}><Routes><Route path="/requirements/:id" element={<RequirementDetailPage />} /></Routes></MemoryRouter>);

beforeEach(() => {
  vi.clearAllMocks();
  people.agents.mockResolvedValue([{ id: 'claude', name: 'Claude', description: '', ticketTypes: ['task'], enabled: true, createdAt: '', client: 'claude' }]);
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  HTMLElement.prototype.scrollIntoView = vi.fn();
  svc.get.mockResolvedValue(detail);
  svc.getImpact.mockResolvedValue(null);
  svc.getPlan.mockResolvedValue(null);
  svc.getDiagrams.mockResolvedValue({ items: [], generatedAt: null, source: null, warnings: [], stale: false, staleReasons: [], planAvailable: false });
  svc.getBrief.mockResolvedValue(null);
  svc.briefVersions.mockResolvedValue([]);
  svc.getArchitectInputs.mockResolvedValue({ decisions: '', constraints: '', rationale: '', stacks: [], updatedAt: null, updatedBy: null, revision: 0 });
  svc.qualityTasks.mockResolvedValue([]);
  svc.testCases.mockResolvedValue(undefined);
  repo.relatedCode.mockResolvedValue({ ...related, classes: [] });
});

const before = (a: Element, b: Element) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

describe('requirement screen layout', () => {
  it('puts Architecture (inputs → plan → diagrams → brief) after the analysis, then Tasks, then Quality Engineering', async () => {
    open();
    await screen.findByRole('heading', { name: 'Architecture', level: 2 });
    const ids = ['sec-analysis', 'sec-architect', 'sec-plan', 'sec-diagrams', 'sec-brief', 'sec-tasks', 'sec-quality'].map((id) => document.getElementById(id) as HTMLElement);
    expect(ids.every(Boolean)).toBe(true);
    ids.slice(1).forEach((el, i) => expect(before(ids[i]!, el)).toBe(true));
    expect(document.getElementById('sec-architecture')).toContainElement(document.getElementById('sec-brief'));
  });

  it('has the status change under Actions and no other buttons there', async () => {
    open();
    const actions = (await screen.findByRole('heading', { name: 'Actions' })).closest('section') as HTMLElement;
    expect(within(actions).getByLabelText('Status')).toBeInTheDocument();
    expect(within(actions).getByRole('button', { name: 'Set status' })).toBeInTheDocument();
    ['Add Architect Input', 'Link Diagram / Artifact', 'Run Quality Evaluation', 'View Traceability Matrix'].forEach((name) => expect(screen.queryByRole('button', { name: new RegExp(name) })).not.toBeInTheDocument());
    expect(document.getElementById('sec-status')).toBe(within(actions).getByRole('heading', { name: 'Status' }).parentElement);
    expect(screen.queryByRole('heading', { name: 'Impact on existing code', level: 2 })).not.toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Related code (by purpose)', level: 2 })).not.toBeInTheDocument();
  });
});

describe('impact and related code at the task level', () => {
  beforeEach(() => {
    svc.getImpact.mockResolvedValue(impact);
    repo.relatedCode.mockResolvedValue(related);
  });

  it('shows the matching components and classes under each task, and what no task claimed apart', async () => {
    open();
    const tasks = await screen.findByRole('table', { name: 'Tasks' });
    const model = (await within(tasks).findByText('Add gift card model')).closest('tr') as HTMLElement;
    expect(within(model).getByText(/Existing code \(1\)/)).toBeInTheDocument();
    expect(within(model).getByText('GiftCardService')).toBeInTheDocument();
    expect(within(model).queryByText('LoginForm')).not.toBeInTheDocument();
    const screenRow = within(tasks).getByText('Gift card checkout screen').closest('tr') as HTMLElement;
    expect(within(screenRow).getByText('CheckoutPage')).toBeInTheDocument();
    const left = screen.getByText(/Existing code not matched to a task \(1\)/).closest('details') as HTMLElement;
    expect(within(left).getByText('LoginForm')).toBeInTheDocument();
    expect(screen.getAllByText(/High impact/).length).toBeGreaterThan(0);  // in the header, and again in the full analysis
    expect(screen.getByText(/Full impact analysis/)).toBeInTheDocument();
  });

  it('runs the impact analysis from the Tasks section and shows the result', async () => {
    svc.getImpact.mockResolvedValueOnce(null).mockResolvedValue(impact);
    svc.runImpact.mockResolvedValue({ id: 'j1', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j1', status: 'succeeded', progress: [], error: null });
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Run impact analysis' }));
    await waitFor(() => expect(svc.runImpact).toHaveBeenCalledWith('aae', 'REQ-AAE-02'));
    expect((await screen.findAllByText('Touches the order service.', {}, { timeout: 5000 })).length).toBeGreaterThan(0);
  });
});

describe('Create tasks from the architecture', () => {
  it('asks first, writes the tasks and reloads the requirement', async () => {
    svc.generateTasks.mockResolvedValue({ id: 'j1', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j1', status: 'succeeded', progress: ['2 task(s) saved'], error: null });
    open();
    const loads = svc.get.mock.calls.length;
    fireEvent.click(await screen.findByRole('button', { name: 'Create tasks from the architecture' }));
    expect(window.confirm).toHaveBeenCalled();
    await waitFor(() => expect(svc.generateTasks).toHaveBeenCalledWith('aae', 'REQ-AAE-02'));
    await waitFor(() => expect(svc.get.mock.calls.length).toBeGreaterThan(loads), { timeout: 5000 });
  });

  it('does nothing when the confirmation is declined', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Create tasks from the architecture' }));
    expect(svc.generateTasks).not.toHaveBeenCalled();
  });

  it('shows why the tasks could not be created', async () => {
    svc.generateTasks.mockResolvedValue({ id: 'j2', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j2', status: 'failed', progress: [], error: 'ServiceError: analyze the requirement first' });
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Create tasks from the architecture' }));
    expect(await screen.findByRole('alert', {}, { timeout: 5000 })).toHaveTextContent('analyze the requirement first');
  });
});

describe('Test cases of the test analysis agent', () => {
  const designed = {
    id: 'TC-AAE-01', title: 'Refuses an expired card', criterion: 'Gift card pays the order', path: 'negative', level: 'integration', priority: 'High', tracesTo: [], preconditions: [], steps: ['Pay with GC-9'],
    expectedResults: ['402 is returned'], postconditions: '', techniques: ['Equivalence Partitioning'], coverageItems: [],
    testData: [{ coverageItem: 'expired', technique: 'EP', validInvalid: 'invalid', inputs: [{ name: 'code', value: 'GC-9' }], expectedOutcome: '402', source: '', notes: '' }], lastResult: null,
  };
  const overview = {
    testCases: [designed], stale: true, staleReasons: ['The architect inputs changed after the test cases were designed.'], executionEnabled: false,
    analysis: { summary: 'Covers payment.', openQuestions: ['What is the limit?'], warnings: [], impacts: [{ id: 'TC-AAE-02', title: 'Old', action: 'retired', reason: 'covered' }] },
  };

  it('shows the designed cases, why they are out of date and what is open, and designs them again', async () => {
    svc.testCases.mockResolvedValueOnce(overview).mockResolvedValue({ ...overview, stale: false, staleReasons: [], testCases: [designed, { ...designed, id: 'TC-AAE-03' }] });
    svc.designTestCases.mockResolvedValue({ id: 'j4', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j4', status: 'succeeded', progress: [], error: null });
    open();
    const table = await screen.findByRole('table', { name: 'Test cases' });
    expect(await within(table).findByText('invalid: code = GC-9 → 402')).toBeInTheDocument();
    const notes = screen.getByRole('list', { name: 'Test analysis notes' });
    ['architect inputs changed', 'What is the limit?', 'Retired TC-AAE-02'].forEach((text) => expect(notes).toHaveTextContent(text));
    expect(screen.queryByRole('button', { name: 'Run test cases' })).not.toBeInTheDocument();  // execution is off on the server
    fireEvent.click(screen.getByRole('button', { name: 'Create test cases' }));
    expect(await screen.findByText('TC-AAE-03', {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getByText('2 test cases · 0 tasks')).toBeInTheDocument();
  });

  it('runs the cases after a confirmation when the server allows it, and shows the results', async () => {
    const lastResult = { status: 'failed', at: '', tests: [], durationSeconds: 1, message: 'limit ignored' };
    svc.testCases.mockResolvedValueOnce({ ...overview, executionEnabled: true }).mockResolvedValue({ ...overview, executionEnabled: true, testCases: [{ ...designed, lastResult }] });
    svc.runTestCases.mockResolvedValue({ id: 'j5', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j5', status: 'succeeded', progress: [], error: null });
    open();
    const run = await screen.findByRole('button', { name: 'Run test cases' });
    vi.mocked(window.confirm).mockReturnValueOnce(false);
    fireEvent.click(run);
    expect(svc.runTestCases).not.toHaveBeenCalled();
    fireEvent.click(run);
    expect(await screen.findByText('Failed', {}, { timeout: 5000 })).toBeInTheDocument();
  });
});

describe('Quality engineering tasks', () => {
  const ticket = { key: 'TSK-AAE-09', title: 'Test: unit tests of Pay with gift cards', status: 'incoming', type: 'task', labels: ['qe'] };

  it('are created in the same step as the test cases, without an action of their own', async () => {
    svc.qualityTasks.mockResolvedValueOnce([]).mockResolvedValue([ticket]);
    svc.designTestCases.mockResolvedValue({ id: 'j3', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j3', status: 'succeeded', progress: [], error: null });
    open();
    expect(await screen.findByText(/No quality-engineering tasks yet/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /QE tasks/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Create test cases' }));
    const table = await screen.findByRole('table', { name: 'Quality engineering tasks' }, { timeout: 5000 });
    expect(within(table).getByRole('link', { name: 'TSK-AAE-09' })).toHaveAttribute('href', '/tickets/TSK-AAE-09');
    expect(window.confirm).not.toHaveBeenCalled();  // there was nothing to replace
  });

  it('asks before tasks are rewritten, and does nothing when declined', async () => {
    svc.qualityTasks.mockResolvedValue([ticket]);
    vi.mocked(window.confirm).mockReturnValue(false);
    open();
    await screen.findByRole('table', { name: 'Quality engineering tasks' });
    fireEvent.click(screen.getByRole('button', { name: 'Create test cases' }));
    expect(window.confirm).toHaveBeenCalled();
    expect(svc.designTestCases).not.toHaveBeenCalled();
  });

  it('says why the test cases or the tasks could not be loaded', async () => {
    svc.qualityTasks.mockRejectedValue(new Error('tickets are down'));
    open();
    expect(await screen.findByRole('alert')).toHaveTextContent('tickets are down');
  });
});

describe('Assigning a requirement to a coding agent', () => {
  it('assigns the requirement to an agent and clears it again', async () => {
    svc.assign.mockResolvedValue({ id: 'REQ-AAE-02', assignee: 'Claude', assigneeType: 'agent' });
    open();
    const select = await screen.findByLabelText('Requirement assignee');
    await within(select).findByRole('option', { name: 'Claude' });
    fireEvent.change(select, { target: { value: 'agent:Claude' } });
    await waitFor(() => expect(svc.assign).toHaveBeenCalledWith('aae', 'REQ-AAE-02', 'Claude', 'agent', 'Ann'));
    fireEvent.change(select, { target: { value: '' } });
    await waitFor(() => expect(svc.assign).toHaveBeenLastCalledWith('aae', 'REQ-AAE-02', null, null, 'Ann'));
  });

  it('shows who the requirement is assigned to, and reloads it after a change', async () => {
    svc.get.mockResolvedValue({ ...detail, analysis: { ...analysis, assignee: 'Claude', assigneeType: 'agent' } });
    svc.assign.mockResolvedValue({ id: 'REQ-AAE-02', assignee: 'Ann', assigneeType: 'user' });
    open();
    const select = (await screen.findByLabelText('Requirement assignee')) as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe('agent:Claude'));
    const loads = svc.get.mock.calls.length;
    fireEvent.change(select, { target: { value: 'user:Ann' } });
    await waitFor(() => expect(svc.get.mock.calls.length).toBeGreaterThan(loads));
  });

  it('says what an agent does with an assigned requirement and shows why the assignment failed', async () => {
    svc.assign.mockRejectedValue(new Error("agent 'Claude' is disabled"));
    open();
    expect(await screen.findByText(/pulls all its tasks and test cases and marks the tasks done/)).toBeInTheDocument();
    const select = await screen.findByLabelText('Requirement assignee');
    await within(select).findByRole('option', { name: 'Claude' });
    fireEvent.change(select, { target: { value: 'agent:Claude' } });
    expect(await screen.findByRole('alert')).toHaveTextContent('is disabled');
  });
});
