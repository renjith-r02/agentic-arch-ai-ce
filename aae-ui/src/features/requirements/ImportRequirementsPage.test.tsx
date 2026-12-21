import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ importRequirements: vi.fn(), getJob: vi.fn() }));
const access = vi.hoisted(() => ({ canWrite: true }));
vi.mock('@/services/requirementsService', () => ({ requirementsService: svc }));
vi.mock('@/app/useCan', () => ({ useCan: () => access.canWrite }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ currentProject: { id: 'aae', name: 'AAE' }, projectsError: undefined, refreshProjects: vi.fn(), user: { id: 'u', name: 'Ann' } }) }));

import ImportRequirementsPage from './ImportRequirementsPage';

const open = () => render(<MemoryRouter><ImportRequirementsPage /></MemoryRouter>);
const button = () => screen.getByRole('button', { name: 'Import as implemented' });
const paste = (text: string) => fireEvent.change(screen.getByLabelText('Implemented requirements'), { target: { value: text } });

describe('ImportRequirementsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    access.canWrite = true;
  });

  it('imports a pasted list and says what was imported and skipped', async () => {
    svc.importRequirements.mockResolvedValue({ id: 'j', status: 'queued', progress: [] });
    svc.getJob.mockResolvedValue({ id: 'j', status: 'succeeded', progress: ['2 requirement(s) imported as Implemented', '1 skipped, already in the backlog: M1'], error: null });
    open();
    expect(button()).toBeDisabled();
    paste('Sign in\nPay');
    fireEvent.click(button());
    await waitFor(() => expect(svc.importRequirements).toHaveBeenCalledWith('aae', { text: 'Sign in\nPay', format: 'lines', by: 'Ann' }));
    expect(await screen.findByText(/1 skipped/, {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'View backlog' })).toBeInTheDocument();
  });

  it.each([['a.json', 'json'], ['a.CSV', 'csv'], ['a.md', 'document']])('reads the format of %s from its name', async (name, format) => {
    open();
    const file = new File(['content'], name);
    Object.defineProperty(file, 'text', { value: () => Promise.resolve('content') });
    fireEvent.change(screen.getByLabelText(/Upload file/), { target: { files: [file] } });
    await waitFor(() => expect(screen.getByLabelText('Format')).toHaveValue(format));
    await waitFor(() => expect(screen.getByLabelText('Implemented requirements')).toHaveValue('content'));
  });

  it('shows why the import was refused', async () => {
    svc.importRequirements.mockRejectedValue(new Error('the file is not valid JSON'));
    open();
    paste('{');
    fireEvent.click(button());
    expect(await screen.findByRole('alert')).toHaveTextContent('not valid JSON');
  });

  it('cannot be used with read-only access', () => {
    access.canWrite = false;
    open();
    paste('Sign in');
    expect(button()).toBeDisabled();
  });
});
