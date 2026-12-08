import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ get: vi.fn(), saveProvider: vi.fn(), testProvider: vi.fn(), saveDefault: vi.fn(), saveEmbedding: vi.fn(), saveAgentModel: vi.fn() }));
vi.mock('@/services/settingsService', () => ({ settingsService: svc }));
const session = vi.hoisted(() => ({ user: { id: 'u-alex', name: 'Alex Johnson', role: 'Platform Admin' } }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => session }));

import SettingsPage from './SettingsPage';

const provider = (id: string, label: string, configured: boolean, extra = {}) => ({
  id, label, configured, source: configured ? 'database' : null, keyHint: configured ? '…1234' : null, inferenceModel: `${id}-model`, defaultModel: `${id}-model`,
  models: [`${id}-model`, `${id}-small`], embeddingModels: id === 'anthropic' ? [] : [`${id}-embed`], updatedAt: configured ? '2026-11-17T10:00:00+00:00' : null, updatedBy: configured ? 'Alex Johnson' : null, ...extra,
});
const view = (over = {}) => ({
  providers: [provider('anthropic', 'Claude (Anthropic)', true), provider('gemini', 'Gemini (Google)', true), provider('openai', 'OpenAI', false)],
  default: { provider: null, model: null },
  assignments: [
    { role: 'requirements-analyst', label: 'Requirements Analyst Agent', description: 'Requirements analysis', provider: null, model: null, updatedAt: null },
    { role: 'impact-analyst', label: 'Impact Analysis Agent', description: 'Repository analysis', provider: null, model: null, updatedAt: null },
    { role: 'architecture-agent', label: 'Architecture Agent', description: 'Diagrams', provider: null, model: null, updatedAt: null },
  ],
  embedding: { provider: 'local', model: 'jinaai/jina-embeddings-v2-small-en', dim: 512, active: { provider: 'local', model: 'jinaai/jina-embeddings-v2-small-en', dim: 512 }, restartRequired: false,
    localModels: [{ model: 'jinaai/jina-embeddings-v2-small-en', dim: 512 }, { model: 'BAAI/bge-small-en-v1.5', dim: 384 }], apiDims: [512, 1536] },
  ...over,
});
beforeEach(() => {
  vi.clearAllMocks();
  session.user = { id: 'u-alex', name: 'Alex Johnson', role: 'Platform Admin' };
  svc.get.mockResolvedValue(view());
});

describe('Settings', () => {
  it('is for Admins only', async () => {
    session.user = { id: 'u-jamie', name: 'Jamie Lin', role: 'Engineer' };
    render(<SettingsPage />);
    expect(await screen.findByRole('alert')).toHaveTextContent(/Only an Admin/);
    expect(svc.get).not.toHaveBeenCalled();
  });

  it('shows each provider\'s key status without the key, and saves a new key and model', async () => {
    svc.saveProvider.mockResolvedValue(view({ providers: [provider('anthropic', 'Claude (Anthropic)', true), provider('gemini', 'Gemini (Google)', true), provider('openai', 'OpenAI', true)] }));
    render(<SettingsPage />);
    const openai = await screen.findByRole('group', { name: 'OpenAI' });
    expect(within(openai).getByText('No key')).toBeInTheDocument();
    expect(within(screen.getByRole('group', { name: 'Gemini (Google)' })).getByPlaceholderText(/Saved …1234/)).toHaveAttribute('type', 'password');
    expect(within(openai).getByRole('button', { name: 'Save' })).toBeDisabled();
    expect(within(openai).getByRole('button', { name: 'Test key' })).toBeDisabled();
    fireEvent.change(within(openai).getByLabelText('API key'), { target: { value: 'sk-new-key' } });
    fireEvent.change(within(openai).getByLabelText('Inference model'), { target: { value: 'gpt-5-mini' } });
    fireEvent.click(within(openai).getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(svc.saveProvider).toHaveBeenCalledWith('u-alex', 'openai', { apiKey: 'sk-new-key', inferenceModel: 'gpt-5-mini' }));
    await waitFor(() => expect(within(screen.getByRole('group', { name: 'OpenAI' })).getByText('Key saved')).toBeInTheDocument());
    expect(within(screen.getByRole('group', { name: 'OpenAI' })).getByLabelText('API key')).toHaveValue('');
  });

  it('tests a key and reports the result, and removes a saved key', async () => {
    svc.testProvider.mockResolvedValue({ ok: false, model: null, message: 'AuthenticationError: bad key' });
    svc.saveProvider.mockResolvedValue(view());
    render(<SettingsPage />);
    const g = await screen.findByRole('group', { name: 'Gemini (Google)' });
    fireEvent.click(within(g).getByRole('button', { name: 'Test key' }));
    expect(await within(g).findByText('AuthenticationError: bad key')).toHaveClass('bad');
    fireEvent.click(within(g).getByRole('button', { name: 'Remove key' }));
    await waitFor(() => expect(svc.saveProvider).toHaveBeenCalledWith('u-alex', 'gemini', { clearKey: true }));
  });

  it('maps agents to models: Gemini for requirements analysis, Claude for repository analysis', async () => {
    let current = view();
    svc.saveAgentModel.mockImplementation((_u: string, role: string, p: string, m: string) => {
      current = { ...current, assignments: current.assignments.map((a) => (a.role === role ? { ...a, provider: p, model: m } : a)) } as typeof current;
      return Promise.resolve(current);
    });
    render(<SettingsPage />);
    await screen.findByText('Agent models');
    expect(screen.getByLabelText('Requirements Analyst Agent provider').querySelector('option[value="openai"]')).toBeDisabled();  // no key: not selectable
    expect(screen.getByRole('button', { name: 'Save Requirements Analyst Agent' })).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Requirements Analyst Agent provider'), { target: { value: 'gemini' } });
    fireEvent.change(screen.getByLabelText('Requirements Analyst Agent model'), { target: { value: 'gemini-2.5-flash' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save Requirements Analyst Agent' }));
    await waitFor(() => expect(svc.saveAgentModel).toHaveBeenCalledWith('u-alex', 'requirements-analyst', 'gemini', 'gemini-2.5-flash'));
    fireEvent.change(screen.getByLabelText('Impact Analysis Agent provider'), { target: { value: 'anthropic' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save Impact Analysis Agent' }));
    await waitFor(() => expect(svc.saveAgentModel).toHaveBeenCalledWith('u-alex', 'impact-analyst', 'anthropic', undefined));
    expect(await screen.findByDisplayValue('gemini-2.5-flash')).toBeInTheDocument();
  });

  it('changes the embedding model with a re-index warning', async () => {
    svc.saveEmbedding.mockResolvedValue(view({ embedding: { ...view().embedding, provider: 'local', model: 'BAAI/bge-small-en-v1.5', dim: 384, restartRequired: true } }));
    render(<SettingsPage />);
    await screen.findByText('Embedding model');
    expect(screen.getByText(/jina-embeddings-v2-small-en/, { selector: 'strong' })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Model'), { target: { value: 'BAAI/bge-small-en-v1.5' } });
    expect(screen.getByRole('status')).toHaveTextContent(/must be rebuilt/);
    fireEvent.click(screen.getByRole('button', { name: 'Save embedding model' }));
    await waitFor(() => expect(svc.saveEmbedding).toHaveBeenCalledWith('u-alex', { provider: 'local', model: 'BAAI/bge-small-en-v1.5', dim: 384 }));
    expect(await screen.findByRole('status')).toHaveTextContent(/after the API restarts/);
  });

  it('shows a save error from the server', async () => {
    svc.saveDefault.mockRejectedValue(new Error('set the OpenAI API key first'));
    render(<SettingsPage />);
    await screen.findByText('Default model');
    fireEvent.change(screen.getByLabelText('Default provider'), { target: { value: 'gemini' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save default' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('set the OpenAI API key first');
  });
});
