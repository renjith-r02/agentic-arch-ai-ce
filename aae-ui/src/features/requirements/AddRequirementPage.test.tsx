import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '@/services/http';

const svc = vi.hoisted(() => ({ addRequirement: vi.fn(), analyzeOnly: vi.fn(), getJob: vi.fn(), getImpact: vi.fn() }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
vi.mock('@/app/SessionContext', () => ({
  useSession: () => ({ currentProject: { id: 'aae', name: 'Agentic Architecture Evolution' }, projectsError: undefined, refreshProjects: vi.fn() }),
}));

import AddRequirementPage from './AddRequirementPage';

const job = (over = {}) => ({ id: 'j1', projectId: 'aae', status: 'queued', createdAt: '', finishedAt: null, progress: [], runId: null, error: null, requirementRef: null, ...over });
const open = () => render(<MemoryRouter><AddRequirementPage /></MemoryRouter>);

beforeEach(() => vi.clearAllMocks());

describe('AddRequirementPage', () => {
  it('needs a title, then sends external id / title / description for ONE requirement', async () => {
    svc.addRequirement.mockResolvedValue(job());
    svc.getJob.mockResolvedValue(job({ status: 'succeeded', progress: ['done'], runId: 'r1' }));
    open();
    const submit = screen.getByRole('button', { name: 'Add and analyse' });
    expect(submit).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/External ID/), { target: { value: ' JIRA-42 ' } });
    fireEvent.change(screen.getByLabelText(/Title/), { target: { value: 'Gift cards' } });
    fireEvent.change(screen.getByLabelText('Description'), { target: { value: 'Buy gift cards' } });
    expect(submit).toBeEnabled();
    fireEvent.click(submit);
    await waitFor(() => expect(svc.addRequirement).toHaveBeenCalledWith('aae', { externalId: 'JIRA-42', title: 'Gift cards', description: 'Buy gift cards', stakeholder: undefined, analyzeImpact: true }));
    expect(await screen.findByRole('button', { name: /View backlog/ }, { timeout: 4000 })).toBeInTheDocument();
  });

  it('omits an empty external id and shows the API conflict message', async () => {
    svc.addRequirement.mockRejectedValue(new ApiError("external id 'X' already exists in this project's backlog", 409));
    open();
    fireEvent.change(screen.getByLabelText(/Title/), { target: { value: 'Dup' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add and analyse' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('already exists');
    expect(svc.addRequirement.mock.calls[0]![1].externalId).toBeUndefined();
  });
});


describe('impact analysis', () => {
  const impact = {
    requirementId: 'BR-0004', requirementExternalId: 'JIRA-42', generatedAt: '2026-11-14T10:00:00+00:00', risk: 'High', summary: 'Touches the order service.',
    components: [{ repository: 'shop', path: 'app/orders.py', symbol: 'create_order', kind: 'function', relation: 'similar', why: 'Semantically close', changeNeeded: 'Accept gift card payments', score: 0.83, line: 10 },
      { repository: 'shop', path: 'app/views.py', symbol: 'checkout_view', kind: 'function', relation: 'caller', why: 'Caller of create_order', changeNeeded: '', score: 0.66, line: 7 }],
    endpoints: ['POST /orders'], files: ['app/orders.py', 'app/views.py'], testsToUpdate: ['tests/test_orders.py'], newComponents: ['GiftCardService'], risks: ['Backward compatibility'],
    warnings: [], context: { qdrant_hits: 9, graph_expansions: 4 }, source: 'llm',
  };

  it('shows the impact on existing code after the requirement is added', async () => {
    svc.addRequirement.mockResolvedValue(job());
    svc.getJob.mockResolvedValue(job({ status: 'succeeded', progress: ['done'], requirementRef: 'BR-0004' }));
    svc.getImpact.mockResolvedValue(impact);
    open();
    expect(screen.getByLabelText(/Analyze impact on existing code/)).toBeChecked();
    fireEvent.change(screen.getByLabelText(/Title/), { target: { value: 'Gift cards' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add and analyse' }));
    expect(await screen.findByText('High impact', {}, { timeout: 4000 })).toBeInTheDocument();
    expect(svc.getImpact).toHaveBeenCalledWith('aae', 'BR-0004');
    expect(screen.getByText('Touches the order service.')).toBeInTheDocument();
    expect(screen.getByText('app/orders.py:10')).toBeInTheDocument();
    expect(screen.getByText('Accept gift card payments')).toBeInTheDocument();
    expect(screen.getByText('caller')).toBeInTheDocument();
    expect(screen.getByText('POST /orders')).toBeInTheDocument();
    expect(screen.getByText('GiftCardService')).toBeInTheDocument();
    expect(screen.getByText(/9 code matches \(Qdrant\)/)).toBeInTheDocument();
  });

  it('can opt out of the impact analysis', async () => {
    svc.addRequirement.mockResolvedValue(job());
    svc.getJob.mockResolvedValue(job({ status: 'succeeded', requirementRef: 'BR-0004' }));
    open();
    fireEvent.click(screen.getByLabelText(/Analyze impact on existing code/));
    fireEvent.change(screen.getByLabelText(/Title/), { target: { value: 'Quiet' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add and analyse' }));
    await waitFor(() => expect(svc.addRequirement.mock.calls[0]![1].analyzeImpact).toBe(false), { timeout: 4000 });
    await screen.findByRole('button', { name: /View backlog/ }, { timeout: 4000 });
    expect(svc.getImpact).not.toHaveBeenCalled();
  });
});


describe('Just analyze', () => {
  const plan = {
    title: 'Gift cards', externalId: 'JIRA-42', description: 'd', generatedAt: '2026-11-15T10:00:00+00:00', source: 'llm', risk: 'Medium', estimatedEffortTokens: 24000,
    overview: 'Gift cards are a new payment method.', alreadyCovered: 'Card payments already exist.',
    relations: [{ requirementId: 'REQ-0002', relation: 'overlaps', note: 'Also changes payment', externalId: 'M1.02', title: 'Pay for orders', score: 0.8 }],
    changes: [{ kind: 'modify', layer: 'service', repository: 'shop', component: 'app/orders.py:create_order', description: 'Accept a gift card payment method', details: ['Add gift_card_code param'], effortTokens: 6000, evidence: ['Called by checkout_view (views.py)'] },
      { kind: 'create', layer: 'service', repository: '', component: 'app/gift_cards.py', description: 'Redeem and validate gift cards', details: [], effortTokens: 0, evidence: [] }],
    dataModelChanges: ['Add gift_cards table'], apiChanges: ['POST /orders accepts giftCardCode'], configChanges: [], testChanges: ['tests/test_orders.py: gift card cases'],
    steps: [{ title: 'Create the model', description: 'gift_cards table' }], risks: ['Fraud'], assumptions: [], openQuestions: ['Partial redemption?'],
    warnings: [], similarRequirements: [{ id: 'REQ-0002', title: 'Pay for orders', score: 0.8 }], impacted: [], endpoints: [], files: [], standardsUsed: ['coding-python v1.0'],
    context: { qdrantHits: 9, graphExpansions: 4 },
  };

  it('analyzes without adding, shows the plan, and can then add to the backlog', async () => {
    svc.analyzeOnly.mockResolvedValue(job({ kind: 'change-plan' }));
    svc.getJob.mockResolvedValue(job({ kind: 'change-plan', status: 'succeeded', progress: ['done'], result: { plan, markdown: '# Change plan: Gift cards\n' } }));
    svc.addRequirement.mockResolvedValue(job({ status: 'queued' }));
    open();
    fireEvent.change(screen.getByLabelText(/External ID/), { target: { value: 'JIRA-42' } });
    fireEvent.change(screen.getByLabelText(/Title/), { target: { value: 'Gift cards' } });
    fireEvent.click(screen.getByRole('button', { name: 'Just analyze' }));
    await waitFor(() => expect(svc.analyzeOnly).toHaveBeenCalledWith('aae', { externalId: 'JIRA-42', title: 'Gift cards', description: undefined, stakeholder: undefined }));
    expect(svc.addRequirement).not.toHaveBeenCalled();
    expect(await screen.findByText('Gift cards are a new payment method.', {}, { timeout: 4000 })).toBeInTheDocument();
    expect(screen.getByText('Medium risk')).toBeInTheDocument();
    expect(screen.getByText('app/orders.py:create_order')).toBeInTheDocument();
    expect(screen.getByText('Accept a gift card payment method')).toBeInTheDocument();
    expect(screen.getByText('Add gift_card_code param')).toBeInTheDocument();
    expect(screen.getByText(/Called by checkout_view/)).toBeInTheDocument();
    expect(screen.getByText('app/gift_cards.py')).toBeInTheDocument();
    expect(screen.getByText('overlaps')).toBeInTheDocument();
    expect(screen.getByText('POST /orders accepts giftCardCode')).toBeInTheDocument();
    expect(screen.getByText('Partial redemption?')).toBeInTheDocument();
    expect(screen.getByText(/not added to the backlog/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /View backlog/ })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Add to backlog/ }));
    await waitFor(() => expect(svc.addRequirement).toHaveBeenCalledWith('aae', expect.objectContaining({ externalId: 'JIRA-42', title: 'Gift cards', analyzeImpact: true })));
  });

  it('shows why a plan could not be produced', async () => {
    svc.analyzeOnly.mockRejectedValue(new ApiError('No API key found: set ANTHROPIC_API_KEY or GEMINI_API_KEY in .env', 503));
    open();
    fireEvent.change(screen.getByLabelText(/Title/), { target: { value: 'x' } });
    fireEvent.click(screen.getByRole('button', { name: 'Just analyze' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('No API key');
  });
});
