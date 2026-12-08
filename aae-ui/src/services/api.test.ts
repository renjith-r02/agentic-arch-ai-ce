import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, api } from './http';
import { requirementsService } from './requirementsService';

const respond = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

afterEach(() => vi.restoreAllMocks());

describe('api()', () => {
  it('returns parsed JSON and builds the query string without undefined values', async () => {
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(respond(200, [{ id: 'x' }]));
    await expect(api('/projects', { query: { search: 'a', status: undefined } })).resolves.toEqual([{ id: 'x' }]);
    expect(f.mock.calls[0]![0]).toBe('/api/projects?search=a');
  });

  it('surfaces the server detail as ApiError', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(respond(503, { detail: 'knowledge base is empty' }));
    await expect(api('/x')).rejects.toMatchObject({ message: 'knowledge base is empty', status: 503 });
  });

  it('explains when the API is unreachable', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('fetch failed'));
    await expect(api('/x')).rejects.toBeInstanceOf(ApiError);
    await expect(api('/x')).rejects.toThrow(/aae start/);
  });
});

describe('requirementsService', () => {
  it('PATCHes priority overrides for the right project and requirement', async () => {
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(respond(200, { id: 'BR-001.01' }));
    await requirementsService.adjustPriority('my proj', 'BR-001.01', { priority: 'High', rank: 1, note: 'n' });
    const [url, init] = f.mock.calls[0]!;
    expect(url).toBe('/api/projects/my%20proj/requirements/BR-001.01/priority');
    expect(init?.method).toBe('PATCH');
    expect(JSON.parse(init?.body as string)).toEqual({ priority: 'High', rank: 1, note: 'n' });
  });

  it('loads project requirements from the API whatever their id looks like (REQ-AAE-09 is not a demo fixture)', async () => {
    const analysis = { id: 'REQ-AAE-09', externalId: 'REQ-RM-001', title: 'Backlog table', statement: 's', priority: 'High', moscow: 'Must', impact: 'High', history: [], qualityIssues: [], acceptanceCriteria: [], tasks: [], taskDetails: [], overridden: false };
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(respond(200, analysis));
    const detail = await requirementsService.get('REQ-AAE-09', 'aae');
    expect(f.mock.calls[0]![0]).toBe('/api/projects/aae/requirements/REQ-AAE-09');
    expect(detail.id).toBe('REQ-AAE-09');
    await expect(requirementsService.get('REQ-AAE-09')).rejects.toMatchObject({ message: 'Select a project first.' });
    f.mockClear();
    expect((await requirementsService.get('REQ-0012')).id).toBe('REQ-0012');  // the demo architecture spec is still a fixture
    expect(f).not.toHaveBeenCalled();
  });

  it('starts an analysis job', async () => {
    const f = vi.spyOn(globalThis, 'fetch').mockResolvedValue(respond(202, { id: 'j1', status: 'queued' }));
    const job = await requirementsService.startAnalysis('stylesync', { mode: 'document', text: 'hi' });
    expect(job.id).toBe('j1');
    expect(f.mock.calls[0]![0]).toBe('/api/projects/stylesync/analyses');
  });
});
