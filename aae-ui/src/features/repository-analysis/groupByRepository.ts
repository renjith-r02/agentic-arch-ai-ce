export interface RepositoryGroup<T> {
  repositoryId: string;
  /** The repository's name. */
  repository: string;
  items: T[];
}

/**
 * Groups classes under the repository they belong to: repositories sorted by name (ignoring case), classes in the order they came in.
 * Only repositories that have classes appear.
 */
export function groupByRepository<T extends { repositoryId: string; repository: string }>(items: readonly T[]): RepositoryGroup<T>[] {
  const groups = new Map<string, RepositoryGroup<T>>();
  for (const item of items) {
    const group = groups.get(item.repositoryId);
    if (group) group.items.push(item);
    else groups.set(item.repositoryId, { repositoryId: item.repositoryId, repository: item.repository, items: [item] });
  }
  return [...groups.values()].sort((a, b) => a.repository.localeCompare(b.repository, undefined, { sensitivity: 'base' }) || a.repositoryId.localeCompare(b.repositoryId));
}
