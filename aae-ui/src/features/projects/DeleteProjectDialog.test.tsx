import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ list: vi.fn(), deletionPreview: vi.fn(), remove: vi.fn() }));
vi.mock('@/services/projectService', () => ({ projectService: svc }));
const session = vi.hoisted(() => ({ setCurrentProject: vi.fn(), refreshProjects: vi.fn(), me: undefined as unknown }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => session }));

import ProjectSelectorPage from './ProjectSelectorPage';

const project = { id: 'stylesync', name: 'StyleSync Wardrobe', description: 'AI wardrobe', status: 'Active', team: 'Design', updatedAt: '2026-11-15', updatedBy: 'Jamie', icon: 'hanger', accent: 'purple', acronym: 'SW' };
const other = { ...project, id: 'aae', name: 'Agentic Architecture Evolution', icon: 'folder', accent: 'blue', acronym: 'AAE' };
const preview = (over = {}) => ({
  project: { id: 'stylesync', name: 'StyleSync Wardrobe', acronym: 'SW' },
  counts: { requirements: 5, analysisRuns: 2, tickets: 9, implementationBriefs: 5, architectureViews: 1, repositories: 1, codeChunks: 321, graphNodes: 1234, accessGrants: 2 },
  repositories: [{ name: 'StyleSyncApp', path: '/code/StyleSyncApp', source: 'local' }], runningJobs: [], clonedFiles: null, ...over,
});
const open = () => render(<MemoryRouter><ProjectSelectorPage /></MemoryRouter>);
const openDialog = async (name = 'StyleSync Wardrobe') => {
  fireEvent.click(await screen.findByRole('button', { name: `More actions for ${name}` }));
  fireEvent.click(screen.getByRole('menuitem', { name: /Delete project/ }));
  return screen.findByRole('alertdialog');
};

beforeEach(() => {
  vi.clearAllMocks();
  session.me = undefined;
  svc.list.mockResolvedValue([project, other]);
  svc.deletionPreview.mockResolvedValue(preview());
});

describe('Delete project', () => {
  it('shows what will be deleted and keeps the button disabled until the name is typed', async () => {
    svc.remove.mockResolvedValue({ deleted: { id: 'stylesync', name: 'StyleSync Wardrobe' }, removed: {} });
    open();
    const dialog = await openDialog();
    const list = await within(dialog).findByRole('list', { name: 'Data that will be deleted' });
    expect(list).toHaveTextContent('5 requirements');
    expect(list).not.toHaveTextContent('sub-requirements');
    expect(list).toHaveTextContent('9 tickets');
    expect(list).toHaveTextContent('321 code chunks');
    expect(list).toHaveTextContent('1,234 graph nodes');
    expect(dialog).toHaveTextContent(/cannot be undone/);
    expect(dialog).toHaveTextContent(/repository folders are not deleted/);
    const del = within(dialog).getByRole('button', { name: 'Delete project permanently' });
    expect(del).toBeDisabled();
    fireEvent.change(within(dialog).getByLabelText('Type the project name to confirm'), { target: { value: 'stylesync' } });
    expect(del).toBeDisabled();  // the id is not enough in the UI: type the name
    fireEvent.change(within(dialog).getByLabelText('Type the project name to confirm'), { target: { value: 'styleSync wardrobe' } });
    expect(del).toBeEnabled();
    fireEvent.click(del);
    await waitFor(() => expect(svc.remove).toHaveBeenCalledWith('stylesync', 'styleSync wardrobe'));
    await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument());
    expect(screen.getByRole('status')).toHaveTextContent(/“StyleSync Wardrobe” and everything linked to it was deleted/);
    expect(svc.list).toHaveBeenCalledTimes(2);  // the list is reloaded
    expect(session.refreshProjects).toHaveBeenCalled();
  });

  it('can be cancelled without deleting anything', async () => {
    open();
    const dialog = await openDialog();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
    expect(svc.remove).not.toHaveBeenCalled();
  });

  it('is blocked while jobs are running and reports server errors', async () => {
    svc.deletionPreview.mockResolvedValueOnce(preview({ runningJobs: ['j1'] }));
    open();
    let dialog = await openDialog();
    fireEvent.change(await within(dialog).findByLabelText('Type the project name to confirm'), { target: { value: 'StyleSync Wardrobe' } });
    expect(within(dialog).getByRole('alert')).toHaveTextContent(/1 job\(s\) are still running/);
    expect(within(dialog).getByRole('button', { name: 'Delete project permanently' })).toBeDisabled();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));

    svc.remove.mockRejectedValue(new Error('could not delete the code graph in FalkorDB; nothing was deleted'));
    dialog = await openDialog();
    fireEvent.change(await within(dialog).findByLabelText('Type the project name to confirm'), { target: { value: 'StyleSync Wardrobe' } });
    await waitFor(() => expect(within(dialog).getByRole('button', { name: 'Delete project permanently' })).toBeEnabled());
    fireEvent.click(within(dialog).getByRole('button', { name: 'Delete project permanently' }));
    expect(await within(dialog).findByText(/nothing was deleted/)).toBeInTheDocument();
    expect(screen.getByRole('alertdialog')).toBeInTheDocument();  // stays open so the user can retry
  });

  it('only offers deletion to project admins when access is enforced', async () => {
    session.me = { enforce: true, platformAdmin: false, projects: { stylesync: { admin: true }, aae: { admin: false } } };
    open();
    fireEvent.click(await screen.findByRole('button', { name: 'More actions for Agentic Architecture Evolution' }));
    expect(screen.queryByRole('menuitem', { name: /Delete project/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'More actions for StyleSync Wardrobe' }));
    expect(screen.getByRole('menuitem', { name: /Delete project/ })).toBeInTheDocument();
  });
});
