import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ get: vi.fn(), access: vi.fn(), setEnforce: vi.fn(), createUser: vi.fn(), updateUser: vi.fn(), createGroup: vi.fn(), setGroupMembers: vi.fn(), deleteGroup: vi.fn(), setMember: vi.fn(), removeMember: vi.fn() }));
vi.mock('@/services/settingsService', () => ({ settingsService: svc }));
const session = vi.hoisted(() => ({ user: { id: 'u-alex', name: 'Alex Johnson', role: 'Platform Admin' } as { id: string; name: string; role: string }, me: undefined as unknown }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => session }));

import SettingsPage from './SettingsPage';

const levels = ['none', 'read', 'write'];
const areas = { tickets: 'Tickets', requirements: 'Requirements analysis', repositories: 'Repository analysis', architecture: 'Architecture & briefs' };
const roles = { 'project-admin': 'Project admin', contributor: 'Contributor', viewer: 'Viewer', custom: 'Custom' };
const user = (id: string, name: string, over = {}) => ({ id, name, email: `${id}@acme.com`, role: 'Engineer', title: 'Engineer', platformAdmin: false, active: true, ...over });
const member = (over = {}) => ({ projectId: 'aae', subjectType: 'user', subjectId: 'u-jamie', name: 'Jamie Lin', role: 'viewer', admin: false, access: { tickets: 'read', requirements: 'read', repositories: 'read', architecture: 'read' }, updatedAt: null, updatedBy: null, ...over });
const view = (over = {}) => ({
  enforce: false, canManageGlobal: true, areas, roles, levels,
  users: [user('u-alex', 'Alex Johnson', { platformAdmin: true }), user('u-jamie', 'Jamie Lin'), user('u-amit', 'Amit Kumar')],
  groups: [{ id: 'g-pay', name: 'Payments', description: 'Pay team', memberIds: ['u-jamie'] }],
  projects: [{ id: 'aae', name: 'Agentic Architecture Evolution', members: [member()] }, { id: 'stylesync', name: 'StyleSync', members: [] }],
  ...over,
});
const openAccess = async () => {
  render(<SettingsPage />);
  fireEvent.click(await screen.findByRole('tab', { name: /Users & access/ }));
};
beforeEach(() => {
  vi.clearAllMocks();
  session.user = { id: 'u-alex', name: 'Alex Johnson', role: 'Platform Admin' };
  session.me = { platformAdmin: true, adminProjects: ['aae', 'stylesync'], enforce: false, projects: {}, user: session.user };
  svc.get.mockResolvedValue({ providers: [], default: { provider: null, model: null }, assignments: [], embedding: { provider: 'local', model: 'm', dim: 512, active: { provider: 'local', model: 'm', dim: 512 }, restartRequired: false, localModels: [], apiDims: [] } });
  svc.access.mockResolvedValue(view());
});

describe('Settings access', () => {
  it('shows the tabs to a platform admin and the access tab only to a project admin', async () => {
    render(<SettingsPage />);
    expect(await screen.findByRole('tab', { name: /Models & keys/ })).toBeInTheDocument();
  });

  it('a project admin sees only the access tab, limited to their projects', async () => {
    session.me = { platformAdmin: false, adminProjects: ['aae'], enforce: true, projects: {}, user: session.user };
    session.user = { id: 'u-amit', name: 'Amit Kumar', role: 'Solution Architect' };
    svc.access.mockResolvedValue(view({ canManageGlobal: false, projects: [{ id: 'aae', name: 'Agentic Architecture Evolution', members: [member()] }] }));
    render(<SettingsPage />);
    expect(await screen.findByText('Project access')).toBeInTheDocument();
    expect(screen.queryByRole('tab')).not.toBeInTheDocument();
    expect(screen.queryByText('Access enforcement')).not.toBeInTheDocument();
    expect(screen.queryByText('Groups')).not.toBeInTheDocument();
    expect(screen.getByText(/Project admin: manage who can access your projects/)).toBeInTheDocument();
    expect(svc.get).not.toHaveBeenCalled();
  });

  it('turns enforcement on with the no-login caveat', async () => {
    svc.setEnforce.mockResolvedValue(view({ enforce: true }));
    await openAccess();
    expect(await screen.findByText('Not enforced')).toBeInTheDocument();
    expect(screen.getByText(/not a security boundary/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Turn enforcement on' }));
    await waitFor(() => expect(svc.setEnforce).toHaveBeenCalledWith(true));
    expect(await screen.findByText('Enforced')).toBeInTheDocument();
  });

  it('adds and edits users', async () => {
    svc.createUser.mockResolvedValue(view());
    svc.updateUser.mockResolvedValue(view());
    await openAccess();
    fireEvent.click(await screen.findByRole('checkbox', { name: 'Jamie Lin is a platform admin' }));
    await waitFor(() => expect(svc.updateUser).toHaveBeenCalledWith('u-jamie', { platformAdmin: true }));
    fireEvent.click(screen.getByRole('checkbox', { name: 'Amit Kumar is active' }));
    await waitFor(() => expect(svc.updateUser).toHaveBeenCalledWith('u-amit', { active: false }));
    expect(screen.getByRole('button', { name: 'Add user' })).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Priya Nair' } });
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'priya@acme.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add user' }));
    await waitFor(() => expect(svc.createUser).toHaveBeenCalledWith({ name: 'Priya Nair', email: 'priya@acme.com', title: '', platformAdmin: false }));
  });

  it('creates a group and changes its members', async () => {
    svc.createGroup.mockResolvedValue(view());
    svc.setGroupMembers.mockResolvedValue(view());
    await openAccess();
    const g = await screen.findByRole('group', { name: 'Group Payments' });
    expect(within(g).getByRole('checkbox', { name: 'Jamie Lin' })).toBeChecked();
    expect(within(g).getByRole('button', { name: 'Save members of Payments' })).toBeDisabled();
    fireEvent.click(within(g).getByRole('checkbox', { name: 'Amit Kumar' }));
    fireEvent.click(within(g).getByRole('button', { name: 'Save members of Payments' }));
    await waitFor(() => expect(svc.setGroupMembers).toHaveBeenCalledWith('g-pay', ['u-jamie', 'u-amit']));
    fireEvent.change(screen.getByLabelText('Group name'), { target: { value: 'Platform' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add group' }));
    await waitFor(() => expect(svc.createGroup).toHaveBeenCalledWith({ name: 'Platform', description: '' }));
  });

  it('manages project members: add, custom per-area access, remove', async () => {
    svc.setMember.mockResolvedValue(view());
    svc.removeMember.mockResolvedValue(view());
    await openAccess();
    const area = await screen.findByLabelText('Tickets access of Jamie Lin');
    expect(area).toBeDisabled();  // presets are fixed; only Custom sets areas
    fireEvent.change(screen.getByLabelText('Role of Jamie Lin'), { target: { value: 'custom' } });
    expect(screen.getByLabelText('Tickets access of Jamie Lin')).toBeEnabled();
    fireEvent.change(screen.getByLabelText('Tickets access of Jamie Lin'), { target: { value: 'write' } });
    fireEvent.change(screen.getByLabelText('Repository analysis access of Jamie Lin'), { target: { value: 'none' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save Jamie Lin' }));
    await waitFor(() => expect(svc.setMember).toHaveBeenCalledWith('aae', { subjectType: 'user', subjectId: 'u-jamie', role: 'custom', access: { tickets: 'write', requirements: 'read', repositories: 'none', architecture: 'read' } }));

    fireEvent.change(screen.getByLabelText('Member type'), { target: { value: 'group' } });
    fireEvent.change(screen.getByLabelText('Member'), { target: { value: 'g-pay' } });
    fireEvent.change(screen.getByLabelText('New member role'), { target: { value: 'project-admin' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add to project' }));
    await waitFor(() => expect(svc.setMember).toHaveBeenCalledWith('aae', { subjectType: 'group', subjectId: 'g-pay', role: 'project-admin', access: undefined }));
    fireEvent.click(screen.getByRole('button', { name: 'Remove Jamie Lin' }));
    await waitFor(() => expect(svc.removeMember).toHaveBeenCalledWith('aae', 'user', 'u-jamie'));

    fireEvent.change(screen.getByLabelText('Project'), { target: { value: 'stylesync' } });
    expect(screen.getByText(/No one has been given access yet/)).toBeInTheDocument();
  });

  it('shows a server error on the card', async () => {
    svc.createUser.mockRejectedValue(new Error('a user with email x@acme.com already exists'));
    await openAccess();
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'X' } });
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'x@acme.com' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add user' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('already exists');
  });
});
