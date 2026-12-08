import { useState } from 'react';
import { codingAgentService } from '@/services/codingAgentService';
import { useAsync } from '@/hooks/useAsync';
import { Button, Card, CardHeader } from '@/components/ui';
import { CLIENT_LABEL } from './codingClients';
import styles from './Settings.module.css';

type ProjectAgentsProps = { projectId: string; projectName: string; updatedBy: string; refreshKey: number; onChanged: () => void };

/** The coding agents one project supports. Until it chooses, every enabled coding agent counts. */
export function ProjectAgents({ projectId, projectName, updatedBy, refreshKey, onChanged }: ProjectAgentsProps) {
  const overview = useAsync(() => codingAgentService.forProject(projectId), [projectId, refreshKey]);
  const [draft, setDraft] = useState<string[]>();
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();
  const data = overview.data;
  const chosen = draft ?? data?.agents.filter((a) => a.supported).map((a) => a.id) ?? [];

  const handleToggle = (id: string) => setDraft(chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id]);
  const handleSave = async (ids: string[] | null) => {
    setIsSaving(true);
    setError(undefined);
    try {
      await codingAgentService.setForProject(projectId, ids, updatedBy);
      setDraft(undefined);
      overview.reload();
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the choice.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader title={`Supported by ${projectName}`} icon="check" subtitle={data?.configured ? 'This project chose its coding agents.' : 'This project has not chosen: every enabled coding agent is supported.'} />
      {overview.error ? <p role="alert" className={styles.error}>{overview.error.message}</p> : null}
      {data ? null : <p className={styles.muted}>{overview.error ? '' : 'Loading…'}</p>}
      {data && data.agents.length === 0 ? <p className={styles.muted}>Add a coding agent first.</p> : null}
      {data ? (
        <ul className={styles.checks} aria-label="Supported coding agents">
          {data.agents.map((a) => (
            <li key={a.id}>
              <label>
                <input type="checkbox" checked={chosen.includes(a.id)} disabled={!a.enabled} onChange={() => handleToggle(a.id)} /> {a.name}{' '}
                <span className={styles.muted}>({CLIENT_LABEL[a.client]}{a.enabled ? '' : ', disabled'})</span>
              </label>
            </li>
          ))}
        </ul>
      ) : null}
      <div className={styles.row}>
        <Button size="sm" variant="primary" loading={isSaving} disabled={!draft} onClick={() => void handleSave(chosen)}>Save choice</Button>
        <Button size="sm" variant="ghost" disabled={isSaving || !data?.configured} onClick={() => void handleSave(null)}>Support every enabled agent</Button>
      </div>
      {error ? <p role="alert" className={styles.error}>{error}</p> : null}
    </Card>
  );
}
