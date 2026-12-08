import type { ProjectArchitectInputs } from '@/types';

/** The editable architect inputs of a requirement. */
export type ArchitectInputsForm = { decisions: string; constraints: string; rationale: string; stacks: string[] };

const TEXT_KEYS = ['decisions', 'constraints', 'rationale'] as const;

/**
 * Fills the fields of `form` that are empty from the project's defaults and adds the project's stacks.
 * Anything already entered is kept: the requirement's own values win over the defaults.
 */
export function fillFromDefaults(form: ArchitectInputsForm, defaults: ProjectArchitectInputs): ArchitectInputsForm {
  const filled = { ...form };
  for (const key of TEXT_KEYS) {
    if (!form[key].trim() && defaults[key].trim()) filled[key] = defaults[key];
  }
  const known = new Set(form.stacks.map((s) => s.toLowerCase()));
  filled.stacks = [...form.stacks, ...defaults.stacks.filter((s) => !known.has(s.toLowerCase()))];
  return filled;
}

/** True when loading the defaults would change `form`. */
export function wouldChange(form: ArchitectInputsForm, defaults: ProjectArchitectInputs): boolean {
  const next = fillFromDefaults(form, defaults);
  return TEXT_KEYS.some((key) => next[key] !== form[key]) || next.stacks.length !== form.stacks.length;
}
