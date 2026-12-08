import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ getDiagrams: vi.fn(), getArchitectInputs: vi.fn(), saveArchitectInputs: vi.fn(), regenerateDiagrams: vi.fn(), getJob: vi.fn(), getPlan: vi.fn(), runPlan: vi.fn(), deletePlan: vi.fn(), getBrief: vi.fn(), briefVersions: vi.fn(), saveBrief: vi.fn(), saveProjectArchitectInputs: vi.fn() }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ user: { id: 'u', name: 'Ann' } }) }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
const stds = vi.hoisted(() => ({ list: vi.fn() }));
vi.mock('@/services/standardsService', () => ({ standardsService: stds }));
vi.mock('./MermaidDiagram', () => ({ MermaidDiagram: ({ source, title }: { source: string; title: string }) => <pre aria-label={`diagram ${title}`}>{source}</pre> }));

import { ArchitectureBundle } from './ArchitectureBundle';

const diagramSet = (over = {}) => ({
  items: [{ id: 'd1', title: 'Component view', kind: 'component', description: 'Where gift cards fit', mermaid: 'flowchart LR\n a-->b', generatedAt: '2026-11-15T10:00:00+00:00' },
          { id: 'd2', title: 'Payment flow', kind: 'sequence', description: 'Runtime flow', mermaid: 'sequenceDiagram\n A->>B: pay', generatedAt: '2026-11-15T10:00:00+00:00' }],
  generatedAt: '2026-11-15T10:00:00+00:00', source: 'llm', warnings: [], stale: false, staleReasons: [], planAvailable: true, ...over,
});
const inputs = { decisions: 'Use Stripe', constraints: 'No direct DB access', rationale: '', stacks: [] as string[], updatedAt: '2026-11-15T09:00:00+00:00', updatedBy: 'ann', revision: 1 };

beforeEach(() => {
  vi.clearAllMocks();
  svc.getDiagrams.mockResolvedValue(diagramSet());
  svc.getArchitectInputs.mockResolvedValue(inputs);
  svc.getPlan.mockResolvedValue(null);
  svc.getBrief.mockResolvedValue(null);
  svc.briefVersions.mockResolvedValue([]);
  HTMLElement.prototype.scrollIntoView = vi.fn();
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  stds.list.mockResolvedValue([{ techStack: 'Spring Boot' }, { techStack: 'Python' }, { techStack: null }]);
});
const open = () => render(<ArchitectureBundle projectId="aae" reqRef="REQ-0002" label="M2" />);

describe('Architecture Diagrams', () => {
  it('shows the generated diagrams (renamed section) with their descriptions', async () => {
    open();
    expect(await screen.findByRole('heading', { name: 'Architecture Diagrams' })).toBeInTheDocument();
    expect(screen.queryByText(/Linked Architecture Diagrams/)).not.toBeInTheDocument();
    expect(await screen.findByLabelText('diagram Component view')).toHaveTextContent('flowchart LR');
    expect(screen.getByLabelText('diagram Payment flow')).toHaveTextContent('sequenceDiagram');
    expect(screen.getByText('Where gift cards fit')).toBeInTheDocument();
    expect(screen.getByText(/by LLM from the change plan and architect inputs/)).toBeInTheDocument();
    expect(screen.queryByText(/out of date|Regenerate to bring/)).not.toBeInTheDocument();
  });

  it('prefills the architect inputs, saves edits and flags the diagrams as needing regeneration', async () => {
    svc.saveArchitectInputs.mockResolvedValue({ ...inputs, decisions: 'Use Adyen', revision: 2 });
    open();
    const decisions = await screen.findByLabelText('Architectural Decisions');
    expect(decisions).toHaveValue('Use Stripe');
    expect(screen.getByRole('button', { name: /Save architect inputs/ })).toBeDisabled();
    fireEvent.change(decisions, { target: { value: 'Use Adyen' } });
    svc.getDiagrams.mockResolvedValue(diagramSet({ stale: true, staleReasons: ['The architect inputs changed after these diagrams were generated.'] }));
    fireEvent.click(screen.getByRole('button', { name: /Save architect inputs/ }));
    await waitFor(() => expect(svc.saveArchitectInputs).toHaveBeenCalledWith('aae', 'REQ-0002', { decisions: 'Use Adyen', constraints: 'No direct DB access', rationale: '', stacks: [] }));
    expect(await screen.findByText(/architect inputs changed after these diagrams were generated/)).toBeInTheDocument();
    expect(screen.getByText(/Regenerate to bring the diagrams up to date/)).toBeInTheDocument();
  });

  it('regenerates the diagrams from the changes and shows the new ones', async () => {
    svc.getDiagrams.mockResolvedValueOnce(diagramSet({ stale: true, staleReasons: ['The change plan was updated after these diagrams were generated.'] }))
      .mockResolvedValue(diagramSet({ items: [{ id: 'd9', title: 'Fresh view', kind: 'component', description: '', mermaid: 'flowchart LR\n x-->y', generatedAt: '2026-11-15T11:00:00+00:00' }] }));
    svc.regenerateDiagrams.mockResolvedValue({ id: 'j1', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j1', status: 'succeeded', progress: ['saved 1 architecture diagram(s)'], error: null });
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Regenerate' }));
    await waitFor(() => expect(svc.regenerateDiagrams).toHaveBeenCalledWith('aae', 'REQ-0002'));
    expect(await screen.findByLabelText('diagram Fresh view', {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.queryByText(/Regenerate to bring/)).not.toBeInTheDocument();
  });

  it('explains that diagrams follow the change plan and leads to it when the requirement was never analyzed', async () => {
    svc.getDiagrams.mockResolvedValue(diagramSet({ items: [], generatedAt: null, source: null, planAvailable: false }));
    open();
    expect(await screen.findByText(/generated right after the change plan is analyzed/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Regenerate|^Generate$/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Analyze the change plan' }));
    expect(HTMLElement.prototype.scrollIntoView).toHaveBeenCalled();
  });

  it('shows why a regeneration failed', async () => {
    svc.regenerateDiagrams.mockResolvedValue({ id: 'j2', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j2', status: 'failed', progress: [], error: 'ServiceError: analyze the requirement first' });
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Regenerate' }));
    expect(await screen.findByRole('alert', {}, { timeout: 5000 })).toHaveTextContent('analyze the requirement first');
  });

  it('lets the architect choose coding standard stacks, including ones without a standard, and saves them', async () => {
    svc.saveArchitectInputs.mockResolvedValue({ ...inputs, stacks: ['Spring Boot', 'React Native'], revision: 2 });
    open();
    const spring = await screen.findByRole('button', { name: 'Spring Boot' });
    expect(spring).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(spring);
    expect(spring).toHaveAttribute('aria-pressed', 'true');
    fireEvent.change(screen.getByLabelText('Add a stack'), { target: { value: 'React Native' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add stack' }));
    expect(screen.getByRole('button', { name: 'React Native' })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(screen.getByRole('button', { name: /Save architect inputs/ }));
    await waitFor(() => expect(svc.saveArchitectInputs).toHaveBeenCalledWith('aae', 'REQ-0002', expect.objectContaining({ stacks: ['Spring Boot', 'React Native'], decisions: 'Use Stripe' })));
  });
});

describe('Architecture section order (TSK-AAE-103)', () => {
  it('bundles the architect inputs, then the change plan, then the diagrams, then the implementation brief in one section', async () => {
    open();
    expect(await screen.findByRole('heading', { name: 'Architecture', level: 2 })).toBeInTheDocument();
    const section = document.getElementById('sec-architecture') as HTMLElement;
    const order = ['sec-architect', 'sec-plan', 'sec-diagrams', 'sec-brief'].map((id) => section.querySelector(`#${id}`) as HTMLElement);
    expect(order.every(Boolean)).toBe(true);
    order.slice(1).forEach((el, i) => expect(order[i]!.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy());
  });

  it('re-reads the change plan and the diagrams after the architect inputs are saved', async () => {
    svc.saveArchitectInputs.mockResolvedValue({ ...inputs, decisions: 'Use Adyen', revision: 2 });
    open();
    fireEvent.change(await screen.findByLabelText('Architectural Decisions'), { target: { value: 'Use Adyen' } });
    const plans = svc.getPlan.mock.calls.length;
    fireEvent.click(screen.getByRole('button', { name: /Save architect inputs/ }));
    await waitFor(() => expect(svc.getPlan.mock.calls.length).toBeGreaterThan(plans));
    expect(screen.getByText(/Analyze the change plan again to apply them/)).toBeInTheDocument();
  });
});

describe('Project-level architect inputs (TSK-AAE-104)', () => {
  const projectDefaults = { decisions: 'Use Stripe everywhere', constraints: 'PCI DSS', rationale: '', stacks: ['Python'], updatedAt: '2026-11-27T10:00:00+00:00', updatedBy: 'amit', revision: 2 };

  it('shows what the requirement inherits: the project value as a placeholder, the project stacks and who saved the defaults', async () => {
    svc.getArchitectInputs.mockResolvedValue({ ...inputs, decisions: '', constraints: '', project: projectDefaults });
    open();
    expect(await screen.findByLabelText('Architectural Decisions')).toHaveAttribute('placeholder', 'Project default: Use Stripe everywhere');
    expect(screen.getByLabelText('Constraints')).toHaveAttribute('placeholder', 'Project default: PCI DSS');
    expect(screen.getByText(/Also applied from the project defaults: Python/)).toBeInTheDocument();
    expect(screen.getByText(/Project defaults apply to every field this requirement leaves empty/)).toBeInTheDocument();
    expect(screen.getByText(/by amit/)).toBeInTheDocument();
  });

  it('loads the project defaults into the empty fields only, and the result can be saved as the requirement\'s own', async () => {
    svc.getArchitectInputs.mockResolvedValue({ ...inputs, decisions: 'Use Adyen', constraints: '', project: projectDefaults });
    svc.saveArchitectInputs.mockResolvedValue({ ...inputs, revision: 2 });
    open();
    expect(await screen.findByLabelText('Architectural Decisions')).toHaveValue('Use Adyen');
    fireEvent.click(screen.getByRole('button', { name: 'Load project defaults' }));
    expect(screen.getByLabelText('Architectural Decisions')).toHaveValue('Use Adyen');  // its own decision is kept
    expect(screen.getByLabelText('Constraints')).toHaveValue('PCI DSS');  // the empty one is filled
    expect(screen.getByRole('button', { name: 'Python' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Load project defaults' })).toBeDisabled();  // nothing left to load
    fireEvent.click(screen.getByRole('button', { name: /Save architect inputs/ }));
    await waitFor(() => expect(svc.saveArchitectInputs).toHaveBeenCalledWith('aae', 'REQ-0002', { decisions: 'Use Adyen', constraints: 'PCI DSS', rationale: '', stacks: ['Python'] }));
  });

  it('has nothing to load when there are no project defaults', async () => {
    svc.getArchitectInputs.mockResolvedValue({ ...inputs, project: null });
    open();
    expect(await screen.findByRole('button', { name: 'Load project defaults' })).toBeDisabled();
  });

  it('says there are no project defaults yet, and does not offer to save an empty form', async () => {
    svc.getArchitectInputs.mockResolvedValue({ ...inputs, decisions: '', constraints: '', rationale: '', stacks: [], project: null });
    open();
    expect(await screen.findByText(/No project defaults yet/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save as project defaults' })).toBeDisabled();
  });

  it('saves the form as the project defaults after a confirmation, then re-reads the requirement', async () => {
    svc.saveProjectArchitectInputs.mockResolvedValue(projectDefaults);
    open();
    fireEvent.change(await screen.findByLabelText('Architectural Decisions'), { target: { value: 'Use Adyen' } });
    const reads = svc.getArchitectInputs.mock.calls.length;
    fireEvent.click(screen.getByRole('button', { name: 'Save as project defaults' }));
    expect(window.confirm).toHaveBeenCalled();
    await waitFor(() => expect(svc.saveProjectArchitectInputs).toHaveBeenCalledWith('aae', { decisions: 'Use Adyen', constraints: 'No direct DB access', rationale: '', stacks: [], by: 'Ann' }));
    await waitFor(() => expect(svc.getArchitectInputs.mock.calls.length).toBeGreaterThan(reads));
  });

  it('does not touch the project defaults when the confirmation is declined', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(false);
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Save as project defaults' }));
    expect(svc.saveProjectArchitectInputs).not.toHaveBeenCalled();
  });

  it('shows why the project defaults could not be saved', async () => {
    svc.saveProjectArchitectInputs.mockRejectedValue(new Error('You only have read access to Architecture & briefs'));
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Save as project defaults' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('read access');
  });
});
