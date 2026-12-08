import { useState } from 'react';
import { codingAgentService } from '@/services/codingAgentService';
import { Badge, Button, Card, CardHeader } from '@/components/ui';
import type { CodingAgentList as CodingAgentListData } from '@/types';
import { AddCodingAgentForm } from './AddCodingAgentForm';
import { CLIENT_LABEL } from './codingClients';
import styles from './Settings.module.css';

type CodingAgentListProps = { data: CodingAgentListData; onChanged: () => void };

/** The coding agents AAE knows (Claude, GitHub Copilot, Antigravity ...): switch them on or off, or add another. */
export function CodingAgentList({ data, onChanged }: CodingAgentListProps) {
  const [error, setError] = useState<string>();

  const handleToggle = async (id: string, enabled: boolean) => {
    setError(undefined);
    try {
      await codingAgentService.update(id, { enabled });
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not change the coding agent.');
    }
  };

  return (
    <Card>
      <CardHeader title="Coding agents" icon="rocket" subtitle="Agents that write code in a repository and work AAE tickets through the MCP server. They can be assigned tickets." />
      {data.agents.length === 0 ? (
        <p className={styles.muted}>No coding agents yet. Add one below.</p>
      ) : (
        <table className={styles.table} aria-label="Coding agents">
          <thead>
            <tr><th scope="col">Agent</th><th scope="col">Tool</th><th scope="col">Description</th><th scope="col">Status</th></tr>
          </thead>
          <tbody>
            {data.agents.map((a) => (
              <tr key={a.id}>
                <td><strong>{a.name}</strong></td>
                <td>{CLIENT_LABEL[a.client]}</td>
                <td>{a.description}</td>
                <td>
                  <Badge tone={a.enabled ? 'green' : 'gray'}>{a.enabled ? 'Enabled' : 'Disabled'}</Badge>{' '}
                  <Button size="sm" variant="ghost" aria-label={`${a.enabled ? 'Disable' : 'Enable'} ${a.name}`} onClick={() => void handleToggle(a.id, !a.enabled)}>{a.enabled ? 'Disable' : 'Enable'}</Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {error ? <p role="alert" className={styles.error}>{error}</p> : null}
      <AddCodingAgentForm clients={data.clients} onAdded={onChanged} />
    </Card>
  );
}
