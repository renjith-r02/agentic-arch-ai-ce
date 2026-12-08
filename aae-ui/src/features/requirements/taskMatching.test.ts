import { describe, expect, it } from 'vitest';
import type { ClassMatch, ImpactComponent, SubTaskDetail } from '@/types';
import { matchTaskCode, unmatchedCode, wordsOf } from './taskMatching';

const task = (title: string, description = ''): SubTaskDetail => ({ id: 'TSK-AAE-01', title, description, estCodingTokens: 1000 });
const component = (symbol: string, over: Partial<ImpactComponent> = {}): ImpactComponent => ({
  repository: 'shop', path: 'app/orders.py', symbol, kind: 'function', relation: 'similar', why: '', changeNeeded: '', score: 0.9, line: 1, ...over,
});
const cls = (name: string, summary: string, path = 'app/x.py'): ClassMatch => ({ name, summary, path, repository: 'shop', repositoryId: 'r', category: 'service', score: 0.8, relevance: 3 }) as unknown as ClassMatch;

describe('wordsOf', () => {
  it('splits camelCase, snake_case and paths, and drops short and common words', () => {
    expect([...wordsOf('GiftCardService create_order app/orders.py and the')].sort()).toEqual(['app', 'card', 'create', 'gift', 'order', 'orders', 'service']);
  });
});

describe('matchTaskCode', () => {
  const components = [component('GiftCardService'), component('checkout_view', { path: 'app/views.py' })];
  const classes = [cls('GiftCardRepository', 'Stores gift card balances'), cls('InvoicePrinter', 'Prints invoices')];

  it('shows the components and classes that share words with the task', () => {
    const found = matchTaskCode(task('Add gift card model', 'gift_cards table and balance'), components, classes);
    expect(found.components.map((c) => c.symbol)).toEqual(['GiftCardService']);
    expect(found.classes.map((c) => c.name)).toEqual(['GiftCardRepository']);
  });

  it('shows nothing when a single common word is all they share', () => {
    expect(matchTaskCode(task('Gift screen'), components, classes)).toEqual({ components: [], classes: [] });
  });

  it('uses what the impact analysis says has to change', () => {
    const c = component('checkout_view', { changeNeeded: 'Accept a gift card payment method' });
    expect(matchTaskCode(task('Gift card payment option'), [c], []).components).toEqual([c]);
  });
});

describe('unmatchedCode', () => {
  it('keeps what no task claimed', () => {
    const tasks = [task('Add gift card model')];
    const components = [component('GiftCardService'), component('LoginForm', { path: 'app/auth.py' })];
    expect(unmatchedCode(tasks, components, []).components.map((c) => c.symbol)).toEqual(['LoginForm']);
  });
});
