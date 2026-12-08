import type { Overview } from '@/types';
import { api } from './http';

export const overviewService = {
  /** Portfolio overview: projects, their knowledge repositories, requirements and the standards that apply. */
  get(): Promise<Overview> {
    return api<Overview>('/overview');
  },
};
