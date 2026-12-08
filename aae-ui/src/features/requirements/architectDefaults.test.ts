import { describe, expect, it } from 'vitest';
import type { ProjectArchitectInputs } from '@/types';
import { fillFromDefaults, wouldChange } from './architectDefaults';

const defaults: ProjectArchitectInputs = { decisions: 'Use Stripe', constraints: 'PCI DSS', rationale: '', stacks: ['Python', 'React'], updatedAt: null, updatedBy: null, revision: 1 };

describe('fillFromDefaults', () => {
  it('fills only the empty fields and keeps what the requirement already says', () => {
    const form = { decisions: 'Use Adyen', constraints: '  ', rationale: 'my note', stacks: [] };
    expect(fillFromDefaults(form, defaults)).toEqual({ decisions: 'Use Adyen', constraints: 'PCI DSS', rationale: 'my note', stacks: ['Python', 'React'] });
  });

  it('adds the project stacks without duplicating the ones already chosen', () => {
    expect(fillFromDefaults({ decisions: '', constraints: '', rationale: '', stacks: ['python'] }, defaults).stacks).toEqual(['python', 'React']);
  });

  it('does not change the form it was given', () => {
    const form = { decisions: '', constraints: '', rationale: '', stacks: [] as string[] };
    fillFromDefaults(form, defaults);
    expect(form).toEqual({ decisions: '', constraints: '', rationale: '', stacks: [] });
  });
});

describe('wouldChange', () => {
  it('is false when everything the defaults offer is already there', () => {
    expect(wouldChange({ decisions: 'x', constraints: 'y', rationale: '', stacks: ['Python', 'React'] }, defaults)).toBe(false);
  });

  it('is true when a field would be filled or a stack added', () => {
    expect(wouldChange({ decisions: '', constraints: 'y', rationale: '', stacks: ['Python', 'React'] }, defaults)).toBe(true);
    expect(wouldChange({ decisions: 'x', constraints: 'y', rationale: '', stacks: [] }, defaults)).toBe(true);
  });
});
