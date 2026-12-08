import { describe, expect, it } from 'vitest';
import { UNASSIGNED, groupByModule } from './requirementUtils';

const r = (id: string, module?: string | null) => ({ id, module });

describe('groupByModule', () => {
  it('returns no groups for an empty list', () => {
    expect(groupByModule([])).toEqual([]);
  });

  it('puts every requirement in the group of its module, sorted alphabetically', () => {
    const groups = groupByModule([r('1', 'Orders'), r('2', 'Billing'), r('3', 'Orders'), r('4', 'Accounts')]);
    expect(groups.map((g) => g.module)).toEqual(['Accounts', 'Billing', 'Orders']);
    expect(groups.map((g) => g.items.map((i) => i.id))).toEqual([['4'], ['2'], ['1', '3']]);
  });

  it('keeps the incoming order inside a group, so the listing sort still applies', () => {
    const groups = groupByModule([r('9', 'A'), r('3', 'A'), r('7', 'A')]);
    expect(groups[0]!.items.map((i) => i.id)).toEqual(['9', '3', '7']);
  });

  it('collects requirements without a module under "Unassigned", shown last', () => {
    const groups = groupByModule([r('1', undefined), r('2', 'Zeta'), r('3', ''), r('4', '   '), r('5', null), r('6', 'Alpha')]);
    expect(groups.map((g) => g.module)).toEqual(['Alpha', 'Zeta', UNASSIGNED]);
    expect(groups[2]!.items.map((i) => i.id)).toEqual(['1', '3', '4', '5']);
  });

  it('treats module names that differ only in case or surrounding spaces as one module', () => {
    const groups = groupByModule([r('1', 'Orders'), r('2', ' orders '), r('3', 'ORDERS')]);
    expect(groups).toHaveLength(1);
    expect(groups[0]).toMatchObject({ module: 'Orders', items: [{ id: '1' }, { id: '2' }, { id: '3' }] });  // named as first written
  });

  it('sorts case-insensitively and a module literally called "Unassigned" merges with the empty ones', () => {
    expect(groupByModule([r('1', 'beta'), r('2', 'Alpha'), r('3', 'Gamma')]).map((g) => g.module)).toEqual(['Alpha', 'beta', 'Gamma']);
    const merged = groupByModule([r('1', 'Unassigned'), r('2', undefined), r('3', 'A')]);
    expect(merged.map((g) => [g.module, g.items.length])).toEqual([['A', 1], [UNASSIGNED, 2]]);
  });

  it('does not change its input and handles a single module', () => {
    const input = [r('1', 'Only'), r('2', 'Only')];
    const copy = [...input];
    expect(groupByModule(input)).toHaveLength(1);
    expect(input).toEqual(copy);
  });
});
