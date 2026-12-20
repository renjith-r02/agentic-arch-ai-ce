import { Link } from 'react-router-dom';
import { StatusBadge } from '@/features/tickets/TicketBits';
import type { Ticket } from '@/types';
import styles from './TasksSection.module.css';

type QualityTasksProps = { tickets: Ticket[]; isLoading: boolean };

/** The work of automating the test cases: one Task ticket per test level, created together with the cases. */
export function QualityTasks({ tickets, isLoading }: QualityTasksProps) {
  if (tickets.length === 0) return <p className={styles.empty}>{isLoading ? 'Loading…' : 'No quality-engineering tasks yet. They are created with the test cases.'}</p>;
  return (
    <table className={styles.table} aria-label="Quality engineering tasks">
      <thead>
        <tr><th scope="col">Ticket</th><th scope="col">Task</th><th scope="col">Status</th></tr>
      </thead>
      <tbody>
        {tickets.map((t) => (
          <tr key={t.key}>
            <td className={styles.id}><Link to={`/tickets/${encodeURIComponent(t.key)}`}>{t.key}</Link></td>
            <td><strong>{t.title}</strong></td>
            <td><StatusBadge status={t.status} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
