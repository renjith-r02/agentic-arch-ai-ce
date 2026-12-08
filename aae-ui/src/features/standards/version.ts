import type { ChangeType } from '@/types';

/** Mirrors the server: Major 1.4 -> 2.0, Minor 1.4 -> 1.5, Patch 1.4 -> 1.4.1. */
export function bumpVersion(latest: string | null, change: ChangeType): string {
  if (!latest) return '1.0';
  const [major = 1, minor = 0, patch = 0] = latest.split('.').map(Number);
  if (change === 'Major') return `${major + 1}.0`;
  if (change === 'Patch') return `${major}.${minor}.${patch + 1}`;
  return `${major}.${minor + 1}`;
}
