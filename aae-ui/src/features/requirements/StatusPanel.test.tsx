import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ setStatus: vi.fn() }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
const session = vi.hoisted(() => ({ writable: true }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ user: { id: 'u', name: 'Ann Lee', role: 'Engineer' }, can: () => session.writable }) }));

import { StatusPanel } from './StatusPanel';

const req = (over = {}) => ({ id: 'REQ-AAE-02', status: 'Approved', statusUpdatedAt: '2026-11-19T10:00:00+00:00', statusUpdatedBy: 'bob', tasksDone: 1, tasksTotal: 3, suggestedStatus: null,
  statusHistory: [{ at: '2026-11-18T09:00:00+00:00', by: 'ann', previous: 'Deferred', status: 'In Review', note: 'sent to review' }, { at: '2026-11-19T10:00:00+00:00', by: 'bob', previous: 'In Review', status: 'Approved', note: '' }], ...over }) as never;
const open = (r = req(), onChanged = vi.fn()) => render(<StatusPanel projectId="aae" requirement={r} onChanged={onChanged} />);

beforeEach(() => {
  vi.clearAllMocks();
  session.writable = true;
  svc.setStatus.mockResolvedValue({});
});

describe('StatusPanel', () => {
  it('shows the status, the task progress and the history (newest first)', () => {
    open();
    expect(screen.getByText('Approved', { selector: 'span' })).toBeInTheDocument();  // the badge (the dropdown and the history also mention it)
    expect(screen.getByText('1 of 3 tasks done')).toBeInTheDocument();
    const items = within(screen.getByRole('list', { name: 'Status history' })).getAllByRole('listitem');
    expect(items[0]).toHaveTextContent('In Review → Approved · bob');
    expect(items[1]).toHaveTextContent('Deferred → In Review · ann');
    expect(items[1]).toHaveTextContent('sent to review');
  });

  it('changes the status with a note, as the signed-in user, and tells the page to reload', async () => {
    const onChanged = vi.fn();
    open(req(), onChanged);
    expect(screen.getByRole('button', { name: 'Set status' })).toBeDisabled();  // nothing to change yet
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'In Progress' } });
    fireEvent.change(screen.getByLabelText('Note'), { target: { value: 'started coding' } });
    fireEvent.click(screen.getByRole('button', { name: 'Set status' }));
    await waitFor(() => expect(svc.setStatus).toHaveBeenCalledWith('aae', 'REQ-AAE-02', 'In Progress', 'started coding', 'Ann Lee'));
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
  });

  it('offers the status the tickets point to, but only applies it on request', async () => {
    open(req({ status: 'In Progress', tasksDone: 3, tasksTotal: 3, suggestedStatus: 'Implemented' }));
    expect(screen.getByRole('status')).toHaveTextContent('The progress of its tickets points to Implemented.');
    expect(svc.setStatus).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Mark as Implemented' }));
    await waitFor(() => expect(svc.setStatus).toHaveBeenCalledWith('aae', 'REQ-AAE-02', 'Implemented', '', 'Ann Lee'));
  });

  it('shows a server error, and is read-only without write access', async () => {
    svc.setStatus.mockRejectedValueOnce(new Error('status must be one of …'));
    const { unmount } = open();
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'Deferred' } });
    fireEvent.click(screen.getByRole('button', { name: 'Set status' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('status must be one of');
    unmount();
    session.writable = false;
    open(req({ suggestedStatus: 'Implemented' }));
    expect(screen.queryByLabelText('Status')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Set status' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Mark as/ })).not.toBeInTheDocument();
    expect(screen.getByText('Approved', { selector: 'span' })).toBeInTheDocument();
  });
});
