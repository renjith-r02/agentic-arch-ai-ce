import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ classes: vi.fn(), requirementsForClass: vi.fn(), relatedCode: vi.fn(), traceability: vi.fn(), describe: vi.fn(), refine: vi.fn() }));
vi.mock('@/services/repositoryService', () => ({ repositoryService: svc }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ can: () => true }) }));

import { ClassPurposes } from './ClassPurposes';
import { RelatedCode } from './RelatedCode';
import { strength } from './purposeUi';

const cls = (name: string, over = {}) => ({ name, path: `app/${name}.py`, repository: 'shop', repositoryId: 'shop-1', line: 3, lang: 'python', category: 'service', summary: `Business service '${name}'. Operations: pay order`, methods: ['pay_order'], refined: false, ...over });
const repo = { id: 'shop-1', name: 'shop', lastScanAt: '2026-11-18T00:00:00+00:00', summary: {} } as never;
const open = (ui: React.ReactElement) => render(<MemoryRouter>{ui}</MemoryRouter>);
/** The section is collapsed by default: expand it. */
const expand = async () => fireEvent.click(await screen.findByRole('button', { name: /Classes by repository/ }));

beforeEach(() => {
  vi.clearAllMocks();
  svc.classes.mockResolvedValue({ classes: [cls('PaymentService'), cls('OrderRepository', { category: 'data-access' })], categories: { service: 1, 'data-access': 1 }, categoryLabels: { service: 'Business service', 'data-access': 'Data access' } });
});

describe('match strength', () => {
  it('uses relevance when there are enough candidates, otherwise the raw cosine', () => {
    expect(strength({ score: 0.83, relevance: 4.6 }).label).toBe('strong');
    expect(strength({ score: 0.83, relevance: 3.2 }).label).toBe('good');
    expect(strength({ score: 0.9, relevance: 1.8 }).label).toBe('weak');  // a high cosine alone proves nothing
    expect(strength({ score: 0.6, relevance: null }).label).toBe('possible');
    expect(strength({ score: 0.3, relevance: null }).label).toBe('weak');
  });
});

describe('Related code of a requirement', () => {
  it('lists the classes whose purpose matches, best first, with category, strength and location', async () => {
    svc.relatedCode.mockResolvedValue({ requirement: { id: 'REQ-AAE-02', externalId: 'M2', title: 'Pay order', kind: 'requirement' },
      classes: [{ ...cls('PaymentService'), score: 0.86, relevance: 4.4 }, { ...cls('OrderService', { category: 'service' }), score: 0.81, relevance: 3.1 }, { ...cls('Misc', { category: 'other' }), score: 0.78, relevance: 1.9 }] });
    open(<RelatedCode projectId="aae" reqRef="REQ-AAE-02" label="M2" />);
    const list = await screen.findByRole('list', { name: 'Related classes' });
    const items = within(list).getAllByRole('listitem');
    expect(items.map((i) => within(i).getByText(/^(strong|good|weak)$/).textContent)).toEqual(['strong', 'good', 'weak']);
    expect(items[0]).toHaveTextContent('PaymentService');
    expect(items[0]).toHaveTextContent('shop: app/PaymentService.py:3');
    expect(items[0]).toHaveTextContent('0.86 · 4.4σ');
    expect(svc.relatedCode).toHaveBeenCalledWith('aae', 'REQ-AAE-02');
  });

  it('explains when nothing has been scanned', async () => {
    svc.relatedCode.mockResolvedValue({ requirement: { id: 'x', externalId: null, title: 't', kind: 'requirement' }, classes: [] });
    open(<RelatedCode projectId="aae" reqRef="x" label="x" />);
    expect(await screen.findByText(/Scan a repository/)).toBeInTheDocument();
  });
});

describe('Classes by purpose', () => {
  it('filters and searches, and shows the requirements a class serves', async () => {
    svc.requirementsForClass.mockResolvedValue({ class: cls('PaymentService'), requirements: [{ id: 'REQ-AAE-02', externalId: 'M2', title: 'Pay order', statement: 's', priority: 'High', score: 0.85, relevance: 4.2 }] });
    open(<ClassPurposes projectId="aae" repos={[repo]} />);
    await expand();
    expect(await screen.findByText('PaymentService')).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Business service (1)' })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Category'), { target: { value: 'data-access' } });
    await waitFor(() => expect(svc.classes).toHaveBeenLastCalledWith('aae', { category: 'data-access', q: undefined }));
    fireEvent.change(screen.getByLabelText('Search classes'), { target: { value: 'pay' } });
    await waitFor(() => expect(svc.classes).toHaveBeenLastCalledWith('aae', { category: 'data-access', q: 'pay' }));

    fireEvent.click(await screen.findByRole('button', { name: 'Requirements served by PaymentService' }));
    const reqs = await screen.findByRole('list', { name: 'Requirements for PaymentService' });
    expect(within(reqs).getByRole('link', { name: 'M2' })).toHaveAttribute('href', '/requirements/REQ-AAE-02');
    expect(reqs).toHaveTextContent('strong');
    expect(svc.requirementsForClass).toHaveBeenCalledWith('aae', 'PaymentService', 'app/PaymentService.py');
  });

  it('checks traceability and lists the requirements no class matches', async () => {
    svc.traceability.mockResolvedValue({ minRelevance: 3, minScore: 0.5, summary: { requirements: 4, covered: 3, uncovered: ['REQ-AAE-09'], classes: 20, classesMatched: 7, coverage: 0.75 },
      requirements: [{ id: 'REQ-AAE-09', externalId: 'M3', title: 'Export audit log', covered: false, bestScore: 0.7, bestRelevance: 1.5, classes: [] }, { id: 'REQ-AAE-02', externalId: 'M2', title: 'Pay order', covered: true, bestScore: 0.9, bestRelevance: 4.1, classes: [] }] });
    open(<ClassPurposes projectId="aae" repos={[repo]} />);
    await expand();
    fireEvent.click(await screen.findByRole('button', { name: /Check traceability/ }));
    const t = await screen.findByRole('status', { name: 'Traceability' });
    expect(t).toHaveTextContent('3 of 4 requirements are served by a class (75%)');
    expect(t).toHaveTextContent('7 of 20 classes serve a requirement');
    fireEvent.click(within(t).getByText(/1 requirement with no matching class/));
    expect(within(t).getByRole('link', { name: 'M3' })).toHaveAttribute('href', '/requirements/REQ-AAE-09');
    expect(within(t).queryByRole('link', { name: 'M2' })).not.toBeInTheDocument();
  });

  it('rebuilds for free, and only asks for the token-costing LLM refinement after a confirmation', async () => {
    svc.describe.mockResolvedValue({ classes: 2, embedded: 2, unchanged: 0, removed: 0 });
    svc.refine.mockResolvedValue({ id: 'j1' });
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
    open(<ClassPurposes projectId="aae" repos={[repo]} />);
    await expand();
    fireEvent.click(await screen.findByRole('button', { name: 'Rebuild' }));
    expect(await screen.findByRole('status')).toHaveTextContent('2 embedded');
    fireEvent.click(screen.getByRole('button', { name: /Refine with LLM/ }));
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('costs tokens'));
    expect(svc.refine).not.toHaveBeenCalled();  // declined
    fireEvent.click(screen.getByRole('button', { name: /Refine with LLM/ }));
    await waitFor(() => expect(svc.refine).toHaveBeenCalledWith('aae', 'shop-1'));
  });

  it('is collapsed by default, loads nothing until it is opened, and can be collapsed again', async () => {
    open(<ClassPurposes projectId="aae" repos={[{ ...(repo as object), summary: { classPurposes: { classes: 170 } } } as never]} />);
    const toggle = await screen.findByRole('button', { name: /Classes by repository/ });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(toggle).toHaveTextContent('170 classes');  // the count comes from the scan summary: nothing is fetched yet
    expect(svc.classes).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: 'Rebuild' })).not.toBeInTheDocument();
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(await screen.findByText('PaymentService')).toBeInTheDocument();
    expect(svc.classes).toHaveBeenCalledTimes(1);
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByText('PaymentService')).not.toBeInTheDocument();
  });

  it('groups the classes under their repository, repositories by name', async () => {
    svc.classes.mockResolvedValue({ categories: { service: 3 }, categoryLabels: { service: 'Business service' },
      classes: [cls('UiThing', { repository: 'aae-ui', repositoryId: 'r-ui' }), cls('ApiThing', { repository: 'aae-api', repositoryId: 'r-api' }), cls('OtherApiThing', { repository: 'aae-api', repositoryId: 'r-api' })] });
    open(<ClassPurposes projectId="aae" repos={[repo]} />);
    await expand();
    const api = await screen.findByRole('region', { name: 'Classes of aae-api' });
    const ui = screen.getByRole('region', { name: 'Classes of aae-ui' });
    expect(within(api).getByRole('heading')).toHaveTextContent('aae-api 2 classes');
    expect(within(ui).getByRole('heading')).toHaveTextContent('aae-ui 1 class');
    expect(within(api).getByText('ApiThing')).toBeInTheDocument();
    expect(within(api).getByText('OtherApiThing')).toBeInTheDocument();
    expect(within(api).queryByText('UiThing')).not.toBeInTheDocument();
    expect(screen.getAllByRole('region').map((r) => r.getAttribute('aria-label'))).toEqual(['Classes of aae-api', 'Classes of aae-ui']);
  });
});
