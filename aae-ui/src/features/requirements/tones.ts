import type { Tone } from '@/components/ui';
import type { Level, MoSCoW, RequirementStatus } from '@/types';

export const moscowTone: Record<MoSCoW, Tone> = { Must: 'blue', Should: 'teal', Could: 'teal', "Won't": 'gray' };
export const STATUSES: RequirementStatus[] = ['In Review', 'Approved', 'In Progress', 'Implemented', 'Deferred'];
export const statusTone: Record<RequirementStatus, Tone> = { 'In Review': 'orange', Approved: 'blue', 'In Progress': 'purple', Implemented: 'green', Deferred: 'gray' };
export const levelDot: Record<Level, Tone> = { High: 'red', Medium: 'orange', Low: 'orange' };
export const levelRank: Record<Level, number> = { High: 3, Medium: 2, Low: 1 };
export const moscowRank: Record<MoSCoW, number> = { Must: 4, Should: 3, Could: 2, "Won't": 1 };
