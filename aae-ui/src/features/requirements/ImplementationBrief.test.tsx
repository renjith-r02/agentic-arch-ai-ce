import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ getBrief: vi.fn(), saveBrief: vi.fn(), briefVersions: vi.fn() }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ user: { id: 'u', name: 'Ann', email: '', role: '' } }) }));

import { ImplementationBrief } from './ImplementationBrief';

const brief = (over = {}) => ({
  version: 2, requirementId: 'BR-0001', externalId: 'M1', createdAt: '2026-11-16T10:00:00+00:00', createdBy: 'analysis', contentHash: 'abc', projectId: 'aae',
  markdown: '# Implementation brief: Pay with gift cards (M1)\n\n## 2. Architect inputs (binding)', prompt: 'You are a senior software engineer…\n# Implementation brief: Pay with gift cards (M1)',
  content: { project: { id: 'aae' } }, stale: false, staleReasons: [], latestVersion: 2, ...over,
});
const open = () => render(<ImplementationBrief projectId="aae" reqRef="REQ-0002" label="M1" />);

beforeEach(() => {
  vi.clearAllMocks();
  svc.briefVersions.mockResolvedValue([{ version: 2, createdAt: '2026-11-16T10:00:00+00:00' }, { version: 1, createdAt: '2026-11-15T10:00:00+00:00' }]);
  Object.assign(navigator, { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
});

describe('Implementation brief', () => {
  it('shows the saved brief and copies the ready-to-use LLM prompt', async () => {
    svc.getBrief.mockResolvedValue(brief());
    open();
    expect(await screen.findByText('up to date')).toBeInTheDocument();
    expect(screen.getByText(/saved .* by analysis/)).toBeInTheDocument();
    expect(screen.getByLabelText('Brief version')).toHaveValue('2');
    fireEvent.click(screen.getByRole('button', { name: /Copy for LLM/ }));
    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledWith(expect.stringContaining('You are a senior software engineer')));
    fireEvent.click(screen.getByRole('button', { name: 'Copy Markdown' }));
    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenLastCalledWith(expect.stringContaining('# Implementation brief')));
    expect(screen.getByText('Preview the brief')).toBeInTheDocument();
  });

  it('flags an out-of-date brief and saves a new version', async () => {
    svc.getBrief.mockResolvedValueOnce(brief({ stale: true, staleReasons: ['The architect inputs changed after this brief was saved.'] })).mockResolvedValue(brief({ version: 3, latestVersion: 3 }));
    svc.saveBrief.mockResolvedValue({ ...brief({ version: 3 }), created: true });
    open();
    expect(await screen.findByText('out of date')).toBeInTheDocument();
    expect(screen.getByText(/architect inputs changed after this brief was saved/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Save new version' }));
    await waitFor(() => expect(svc.saveBrief).toHaveBeenCalledWith('aae', 'REQ-0002', 'Ann'));
    expect(await screen.findByText('Saved as version 3.')).toBeInTheDocument();
    expect(await screen.findByText('up to date')).toBeInTheDocument();
  });

  it('says nothing changed when the brief is identical, and explains a requirement that was not analyzed', async () => {
    svc.getBrief.mockResolvedValue(brief());
    svc.saveBrief.mockResolvedValue({ ...brief(), created: false });
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Save new version' }));
    expect(await screen.findByText('Nothing changed since version 2.')).toBeInTheDocument();
  });

  it('guides when no brief exists and surfaces save errors', async () => {
    svc.getBrief.mockResolvedValue(null);
    svc.briefVersions.mockResolvedValue([]);
    svc.saveBrief.mockRejectedValue(new Error('analyze the requirement first: the brief is built from its change plan'));
    open();
    expect(await screen.findByText(/No brief saved yet/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Save new version' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('analyze the requirement first');
  });
});
