/** Label for requirements that have no module. */
export const UNASSIGNED = 'Unassigned';

export interface RequirementGroup<T> {
  /** The module name as first written (trimmed). */
  module: string;
  items: T[];
}

/**
 * Groups requirements by their module, for the grouped view of the requirements listing.
 * - modules are compared ignoring case and surrounding spaces ("Orders" and " orders " are one module);
 * - groups are sorted alphabetically, with "Unassigned" (no module) last;
 * - the order of the requirements inside a group is the order they came in, so the listing's sort still applies;
 * - only modules that have requirements appear (there are no empty groups).
 */
export function groupByModule<T extends { module?: string | null }>(items: readonly T[]): RequirementGroup<T>[] {
  const groups = new Map<string, RequirementGroup<T>>();
  for (const item of items) {
    const name = (item.module ?? '').trim() || UNASSIGNED;
    const key = name.toLowerCase();
    const group = groups.get(key);
    if (group) group.items.push(item);
    else groups.set(key, { module: name, items: [item] });
  }
  return [...groups.values()].sort((a, b) => {
    if (a.module === UNASSIGNED || b.module === UNASSIGNED) return a.module === UNASSIGNED ? (b.module === UNASSIGNED ? 0 : 1) : -1;
    return a.module.localeCompare(b.module, undefined, { sensitivity: 'base' });
  });
}
