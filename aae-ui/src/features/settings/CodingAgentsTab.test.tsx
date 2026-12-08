import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ list: vi.fn(), add: vi.fn(), update: vi.fn(), forProject: vi.fn(), setForProject: vi.fn(), setup: vi.fn() }));
const repos = vi.hoisted(() => ({ list: vi.fn() }));
vi.mock('@/services/codingAgentService', () => ({ codingAgentService: svc }));
vi.mock('@/services/repositoryService', () => ({ repositoryService: repos }));
vi.mock('@/app/SessionContext', () => ({
  useSession: () => ({ projects: [{ id: 'aae', name: 'AAE' }, { id: 'shop', name: 'Shop' }], currentProject: { id: 'aae', name: 'AAE' }, user: { id: 'u1', name: 'Ann' } }),
}));

import { CodingAgentsTab } from './CodingAgentsTab';

const agent = (id: string, name: string, client: string, enabled = true) => ({ id, name, client, enabled, description: `${name} agent`, ticketTypes: ['task', 'bug'], createdAt: '' });
const claude = agent('claude', 'Claude', 'claude');
const copilot = agent('github-copilot', 'GitHub Copilot', 'copilot');
const gone = agent('antigravity', 'Antigravity', 'antigravity', false);
const overview = (supported: string[], configured = false) => ({ configured, agents: [claude, copilot, gone].map((a) => ({ ...a, supported: a.enabled && supported.includes(a.id) })) });
const files = { client: 'claude', agent: 'Claude', notes: ['Copy each file to the path shown.'], files: [
  { path: 'CLAUDE.md', description: 'Instructions Claude Code reads.', content: '# AAE: working on AAE' }, { path: '.mcp.json', description: 'Connects Claude Code.', content: '{ "mcpServers": {} }' }] };

beforeEach(() => {
  vi.clearAllMocks();
  svc.list.mockResolvedValue({ agents: [claude, copilot, gone], clients: ['claude', 'copilot', 'antigravity', 'other'] });
  svc.forProject.mockResolvedValue(overview(['claude', 'github-copilot']));
  svc.setup.mockResolvedValue(files);
  repos.list.mockResolvedValue([{ id: 'aae-shop', name: 'shop-app' }]);
  Object.assign(navigator, { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
});

describe('Coding agents in Settings', () => {
  it('lists the coding agents with their tool and status, and can switch one off', async () => {
    svc.update.mockResolvedValue({ ...claude, enabled: false });
    render(<CodingAgentsTab />);
    const table = await screen.findByRole('table', { name: 'Coding agents' });
    expect(within(table).getByText('Claude Code')).toBeInTheDocument();
    expect(within(table).getByText('GitHub Copilot', { selector: 'strong' })).toBeInTheDocument();
    expect(within(table).getByText('Disabled')).toBeInTheDocument();
    fireEvent.click(within(table).getByRole('button', { name: 'Disable Claude' }));
    await waitFor(() => expect(svc.update).toHaveBeenCalledWith('claude', { enabled: false }));
    await waitFor(() => expect(svc.list.mock.calls.length).toBeGreaterThan(1));
  });

  it('adds a coding agent and shows why it could not be added', async () => {
    svc.add.mockRejectedValueOnce(new Error("an agent named 'Cursor' already exists")).mockResolvedValue({});
    render(<CodingAgentsTab />);
    const form = await screen.findByRole('form', { name: 'Add a coding agent' });
    expect(within(form).getByRole('button', { name: 'Add coding agent' })).toBeDisabled();
    fireEvent.change(within(form).getByLabelText('Name'), { target: { value: ' Cursor ' } });
    fireEvent.change(within(form).getByLabelText('Tool'), { target: { value: 'other' } });
    fireEvent.click(within(form).getByRole('button', { name: 'Add coding agent' }));
    expect(await within(form).findByRole('alert')).toHaveTextContent('already exists');
    fireEvent.click(within(form).getByRole('button', { name: 'Add coding agent' }));
    await waitFor(() => expect(svc.add).toHaveBeenLastCalledWith({ name: 'Cursor', client: 'other', description: '' }));
    await waitFor(() => expect(within(form).queryByRole('alert')).not.toBeInTheDocument());
  });
});

describe('Agents a project supports', () => {
  it('shows what the project supports and saves a new choice', async () => {
    svc.setForProject.mockResolvedValue(overview(['claude'], true));
    render(<CodingAgentsTab />);
    const list = await screen.findByRole('list', { name: 'Supported coding agents' });
    expect(screen.getByText(/has not chosen: every enabled coding agent is supported/)).toBeInTheDocument();
    expect(within(list).getByLabelText(/Claude/)).toBeChecked();
    expect(within(list).getByLabelText(/Antigravity/)).toBeDisabled();  // a disabled agent cannot be supported
    expect(screen.getByRole('button', { name: 'Save choice' })).toBeDisabled();
    fireEvent.click(within(list).getByLabelText(/GitHub Copilot/));
    fireEvent.click(screen.getByRole('button', { name: 'Save choice' }));
    await waitFor(() => expect(svc.setForProject).toHaveBeenCalledWith('aae', ['claude'], 'Ann'));
  });

  it('goes back to every enabled agent, and is read for the project that is picked', async () => {
    svc.forProject.mockResolvedValue(overview(['claude'], true));
    svc.setForProject.mockResolvedValue(overview(['claude', 'github-copilot']));
    render(<CodingAgentsTab />);
    const everyone = await screen.findByRole('button', { name: 'Support every enabled agent' });
    await waitFor(() => expect(everyone).toBeEnabled());  // enabled once the project's choice has loaded
    fireEvent.click(everyone);
    await waitFor(() => expect(svc.setForProject).toHaveBeenCalledWith('aae', null, 'Ann'));
    fireEvent.change(screen.getByLabelText('Project'), { target: { value: 'shop' } });
    await waitFor(() => expect(svc.forProject).toHaveBeenCalledWith('shop'));
  });

  it('shows why the choice could not be saved', async () => {
    svc.setForProject.mockRejectedValue(new Error('database is locked'));
    render(<CodingAgentsTab />);
    const list = await screen.findByRole('list', { name: 'Supported coding agents' });
    fireEvent.click(within(list).getByLabelText(/GitHub Copilot/));
    fireEvent.click(screen.getByRole('button', { name: 'Save choice' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('database is locked');
  });
});

describe('Setting a repository up', () => {
  it('generates the files for a tool and repository and copies them', async () => {
    render(<CodingAgentsTab />);
    const form = await screen.findByRole('form', { name: 'Generate setup files' });
    await within(form).findByRole('option', { name: 'shop-app' });
    fireEvent.change(within(form).getByLabelText('Repository'), { target: { value: 'aae-shop' } });
    fireEvent.change(within(form).getByLabelText('MCP server'), { target: { value: 'stdio' } });
    fireEvent.change(within(form).getByLabelText('aae-mcp directory'), { target: { value: '/opt/aae/aae-mcp' } });
    fireEvent.click(within(form).getByRole('button', { name: 'Generate files' }));
    await waitFor(() => expect(svc.setup).toHaveBeenCalledWith('aae', { client: 'claude', transport: 'stdio', repositoryId: 'aae-shop', mcpUrl: undefined, mcpDir: '/opt/aae/aae-mcp' }));
    const claudeMd = await screen.findByRole('region', { name: 'CLAUDE.md' });
    expect(within(claudeMd).getByText('# AAE: working on AAE')).toBeInTheDocument();
    expect(screen.getByRole('region', { name: '.mcp.json' })).toBeInTheDocument();
    expect(screen.getByText(/For Claude\. Copy each file to the path shown/)).toBeInTheDocument();
    fireEvent.click(within(claudeMd).getByRole('button', { name: 'Copy CLAUDE.md' }));
    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledWith('# AAE: working on AAE'));
    expect(await within(claudeMd).findByRole('button', { name: 'Copy CLAUDE.md' })).toHaveTextContent('Copied');
  });

  it('connects over HTTP when the server is already running', async () => {
    render(<CodingAgentsTab />);
    const form = await screen.findByRole('form', { name: 'Generate setup files' });
    fireEvent.change(within(form).getByLabelText('Coding tool'), { target: { value: 'copilot' } });
    fireEvent.change(within(form).getByLabelText('MCP server'), { target: { value: 'http' } });
    expect(within(form).queryByLabelText('aae-mcp directory')).not.toBeInTheDocument();
    fireEvent.change(within(form).getByLabelText('URL'), { target: { value: 'https://aae.example.com/mcp' } });
    fireEvent.click(within(form).getByRole('button', { name: 'Generate files' }));
    await waitFor(() => expect(svc.setup).toHaveBeenCalledWith('aae', { client: 'copilot', transport: 'http', repositoryId: undefined, mcpUrl: 'https://aae.example.com/mcp', mcpDir: undefined }));
  });

  it('shows why the files could not be generated', async () => {
    svc.setup.mockRejectedValue(new Error('the MCP URL must start with http:// or https://'));
    render(<CodingAgentsTab />);
    fireEvent.click(await screen.findByRole('button', { name: 'Generate files' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('the MCP URL must start with http');
    expect(screen.queryByRole('region', { name: 'CLAUDE.md' })).not.toBeInTheDocument();
  });
});
