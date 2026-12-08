import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ projectDiagrams: vi.fn(), architectureViews: vi.fn(), combineDiagrams: vi.fn(), getJob: vi.fn(), deleteArchitectureView: vi.fn() }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae', name: 'Agentic Architecture Evolution' }, projectsError: undefined, refreshProjects: vi.fn() }) }));
vi.mock('@/features/requirements/MermaidDiagram', () => ({ MermaidDiagram: ({ source, title }: { source: string; title: string }) => <pre aria-label={`diagram ${title}`}>{source}</pre> }));

import ArchitecturePage from './ArchitecturePage';
const open = () => render(<MemoryRouter><ArchitecturePage /></MemoryRouter>);
beforeEach(() => {
  vi.clearAllMocks();
  svc.architectureViews.mockResolvedValue([]);
});

describe('Architecture page', () => {
  it('lists the diagrams of every analyzed requirement and flags the out-of-date ones', async () => {
    svc.projectDiagrams.mockResolvedValue([
      { requirement: { id: 'BR-0001', externalId: 'M1', title: 'Pay with gift cards' }, stale: true, staleReasons: ['The change plan was updated after these diagrams were generated.'], generatedAt: '2026-11-15T10:00:00+00:00', source: 'llm', warnings: [], planAvailable: true,
        items: [{ id: 'd1', title: 'Component view', kind: 'component', description: 'Where it fits', mermaid: 'flowchart LR\n a-->b', generatedAt: '' }] },
      { requirement: { id: 'BR-0002', externalId: null, title: 'Wishlist' }, stale: false, staleReasons: [], generatedAt: '2026-11-15T10:00:00+00:00', source: 'heuristic', warnings: [], planAvailable: true,
        items: [{ id: 'd2', title: 'Change overview', kind: 'component', description: '', mermaid: 'flowchart LR\n c-->d', generatedAt: '' }] },
    ]);
    open();
    expect(await screen.findByRole('link', { name: 'M1' })).toHaveAttribute('href', '/requirements/BR-0001');
    expect(screen.getByRole('link', { name: 'BR-0002' })).toBeInTheDocument();
    expect(screen.getByLabelText('diagram Component view')).toBeInTheDocument();
    expect(screen.getByLabelText('diagram Change overview')).toBeInTheDocument();
    expect(screen.getByText('out of date')).toBeInTheDocument();
    expect(screen.getByText(/Open the requirement to regenerate/)).toBeInTheDocument();
  });

  it('guides the user when nothing has been analyzed yet', async () => {
    svc.projectDiagrams.mockResolvedValue([]);
    open();
    expect(await screen.findByText(/No diagrams yet/)).toBeInTheDocument();
  });

  it('combines the ticked requirements (or all) into a saved view and shows it', async () => {
    const item = (id: string, t: string) => ({ id, title: t, kind: 'component', description: '', mermaid: 'flowchart LR\n a-->b', generatedAt: '' });
    svc.projectDiagrams.mockResolvedValue([
      { requirement: { id: 'BR-0001', externalId: 'M1', title: 'Pay' }, stale: false, staleReasons: [], generatedAt: '2026-11-15T10:00:00+00:00', source: 'llm', warnings: [], planAvailable: true, items: [item('d1', 'Component view')] },
      { requirement: { id: 'BR-0002', externalId: 'M2', title: 'Refund' }, stale: false, staleReasons: [], generatedAt: '2026-11-15T10:00:00+00:00', source: 'llm', warnings: [], planAvailable: true, items: [item('d2', 'Overview')] },
    ]);
    const view = { id: 7, projectId: 'aae', name: 'Selected: M2', scope: { all: false }, requirementIds: ['BR-0002'], items: [item('c', 'Combined architecture')], source: 'merge', warnings: [], createdAt: '2026-11-15T10:00:00+00:00', updatedAt: '2026-11-15T10:00:00+00:00', createdBy: 'human', stale: false, staleReasons: [] };
    svc.combineDiagrams.mockResolvedValue({ id: 'j1', status: 'succeeded', progress: [], error: null, result: view });
    svc.architectureViews.mockResolvedValueOnce([]).mockResolvedValue([view]);
    open();
    expect(await screen.findByText('Combined architecture')).toBeInTheDocument();
    const selected = screen.getByRole('button', { name: /Combine selected \(0\)/ });
    expect(selected).toBeDisabled();
    fireEvent.click(screen.getByRole('checkbox', { name: 'M2' }));
    fireEvent.click(screen.getByRole('button', { name: /Combine selected \(1\)/ }));
    await waitFor(() => expect(svc.combineDiagrams).toHaveBeenCalledWith('aae', { requirementIds: ['BR-0002'], name: undefined, useLlm: false }));
    expect(await screen.findByLabelText('diagram Selected: M2: Combined architecture')).toBeInTheDocument();
  });

  it('flags a stale combined view and re-combines it under the same name', async () => {
    svc.projectDiagrams.mockResolvedValue([{ requirement: { id: 'BR-0001', externalId: 'M1', title: 'Pay' }, stale: false, staleReasons: [], generatedAt: '2026-11-15T10:00:00+00:00', source: 'llm', warnings: [], planAvailable: true, items: [] }]);
    svc.architectureViews.mockResolvedValue([{ id: 3, projectId: 'aae', name: 'Whole project', scope: { all: true }, requirementIds: ['BR-0001'], items: [], source: 'merge', warnings: [], createdAt: '', updatedAt: '2026-11-15T10:00:00+00:00', createdBy: 'human', stale: true, staleReasons: ['The diagrams of M1 changed after this view was combined.'] }]);
    svc.combineDiagrams.mockResolvedValue({ id: 'j2', status: 'succeeded', progress: [], error: null, result: null });
    open();
    expect(await screen.findByText(/The diagrams of M1 changed/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Re-combine' }));
    await waitFor(() => expect(svc.combineDiagrams).toHaveBeenCalledWith('aae', { requirementIds: undefined, name: 'Whole project', useLlm: false }));
  });
});
