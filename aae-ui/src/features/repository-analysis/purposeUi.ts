import type { Tone } from '@/components/ui';
import type { Matched, PurposeCategory } from '@/types';

export const categoryTone: Record<PurposeCategory, Tone> = {
  api: 'purple', service: 'blue', 'data-access': 'teal', model: 'green', dto: 'gray', config: 'gray', 'ui-component': 'orange', security: 'red', integration: 'purple',
  util: 'gray', exception: 'red', type: 'gray', test: 'gray', other: 'gray',
};

/** How good a match is. Relevance (standard deviations above all candidates) is the measure; the cosine alone is uniformly high with a small embedding model. */
export function strength(m: Matched): { label: string; tone: Tone } {
  if (m.relevance === null) return m.score >= 0.5 ? { label: 'possible', tone: 'blue' } : { label: 'weak', tone: 'gray' };
  if (m.relevance >= 4) return { label: 'strong', tone: 'green' };
  if (m.relevance >= 3) return { label: 'good', tone: 'blue' };
  return { label: 'weak', tone: 'gray' };
}

export const matchTitle = (m: Matched) => `similarity ${m.score.toFixed(2)}${m.relevance === null ? '' : `, relevance ${m.relevance.toFixed(1)}σ`}`;
