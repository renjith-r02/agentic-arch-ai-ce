import { useState, type FormEvent } from 'react';
import { codingAgentService } from '@/services/codingAgentService';
import { Button } from '@/components/ui';
import type { CodingClient } from '@/types';
import { CLIENT_LABEL } from './codingClients';
import styles from './Settings.module.css';

type AddCodingAgentFormProps = { clients: CodingClient[]; onAdded: () => void };

/** Adds a coding agent: a name and the tool it is (which decides the files generated for it). */
export function AddCodingAgentForm({ clients, onAdded }: AddCodingAgentFormProps) {
  const [name, setName] = useState('');
  const [client, setClient] = useState<CodingClient>('other');
  const [description, setDescription] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    setError(undefined);
    try {
      await codingAgentService.add({ name: name.trim(), client, description: description.trim() });
      setName('');
      setDescription('');
      onAdded();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add the coding agent.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <form className={styles.formRow} onSubmit={(e) => void handleSubmit(e)} aria-label="Add a coding agent">
      <label>
        Name
        <input value={name} maxLength={80} required placeholder="e.g. Cursor" onChange={(e) => setName(e.target.value)} />
      </label>
      <label>
        Tool
        <select value={client} onChange={(e) => setClient(e.target.value as CodingClient)}>
          {clients.map((c) => <option key={c} value={c}>{CLIENT_LABEL[c]}</option>)}
        </select>
      </label>
      <label>
        Description
        <input value={description} maxLength={1000} placeholder="optional" onChange={(e) => setDescription(e.target.value)} />
      </label>
      <Button type="submit" size="sm" variant="primary" leftIcon="plus" loading={isSaving} disabled={!name.trim()}>Add coding agent</Button>
      {error ? <p role="alert" className={styles.error}>{error}</p> : null}
    </form>
  );
}
