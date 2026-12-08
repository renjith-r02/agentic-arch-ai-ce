import { describe, expect, it } from 'vitest';
import { groupByRepository } from './groupByRepository';

const c = (name: string, repositoryId: string, repository: string) => ({ name, repositoryId, repository });

describe('groupByRepository', () => {
  it('returns nothing for no classes', () => {
    expect(groupByRepository([])).toEqual([]);
  });

  it('puts each class under its repository, repositories sorted by name, classes in the incoming order', () => {
    const groups = groupByRepository([c('B', 'r-ui', 'aae-ui'), c('A', 'r-api', 'aae-api'), c('C', 'r-ui', 'aae-ui'), c('D', 'r-api', 'aae-api')]);
    expect(groups.map((g) => g.repository)).toEqual(['aae-api', 'aae-ui']);
    expect(groups.map((g) => g.items.map((i) => i.name))).toEqual([['A', 'D'], ['B', 'C']]);
  });

  it('keeps two repositories that share a name apart, and sorts case-insensitively', () => {
    const groups = groupByRepository([c('1', 'r2', 'shop'), c('2', 'r1', 'shop'), c('3', 'r3', 'Admin')]);
    expect(groups.map((g) => [g.repository, g.repositoryId])).toEqual([['Admin', 'r3'], ['shop', 'r1'], ['shop', 'r2']]);
  });

  it('does not change its input', () => {
    const input = [c('A', 'r1', 'x'), c('B', 'r2', 'a')];
    const copy = [...input];
    groupByRepository(input);
    expect(input).toEqual(copy);
  });
});
