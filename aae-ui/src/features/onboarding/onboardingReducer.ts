import type { OnboardingData, RepositoryDraft } from '@/types';

export type StepIndex = 0 | 1 | 2;
export type Errors = Partial<Record<keyof OnboardingData, string>>;

export interface OnboardingState {
  step: StepIndex;
  data: OnboardingData;
  errors: Errors;
}

export type Action =
  | { type: 'update'; patch: Partial<OnboardingData> }
  | { type: 'setErrors'; errors: Errors }
  | { type: 'goTo'; step: StepIndex }
  | { type: 'reset' };

let counter = 0;
export const newRepositoryDraft = (location = ''): RepositoryDraft => ({ key: `repo-${Date.now().toString(36)}-${counter++}`, location });

export const initialData: OnboardingData = {
  name: '',
  description: '',
  ownerId: 'u-local',
  techStack: ['Spring Boot', 'React', 'PostgreSQL'],
  repositories: [],
  validateAccess: true,
  scanMode: 'now',
  standardId: '',
  acronym: '',
};

export const initialState: OnboardingState = { step: 0, data: initialData, errors: {} };

export function onboardingReducer(state: OnboardingState, action: Action): OnboardingState {
  switch (action.type) {
    case 'update': {
      // Clear errors for fields being edited.
      const errors = { ...state.errors };
      (Object.keys(action.patch) as Array<keyof OnboardingData>).forEach((k) => delete errors[k]);
      return { ...state, data: { ...state.data, ...action.patch }, errors };
    }
    case 'setErrors':
      return { ...state, errors: action.errors };
    case 'goTo':
      return { ...state, step: action.step, errors: {} };
    case 'reset':
      return initialState;
    default:
      return state;
  }
}

/** Field validation for a given step. Pure — easy to unit test. */
export function validateStep(step: StepIndex, data: OnboardingData): Errors {
  const errors: Errors = {};
  if (step === 0) {
    if (!data.name.trim()) errors.name = 'Project name is required.';
    else if (data.name.trim().length < 3) errors.name = 'Use at least 3 characters.';
    if (!data.description.trim()) errors.description = 'Description is required.';
    if (!data.ownerId) errors.ownerId = 'Select an owner.';
    if (!data.techStack.length) errors.techStack = 'Select at least one technology.';
    if (data.acronym.trim() && !/^[A-Za-z][A-Za-z0-9]{1,7}$/.test(data.acronym.trim())) errors.acronym = 'Use 2-8 letters or digits, starting with a letter (e.g. AAE).';
  }
  if (step === 0 || step === 1) {
    const repos = data.repositories;
    if (!repos.some((r) => r.location.trim())) errors.repositories = 'Add at least one repository (local path or git URL).';
    else if (repos.some((r) => !r.location.trim())) errors.repositories = 'Fill in or remove the empty repository rows.';
    else if (repos.some((r) => r.inspect && !r.inspect.ok)) errors.repositories = 'Fix or remove the repositories that could not be found.';
    else if (repos.some((r) => r.inspect?.projectId)) errors.repositories = 'A repository already belongs to another project.';
    else if (new Set(repos.map((r) => r.location.trim())).size !== repos.length) errors.repositories = 'The same repository is listed twice.';
  }
  if (step === 2 && !data.standardId) errors.standardId = 'Select a standards version.';
  return errors;
}

/**
 * Heuristic preview of knowledge-graph quality, shown before the first scan.
 * Purely illustrative — the real numbers come from the scan.
 */
export function estimateConfidence(data: OnboardingData): number {
  const repos = data.repositories.filter((r) => r.location.trim());
  if (!repos.length) return 40;
  let score = 40;
  score += Math.min(repos.length, 3) * 4;
  const inspected = repos.filter((r) => r.inspect?.ok);
  score += Math.round((inspected.length / repos.length) * 20);
  if (inspected.some((r) => (r.inspect?.stacks?.length ?? 0) > 0)) score += 10;
  score += Math.min(data.techStack.length, 3) * 2;
  if (data.description.trim().length > 40) score += 4;
  return Math.min(score, 100);
}
