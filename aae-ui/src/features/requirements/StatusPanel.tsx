import { useState } from 'react';
import { requirementsService } from '@/services/requirementsService';
import { useSession } from '@/app/SessionContext';
import { useCan } from '@/app/useCan';
import { Badge, Button } from '@/components/ui';
import type { Requirement, RequirementStatus } from '@/types';
import { formatDateTime } from '@/utils/format';
import { STATUSES, statusTone } from './tones';
import styles from './RequirementDetail.module.css';

/** Lifecycle status of a requirement (shown under Actions): change it (with a note), see its history, and the status the progress of its Task tickets points to. */
type StatusPanelProps = { projectId: string; requirement: Requirement; onChanged: () => void };

export function StatusPanel({ projectId, requirement, onChanged }: StatusPanelProps) {
  const { user } = useSession();
  const canWrite = useCan('requirements');
  const current = requirement.status ?? 'In Review';
  const [next, setNext] = useState<RequirementStatus>(current);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  const save = async (status: RequirementStatus) => {
    setBusy(true);
    setError(undefined);
    try {
      await requirementsService.setStatus(projectId, requirement.id, status, note, user.name);
      setNote('');
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not change the status.');
    } finally {
      setBusy(false);
    }
  };
  const history = [...(requirement.statusHistory ?? [])].reverse();
  const total = requirement.tasksTotal ?? 0;
  return (
    <div id="sec-status">
      <h3 className={styles.statusHeading}>Status</h3>
      <p className={styles.qNote}>Where this requirement stands. Changes are recorded with who made them and why.</p>
      <p>
        <Badge tone={statusTone[current]}>{current}</Badge>{' '}
        {total > 0 && <span>{requirement.tasksDone ?? 0} of {total} tasks done</span>}
        {requirement.statusUpdatedAt && <span className={styles.qNote}> · changed {formatDateTime(requirement.statusUpdatedAt)} by {requirement.statusUpdatedBy}</span>}
      </p>
      {requirement.suggestedStatus && (
        <p className={styles.stale} role="status">
          The progress of its tickets points to <strong>{requirement.suggestedStatus}</strong>.
          {canWrite && <Button size="sm" loading={busy} onClick={() => void save(requirement.suggestedStatus!)}>Mark as {requirement.suggestedStatus}</Button>}
        </p>
      )}
      {canWrite && (
        <div className={styles.formActions}>
          <label>
            <span className="sr-only">Status</span>
            <select aria-label="Status" value={next} onChange={(e) => setNext(e.target.value as RequirementStatus)}>
              {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
          <input aria-label="Note" placeholder="Note (optional)" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
          <Button size="sm" variant="primary" disabled={next === current} loading={busy} onClick={() => void save(next)}>Set status</Button>
        </div>
      )}
      {error && <p role="alert" className={styles.qNote}>{error}</p>}
      {history.length > 0 && (
        <ol aria-label="Status history" className={styles.qNote}>
          {history.map((h) => (
            <li key={`${h.at}-${h.status}`}>{h.previous} → <strong>{h.status}</strong> · {h.by} · {formatDateTime(h.at)}{h.note ? ` · ${h.note}` : ''}</li>
          ))}
        </ol>
      )}
    </div>
  );
}
