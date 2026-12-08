import { Link } from 'react-router-dom';
import { requirementsService } from '@/services/requirementsService';
import { useAsync } from '@/hooks/useAsync';
import { useJobRunner } from '@/hooks/useJobRunner';
import { Button } from '@/components/ui';
import { StatusBadge } from '@/features/tickets/TicketBits';
import styles from './TasksSection.module.css';

type QualityTasksProps = { projectId: string; reqRef: string; hasTasks: boolean };

/** Testing work of a requirement as Task tickets, planned from the architect inputs and the implementation tasks. */
export function QualityTasks({ projectId, reqRef, hasTasks }: QualityTasksProps) {
  const tickets = useAsync(() => requirementsService.qualityTasks(projectId, reqRef), [projectId, reqRef]);
  const creation = useJobRunner('Creating the quality-engineering tasks failed.');
  const list = tickets.data ?? [];

  const handleCreate = async () => {
    if (await creation.run(() => requirementsService.createQualityTasks(projectId, reqRef))) tickets.reload();
  };

  return (
    <>
      <div className={styles.actions}>
        <Button size="sm" variant="primary" leftIcon="sparkles" onClick={() => void handleCreate()} loading={creation.isBusy} disabled={!hasTasks}>
          Create QE tasks from the architect inputs and tasks
        </Button>
        {hasTasks ? null : <span className={styles.empty}>Create the implementation tasks first.</span>}
      </div>
      {creation.error ? <p role="alert" className={styles.empty}>{creation.error}</p> : null}
      {creation.isBusy && creation.log.length > 0 ? <ol className={styles.empty} aria-label="QE task progress">{creation.log.slice(-3).map((line) => <li key={line}>{line}</li>)}</ol> : null}
      {list.length === 0 ? (
        <p className={styles.empty}>{tickets.loading ? 'Loading…' : 'No quality-engineering tasks yet.'}</p>
      ) : (
        <table className={styles.table} aria-label="Quality engineering tasks">
          <thead>
            <tr><th scope="col">Ticket</th><th scope="col">Task</th><th scope="col">Status</th></tr>
          </thead>
          <tbody>
            {list.map((t) => (
              <tr key={t.key}>
                <td className={styles.id}><Link to={`/tickets/${encodeURIComponent(t.key)}`}>{t.key}</Link></td>
                <td><strong>{t.title}</strong></td>
                <td><StatusBadge status={t.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
