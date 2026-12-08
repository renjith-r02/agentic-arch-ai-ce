import type { IconName } from '@/components/icons/Icon';
import type { Tone } from '@/components/ui';
import type { TicketPriority, TicketStatus, TicketType } from '@/types';

export const typeIcon: Record<TicketType, { icon: IconName; tone: Tone }> = {
  'architecture-change-request': { icon: 'layers', tone: 'orange' },
  'impact-analysis-task': { icon: 'target', tone: 'purple' },
  'governance-review': { icon: 'shield', tone: 'blue' },
  task: { icon: 'check', tone: 'blue' },
  bug: { icon: 'alert', tone: 'red' },
};

export const statusTone: Record<TicketStatus, Tone> = { incoming: 'gray', triaged: 'purple', 'in-progress': 'blue', 'awaiting-input': 'orange', done: 'green' };
export const statusLabel: Record<TicketStatus, string> = { incoming: 'Incoming', triaged: 'Triaged', 'in-progress': 'In Progress', 'awaiting-input': 'Awaiting Input', done: 'Done' };
export const priorityTone: Record<TicketPriority, Tone> = { Highest: 'red', High: 'orange', Medium: 'blue', Low: 'teal', Lowest: 'gray' };
export const typeLabel: Record<TicketType, string> = {
  'architecture-change-request': 'Architecture Change Request',
  'impact-analysis-task': 'Impact Analysis Task',
  'governance-review': 'Governance Review',
  task: 'Task',
  bug: 'Bug',
};
