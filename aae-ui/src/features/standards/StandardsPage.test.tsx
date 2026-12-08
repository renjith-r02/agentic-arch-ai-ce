import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { StandardDetail, StandardSummary, StandardVersion } from '@/types';

const rule = (id: string, title: string, level: 'Required' | 'Recommended' | 'Optional' = 'Required') => ({ id, title, description: `${title} description`, level, tags: [] });
const version = (over: Partial<StandardVersion>): StandardVersion => ({
  id: 1, standardId: 'coding-python', version: '1.0', targetVersion: '1.0', status: 'published', changeType: 'Minor', versionNotes: '', reviewers: [],
  content: { rules: [rule('a', 'Format with ruff'), rule('b', 'Type hints', 'Recommended')], metadata: { owner: '', appliesTo: '', tags: [] }, notes: '' },
  baseVersion: null, changes: null, createdAt: '2024-05-10T09:00:00+00:00', createdBy: 'Alex Morgan', updatedAt: '2024-05-10T09:00:00+00:00', updatedBy: 'Alex Morgan',
  publishedAt: '2024-05-10T09:00:00+00:00', publishedBy: 'Alex Morgan', ...over,
});
const summary = (techStack: string): StandardSummary => ({ id: `coding-${techStack.toLowerCase()}`, category: 'coding', categoryLabel: 'Coding Standards', techStack, title: `${techStack} Coding Standards`, description: 'd', latestPublished: '1.0', hasDraft: false, ruleCount: 2, updatedAt: '2024-05-10T09:00:00+00:00' });

const svc = vi.hoisted(() => ({
  meta: vi.fn(), list: vi.fn(), get: vi.fn(), create: vi.fn(), saveDraft: vi.fn(), startDraft: vi.fn(), discardDraft: vi.fn(), publish: vi.fn(),
}));
vi.mock('@/services/standardsService', () => ({ standardsService: svc }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ user: { id: 'u1', name: 'Alex Morgan', email: '', role: '' } }) }));

import StandardsPage from './StandardsPage';

const published = version({});
const detail = (over?: Partial<StandardDetail>): StandardDetail => ({ standard: summary('Python'), versions: [published], current: published, ...over });

beforeEach(() => {
  vi.clearAllMocks();
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  svc.meta.mockResolvedValue({
    categories: [
      { id: 'security', label: 'Security Standards', description: '' }, { id: 'coding', label: 'Coding Standards', description: '' },
      { id: 'architecture', label: 'Architecture Standards', description: '' }, { id: 'testing', label: 'Testing Standards', description: '' },
    ],
    techStackSuggestions: ['Python', 'Go'], levels: [], changeTypes: [], users: [{ id: 'u-amit', name: 'Amit Kumar', email: '', role: 'Architect' }],
  });
  svc.list.mockImplementation(async (c: string) => (c === 'coding' ? [summary('Python'), summary('Unix')] : []));
  svc.get.mockResolvedValue(detail());
});

const open = () => render(<MemoryRouter initialEntries={['/standards?category=coding']}><StandardsPage /></MemoryRouter>);

describe('StandardsPage', () => {
  it('shows category tabs, per-technology coding standards and published rules read-only', async () => {
    open();
    expect(await screen.findByRole('heading', { name: /Python Coding Standards/ })).toBeInTheDocument();
    for (const t of ['Security Standards', 'Coding Standards', 'Architecture Standards', 'Testing Standards']) expect(screen.getByRole('tab', { name: t })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Python' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Unix' })).toBeInTheDocument();
    expect(screen.getByText('Format with ruff')).toBeInTheDocument();
    expect(screen.getAllByText(/read-only/).length).toBeGreaterThan(0);
    expect(screen.queryByRole('button', { name: /Add Rule/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Edit as new draft' })).toBeEnabled();
  });

  it('starts a draft, adds a rule, saves and publishes with the chosen change type', async () => {
    const draft = version({ id: 2, version: null, targetVersion: '1.1', status: 'draft', baseVersion: '1.0', changes: { added: 0, updated: 0, removed: 0, other: 0, total: 0 }, publishedAt: null, publishedBy: null });
    svc.startDraft.mockResolvedValue(undefined);
    svc.get.mockResolvedValueOnce(detail()).mockResolvedValue(detail({ versions: [draft, published], current: draft, standard: { ...summary('Python'), hasDraft: true } }));
    svc.saveDraft.mockResolvedValue(undefined);
    svc.publish.mockResolvedValue(undefined);
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Edit as new draft' }));
    await waitFor(() => expect(svc.startDraft).toHaveBeenCalledWith('coding-python', 'Alex Morgan', undefined));

    fireEvent.click(await screen.findByRole('button', { name: /Add Rule/ }));
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Use pathlib' } });
    fireEvent.click(screen.getByRole('button', { name: 'Done' }));
    expect(screen.getByText('Use pathlib')).toBeInTheDocument();
    expect(screen.getByText('Unsaved')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Save Draft' }));
    await waitFor(() => expect(svc.saveDraft).toHaveBeenCalled());
    const body = svc.saveDraft.mock.calls[0]![1];
    expect(body.content.rules.map((r: { title: string }) => r.title)).toContain('Use pathlib');
    expect(body.by).toBe('Alex Morgan');

    fireEvent.change(screen.getByLabelText('Change Type'), { target: { value: 'Major' } });
    expect(screen.getByRole('button', { name: /Publish Version v2\.0/ })).toBeInTheDocument();
  });

  it('adds a new technology as a coding standard', async () => {
    svc.create.mockResolvedValue(detail({ standard: summary('Go') }));
    open();
    fireEvent.click(await screen.findByRole('button', { name: /Add technology/ }));
    fireEvent.change(screen.getByLabelText('New technology'), { target: { value: 'Go' } });
    fireEvent.click(within(screen.getByLabelText('New technology').closest('form')!).getByRole('button', { name: 'Add' }));
    await waitFor(() => expect(svc.create).toHaveBeenCalledWith({ category: 'coding', techStack: 'Go', by: 'Alex Morgan' }));
  });

  describe('security, architecture and testing standards per technology', () => {
    const std = (category: string, label: string, techStack: string | null): StandardSummary => ({
      ...summary('Python'), id: techStack ? `${category}-${techStack.toLowerCase()}` : category, category: category as StandardSummary['category'], categoryLabel: label, techStack,
      title: techStack ? `${techStack} ${label}` : label });
    const openIn = (category: string) => render(<MemoryRouter initialEntries={[`/standards?category=${category}`]}><StandardsPage /></MemoryRouter>);

    it('shows the general standard as "General" next to the technology ones, and opens a technology one', async () => {
      svc.list.mockImplementation(async (c: string) => (c === 'security' ? [std('security', 'Security Standards', null), std('security', 'Security Standards', 'Python')] : []));
      svc.get.mockImplementation(async (id: string) => detail({ standard: std('security', 'Security Standards', id === 'security' ? null : 'Python'), current: version({ standardId: id }) }));
      openIn('security');
      expect(await screen.findByRole('button', { name: 'General' })).toHaveAttribute('aria-pressed', 'true');
      expect(screen.getByRole('button', { name: 'Python' })).toHaveAttribute('aria-pressed', 'false');
      expect(screen.queryByRole('button', { name: /Add general/ })).not.toBeInTheDocument();  // it already exists
      fireEvent.click(screen.getByRole('button', { name: 'Python' }));
      await waitFor(() => expect(svc.get).toHaveBeenCalledWith('security-python'));
      expect(screen.getByRole('button', { name: 'Python' })).toHaveAttribute('aria-pressed', 'true');
    });

    it('creates a standard for a technology in the chosen category', async () => {
      svc.list.mockImplementation(async (c: string) => (c === 'testing' ? [std('testing', 'Testing Standards', null)] : []));
      svc.get.mockResolvedValue(detail({ standard: std('testing', 'Testing Standards', null) }));
      svc.create.mockResolvedValue(detail({ standard: std('testing', 'Testing Standards', 'React') }));
      openIn('testing');
      fireEvent.click(await screen.findByRole('button', { name: /Add technology/ }));
      fireEvent.change(screen.getByLabelText('New technology'), { target: { value: 'React' } });
      fireEvent.click(within(screen.getByLabelText('New technology').closest('form')!).getByRole('button', { name: 'Add' }));
      await waitFor(() => expect(svc.create).toHaveBeenCalledWith({ category: 'testing', techStack: 'React', by: 'Alex Morgan' }));
    });

    it('offers to add the general standard when only technology ones exist', async () => {
      svc.list.mockImplementation(async (c: string) => (c === 'architecture' ? [std('architecture', 'Architecture Standards', 'Go')] : []));
      svc.get.mockResolvedValue(detail({ standard: std('architecture', 'Architecture Standards', 'Go') }));
      svc.create.mockResolvedValue(detail({ standard: std('architecture', 'Architecture Standards', null) }));
      openIn('architecture');
      expect(await screen.findByRole('button', { name: 'Go' })).toBeInTheDocument();
      fireEvent.click(screen.getByRole('button', { name: /Add general architecture standards/ }));
      await waitFor(() => expect(svc.create).toHaveBeenCalledWith({ category: 'architecture', techStack: undefined, by: 'Alex Morgan' }));
    });

    it('an empty category can start with the general standard or with a technology', async () => {
      svc.list.mockResolvedValue([]);
      openIn('security');
      expect(await screen.findByRole('button', { name: /Create Security Standards/ })).toBeInTheDocument();
      fireEvent.click(screen.getByRole('button', { name: 'Add for a technology' }));
      expect(await screen.findByLabelText('New technology')).toBeInTheDocument();  // the form opens even though nothing exists yet
    });
  });

  it('shows API errors from a failed action', async () => {
    svc.startDraft.mockRejectedValue(new Error('a draft already exists'));
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Edit as new draft' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('a draft already exists');
  });
});
