import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { Ticket, TicketAnalysisData } from '@/types';

const tickets = vi.hoisted(() => ({ analyze: vi.fn() }));
const jobs = vi.hoisted(() => ({ getJob: vi.fn() }));
vi.mock('@/services/ticketService', () => ({ ticketService: tickets }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: jobs }));
vi.mock('../requirements/ChangePlanPanel', () => ({ ChangePlanPanel: ({ plan }: { plan: { title: string } }) => <div>PLAN {plan.title}</div> }));

import { TicketAnalysis } from './TicketAnalysis';

const saved = { plan: { title: 'Fix rounding' }, markdown: '# Change plan', generatedAt: '2026-11-28T10:00:00+00:00', model: 'claude', source: 'llm' } as unknown as TicketAnalysisData;
const bug = { key: 'AAE-7', type: 'bug', analysis: {} } as Pick<Ticket, 'key' | 'type' | 'analysis'>;
const analyzed = { ...bug, analysis: saved };
const props = { projectId: 'aae', canWrite: true, onAnalyzed: vi.fn(), onSaveAsComment: vi.fn() };

beforeEach(() => {
  vi.clearAllMocks();
  tickets.analyze.mockResolvedValue({ id: 'j1', status: 'queued', progress: [] });
  jobs.getJob.mockResolvedValue({ id: 'j1', status: 'succeeded', progress: ['analysis saved on the ticket'], error: null });
});

describe('Ticket analysis (BUG-AAE-03)', () => {
  it('offers to analyze a ticket that has no analysis yet and says it is saved on the ticket', () => {
    render(<TicketAnalysis {...props} ticket={bug} />);
    expect(screen.getByRole('button', { name: 'Analyze bug' })).toBeEnabled();
    expect(screen.getByText(/The analysis is saved on the ticket/)).toBeInTheDocument();
    expect(screen.queryByText(/PLAN/)).not.toBeInTheDocument();
  });

  it('shows the analysis saved on the ticket, so it is still there after a page refresh', () => {
    render(<TicketAnalysis {...props} ticket={analyzed} />);
    expect(screen.getByText('PLAN Fix rounding')).toBeInTheDocument();
    expect(screen.getByText(/Saved .* written by claude/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Analyze again' })).toBeInTheDocument();
  });

  it('says when the saved analysis is only a structural estimate', () => {
    render(<TicketAnalysis {...props} ticket={{ ...bug, analysis: { ...saved, source: 'heuristic' } }} />);
    expect(screen.getByText(/structural estimate/)).toBeInTheDocument();
  });

  it('analyzes through the API (which saves it on the ticket) and then has the ticket read again', async () => {
    render(<TicketAnalysis {...props} ticket={bug} />);
    fireEvent.click(screen.getByRole('button', { name: 'Analyze bug' }));
    await waitFor(() => expect(tickets.analyze).toHaveBeenCalledWith('aae', 'AAE-7'));
    await waitFor(() => expect(props.onAnalyzed).toHaveBeenCalled(), { timeout: 5000 });
  });

  it('shows why an analysis failed and does not reload the ticket', async () => {
    jobs.getJob.mockResolvedValue({ id: 'j1', status: 'failed', progress: [], error: 'ServiceError: the LLM analysis failed, so the previous analysis was kept' });
    render(<TicketAnalysis {...props} ticket={analyzed} />);
    fireEvent.click(screen.getByRole('button', { name: 'Analyze again' }));
    expect(await screen.findByRole('alert', {}, { timeout: 5000 })).toHaveTextContent('previous analysis was kept');
    expect(props.onAnalyzed).not.toHaveBeenCalled();
    expect(screen.getByText('PLAN Fix rounding')).toBeInTheDocument();  // the saved one is still shown
  });

  it('reports a failed start', async () => {
    tickets.analyze.mockRejectedValue(new Error('No API key found'));
    render(<TicketAnalysis {...props} ticket={{ ...bug, type: 'task' }} />);
    fireEvent.click(screen.getByRole('button', { name: 'Analyze task' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('No API key found');
  });

  it('is read-only without write access', () => {
    render(<TicketAnalysis {...props} ticket={analyzed} canWrite={false} />);
    expect(screen.getByRole('button', { name: 'Analyze again' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Save as a comment' })).toBeDisabled();
  });

  it('keeps the analysis as a comment on request', async () => {
    props.onSaveAsComment.mockResolvedValue(true);
    render(<TicketAnalysis {...props} ticket={analyzed} />);
    fireEvent.click(screen.getByRole('button', { name: 'Save as a comment' }));
    await waitFor(() => expect(props.onSaveAsComment).toHaveBeenCalledWith('# Change plan'));
    expect(await screen.findByRole('button', { name: 'Saved as a comment' })).toBeDisabled();
  });
});
