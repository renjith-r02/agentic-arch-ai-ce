import { Icon } from '@/components/icons/Icon';
import { Badge } from '@/components/ui';
import type { TicketPriority, TicketStatus, TicketType } from '@/types';
import { priorityTone, statusLabel, statusTone, typeIcon, typeLabel } from './ticketMeta';
import styles from './Tickets.module.css';

export function TypeLabel({ type }: { type: TicketType }) {
  return (
    <span className={styles.typeCell}>
      <Icon name={typeIcon[type].icon} size={15} /> {typeLabel[type]}
    </span>
  );
}
export const StatusBadge = ({ status }: { status: TicketStatus }) => <Badge tone={statusTone[status]}>{statusLabel[status]}</Badge>;
export const PriorityBadge = ({ priority }: { priority: TicketPriority }) => <Badge tone={priorityTone[priority]}>{priority}</Badge>;

/** Assignee as text, with a bot icon for agents. */
export function AssigneeLabel({ name, type }: { name: string | null; type: 'user' | 'agent' | null }) {
  if (!name) return <span className={styles.muted}>Unassigned</span>;
  return (
    <span className={styles.typeCell}>
      {type === 'agent' && <Icon name="bot" size={15} />} {name}
    </span>
  );
}
