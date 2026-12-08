import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { Repository } from '@/types';

const repo = (over: Partial<Repository> = {}): Repository => ({
  id: 'aae-aae-api', projectId: 'aae', name: 'aae-api', path: '/code/aae-api', remoteUrl: '', branch: 'main', source: 'local',
  stacks: [{ id: 'python', label: 'Python', description: '', cgcParsed: true, extraScanner: 'dependencies' }], status: 'scanned',
  configPath: '/code/aae-api/.aae-repo.config', createdAt: '2026-11-14T10:00:00+00:00', lastScanAt: '2026-11-14T10:05:00+00:00', lastScanSeconds: 4.2,
  lastScanError: null, graph: 'aae_aae', description: '', visibility: 'internal', indexMarkdown: true, includeSubdirectories: true, autoSync: false,
  readiness: { score: 78, scanned: true, label: 'Ready', notes: ['7 of 10 scanned files are parsed code (70%).'] },
  summary: { totalNodes: 686, totalRelationships: 965, nodes: { Function: 93, Class: 34, AaeEndpoint: 34 } }, ...over,
});
const stacks = [
  { id: 'python', label: 'Python', description: '', cgcParsed: true, extraScanner: 'dependencies' },
  { id: 'docker', label: 'Docker', description: '', cgcParsed: false, extraScanner: 'Dockerfiles' },
];

const svc = vi.hoisted(() => ({ stacks: vi.fn(), list: vi.fn(), add: vi.fn(), scan: vi.fn(), update: vi.fn(), generateMarkdown: vi.fn(), remove: vi.fn(), graph: vi.fn(), classes: vi.fn().mockResolvedValue({ classes: [], categories: {}, categoryLabels: {} }), requirementsForClass: vi.fn(), traceability: vi.fn(), describe: vi.fn(), refine: vi.fn() }));
const proj = vi.hoisted(() => ({ inspectRepository: vi.fn() }));
vi.mock('@/services/repositoryService', () => ({ repositoryService: svc }));
vi.mock('@/services/projectService', () => ({ projectService: proj }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: { getJob: vi.fn() } }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae', name: 'Agentic Architecture Evolution' }, projectsError: undefined, refreshProjects: vi.fn() }) }));

import RepositoriesPage from './RepositoriesPage';
const open = () => render(<MemoryRouter><RepositoriesPage /></MemoryRouter>);

beforeEach(() => {
  vi.clearAllMocks();
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  svc.stacks.mockResolvedValue(stacks);
  svc.list.mockResolvedValue([repo()]);
  svc.graph.mockResolvedValue({ graph: 'aae_aae', up: true, nodes: {}, totalNodes: 686, repositories: [] });
});

describe('RepositoriesPage', () => {
  it('puts "Classes by repository" below all the repositories, collapsed, and loads the classes only when it is opened', async () => {
    svc.list.mockResolvedValue([repo({ summary: { totalNodes: 5, classPurposes: { classes: 3 } } }), repo({ id: 'aae-aae-ui', name: 'aae-ui', summary: { totalNodes: 9, classPurposes: { classes: 4 } } })]);
    svc.classes.mockResolvedValue({ categories: { service: 1 }, categoryLabels: { service: 'Business service' }, classes: [{ name: 'PayService', path: 'a.py', repository: 'aae-ui', repositoryId: 'aae-aae-ui', line: 1, lang: 'python', category: 'service', summary: 'pays', methods: [], refined: false }] });
    open();
    const api = await screen.findByRole('heading', { name: /aae-api/ });
    const ui = screen.getByRole('heading', { name: /aae-ui/ });
    const toggle = screen.getByRole('button', { name: /Classes by repository/ });
    const after = (a: Element, b: Element) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    expect(after(api, toggle) && after(ui, toggle)).toBe(true);  // below every repository
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(toggle).toHaveTextContent('7 classes');
    expect(svc.classes).not.toHaveBeenCalled();
    fireEvent.click(toggle);
    expect(await screen.findByRole('region', { name: 'Classes of aae-ui' })).toBeInTheDocument();
    expect(svc.classes).toHaveBeenCalledTimes(1);
  });

  it('lists repositories with stacks, status and graph statistics', async () => {
    open();
    expect(await screen.findByRole('heading', { name: /aae-api/ })).toBeInTheDocument();
    expect(screen.getAllByText('Python').length).toBeGreaterThan(0);
    expect(screen.getByText('scanned')).toBeInTheDocument();
    expect(screen.getByText('686')).toBeInTheDocument();
    expect(screen.getByText(/aae_aae · 686 nodes/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Rescan' })).toBeEnabled();
  });

  it('checks a path, shows detected stacks and adds the repository with a scan', async () => {
    proj.inspectRepository.mockResolvedValue({ ok: true, message: 'Directory found.', kind: 'local', name: 'web', branch: 'main', stacks: [{ id: 'docker', label: 'Docker', evidence: ['Dockerfile'] }], projectId: null });
    svc.add.mockResolvedValue({ repository: repo({ id: 'aae-web', name: 'web' }), job: { id: 'j1', status: 'queued', repositoryId: 'aae-web', progress: [] } });
    open();
    await screen.findByRole('heading', { name: /aae-api/ });
    fireEvent.click(screen.getByRole('button', { name: 'Onboard Repository' }));
    fireEvent.change(screen.getByLabelText(/Repository URL/), { target: { value: '/code/web' } });
    fireEvent.blur(screen.getByLabelText(/Repository URL/));
    expect(await screen.findByText('Valid repository')).toBeInTheDocument();
    expect(screen.getByText('detected')).toBeInTheDocument();
    expect(screen.getByLabelText(/Repository Name/)).toHaveValue('web');
    fireEvent.click(screen.getByRole('button', { name: /Add repository/ }));
    await waitFor(() => expect(svc.add).toHaveBeenCalledWith('aae', { location: '/code/web', name: 'web', branch: 'main', stacks: undefined, description: '', visibility: 'internal', indexMarkdown: true, includeSubdirectories: true, autoSync: true, scan: true }));
  });

  it('shows the server error when adding fails (e.g. already bound to another project)', async () => {
    svc.add.mockRejectedValue(new Error("/code/x already belongs to project 'stylesync'"));
    open();
    await screen.findByRole('heading', { name: /aae-api/ });
    fireEvent.click(screen.getByRole('button', { name: 'Onboard Repository' }));
    fireEvent.change(screen.getByLabelText(/Repository URL/), { target: { value: '/code/x' } });
    fireEvent.click(screen.getByRole('button', { name: /Add repository/ }));
    expect(await screen.findByRole('alert')).toHaveTextContent("belongs to project 'stylesync'");
  });

  it('starts a rescan, which disables remove while it runs', async () => {
    svc.scan.mockResolvedValue({ id: 'j2', status: 'queued', repositoryId: 'aae-aae-api', progress: [] });
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Rescan' }));
    await waitFor(() => expect(svc.scan).toHaveBeenCalledWith('aae', 'aae-aae-api'));
    expect(await screen.findByLabelText('Scan progress')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Remove' })).toBeDisabled();
  });

  it('removes a repository after confirmation', async () => {
    svc.remove.mockResolvedValue(undefined);
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'Remove' }));
    expect(window.confirm).toHaveBeenCalled();
    await waitFor(() => expect(svc.remove).toHaveBeenCalledWith('aae', 'aae-aae-api'));
  });

  it('shows readiness and generates Markdown from the knowledge graph', async () => {
    svc.generateMarkdown.mockResolvedValue({ markdown: '# aae-api\n\n## Files', filename: 'aae-api.md', path: '/home/.aae/docs/aae/aae-api.md' });
    open();
    expect(await screen.findByRole('progressbar', { name: 'Knowledge readiness' })).toHaveAttribute('aria-valuenow', '78');
    expect(screen.getByText('The repository is ready to generate outputs.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Generate Markdown/ }));
    await waitFor(() => expect(svc.generateMarkdown).toHaveBeenCalledWith('aae', 'aae-aae-api'));
    expect(await screen.findByText('aae-api.md')).toBeInTheDocument();
    expect(screen.getByText(/## Files/)).toBeInTheDocument();
  });

  it('Generate Knowledge Graph starts a scan; Markdown is disabled until the repository has been scanned', async () => {
    svc.list.mockResolvedValue([repo({ lastScanAt: null, status: 'registered', readiness: { score: 40, scanned: false, label: 'Not scanned yet', notes: [] } })]);
    svc.scan.mockResolvedValue({ id: 'j9', status: 'queued', repositoryId: 'aae-aae-api', progress: [] });
    open();
    const md = await screen.findByRole('button', { name: /Generate Markdown/ });
    expect(md).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: /Generate Knowledge Graph/ }));
    await waitFor(() => expect(svc.scan).toHaveBeenCalledWith('aae', 'aae-aae-api'));
  });

  it('shows Knowledge Readiness first and opens the onboarding form below it only on click', async () => {
    open();
    const readiness = await screen.findByRole('heading', { name: /Knowledge Readiness/ });
    expect(screen.queryByLabelText(/Repository URL/)).not.toBeInTheDocument();
    const button = screen.getByRole('button', { name: 'Onboard Repository' });
    expect(readiness.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy(); // the button sits below the readiness card
    fireEvent.click(button);
    const form = screen.getByRole('form', { name: /Onboard Repository/ });
    expect(readiness.compareDocumentPosition(form) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Onboard Repository' })).not.toBeInTheDocument(); // replaced by the form
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByLabelText(/Repository URL/)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Onboard Repository' })).toBeInTheDocument();
  });

  it('closes the form after a repository is added', async () => {
    svc.add.mockResolvedValue({ repository: repo({ id: 'aae-web', name: 'web' }), job: null });
    open();
    await screen.findByRole('heading', { name: /aae-api/ });
    fireEvent.click(screen.getByRole('button', { name: 'Onboard Repository' }));
    fireEvent.change(screen.getByLabelText(/Repository URL/), { target: { value: '/code/web' } });
    fireEvent.click(screen.getByRole('button', { name: /Add repository/ }));
    await waitFor(() => expect(svc.add).toHaveBeenCalled());
    expect(await screen.findByRole('button', { name: 'Onboard Repository' })).toBeInTheDocument();
    expect(screen.queryByLabelText(/Repository URL/)).not.toBeInTheDocument();
  });

  it('shows the failure reason of a failed scan', async () => {
    svc.list.mockResolvedValue([repo({ status: 'failed', lastScanError: 'CgcError: cgc exited with code 2' })]);
    open();
    expect(await screen.findByRole('alert')).toHaveTextContent('code 2');
  });
});
