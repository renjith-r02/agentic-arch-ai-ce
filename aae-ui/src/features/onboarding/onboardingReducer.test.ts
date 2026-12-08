import { describe, expect, it } from 'vitest';
import { estimateConfidence, initialData, initialState, newRepositoryDraft, onboardingReducer, validateStep } from './onboardingReducer';

const repo = (location: string, over = {}) => ({ ...newRepositoryDraft(location), ...over });

describe('project id prefix (acronym)', () => {
  const base = { ...initialData, name: 'X', description: 'd', ownerId: 'u', techStack: ['React'], repositories: [{ ...newRepositoryDraft(), location: '/tmp/x' }] };
  it('is optional, but must be 2-8 letters or digits starting with a letter', () => {
    expect(validateStep(0, { ...base, acronym: '' }).acronym).toBeUndefined();
    expect(validateStep(0, { ...base, acronym: 'AAE' }).acronym).toBeUndefined();
    for (const bad of ['A', '1AB', 'TOOLONGONE', 'A-B']) expect(validateStep(0, { ...base, acronym: bad }).acronym).toMatch(/2-8 letters/);
  });
});

describe('validateStep', () => {
  it('requires name, description and a repository on step 1', () => {
    const errors = validateStep(0, initialData);
    expect(errors.name).toBeDefined();
    expect(errors.description).toBeDefined();
    expect(errors.repositories).toMatch(/at least one/);
  });

  it('accepts a valid details step with a local path or a git URL', () => {
    const base = { ...initialData, name: 'Order Service', description: 'Handles orders' };
    expect(validateStep(0, { ...base, repositories: [repo('/Users/me/code/orders')] })).toEqual({});
    expect(validateStep(0, { ...base, repositories: [repo('https://github.com/acme-inc/order-service')] })).toEqual({});
  });

  it('rejects empty rows, duplicates, unreachable and already-bound repositories', () => {
    const errs = (repositories: ReturnType<typeof repo>[]) => validateStep(1, { ...initialData, repositories }).repositories;
    expect(errs([repo('/a'), repo('  ')])).toMatch(/empty/);
    expect(errs([repo('/a'), repo('/a')])).toMatch(/twice/);
    expect(errs([repo('/a', { inspect: { ok: false, message: 'Path not found' } })])).toMatch(/could not be found/);
    expect(errs([repo('/a', { inspect: { ok: true, message: '', projectId: 'other' } })])).toMatch(/another project/);
    expect(errs([repo('/a', { inspect: { ok: true, message: '', projectId: null } })])).toBeUndefined();
  });
});

describe('onboardingReducer', () => {
  it('clears a field error when that field is edited', () => {
    const withError = { ...initialState, errors: { name: 'required' } };
    expect(onboardingReducer(withError, { type: 'update', patch: { name: 'x' } }).errors.name).toBeUndefined();
  });

  it('clears the repositories error when repositories change', () => {
    const withError = { ...initialState, errors: { repositories: 'bad' } };
    expect(onboardingReducer(withError, { type: 'update', patch: { repositories: [repo('/a')] } }).errors.repositories).toBeUndefined();
  });
});

describe('estimateConfidence', () => {
  it('rises when repositories are inspected and stacks are detected', () => {
    const raw = { ...initialData, repositories: [repo('/a')] };
    const inspected = { ...initialData, repositories: [repo('/a', { inspect: { ok: true, message: '', stacks: [{ id: 'python', label: 'Python', evidence: [] }] } })] };
    expect(estimateConfidence(inspected)).toBeGreaterThan(estimateConfidence(raw));
    expect(estimateConfidence(initialData)).toBe(40);
  });
});
