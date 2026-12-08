import { useState, type FormEvent } from 'react';
import { codingAgentService, type SetupRequest } from '@/services/codingAgentService';
import { repositoryService } from '@/services/repositoryService';
import { useAsync } from '@/hooks/useAsync';
import { Button, Card, CardHeader } from '@/components/ui';
import type { AgentSetup, CodingClient } from '@/types';
import { CLIENT_LABEL } from './codingClients';
import { CopyableFile } from './CopyableFile';
import styles from './Settings.module.css';

type AgentSetupFilesProps = { projectId: string; clients: CodingClient[] };

/** Generates the files a developer copies into a repository (CLAUDE.md or similar, and the MCP configuration) for this project. */
export function AgentSetupFiles({ projectId, clients }: AgentSetupFilesProps) {
  const repositories = useAsync(() => repositoryService.list(projectId), [projectId]);
  const [client, setClient] = useState<CodingClient>('claude');
  const [repositoryId, setRepositoryId] = useState('');
  const [transport, setTransport] = useState<SetupRequest['transport']>('http');
  const [mcpUrl, setMcpUrl] = useState('');
  const [mcpDir, setMcpDir] = useState('');
  const [setup, setSetup] = useState<AgentSetup>();
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string>();

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    setIsBusy(true);
    setError(undefined);
    try {
      setSetup(await codingAgentService.setup(projectId, { client, transport, repositoryId: repositoryId || undefined, mcpUrl: mcpUrl.trim() || undefined, mcpDir: mcpDir.trim() || undefined }));
    } catch (err) {
      setSetup(undefined);
      setError(err instanceof Error ? err.message : 'Could not generate the files.');
    } finally {
      setIsBusy(false);
    }
  };

  return (
    <Card>
      <CardHeader title="Set up a repository" icon="file" subtitle="Generate the files to copy into the repository so the coding agent connects to the AAE MCP server and works this project." />
      <form className={styles.formRow} onSubmit={(e) => void handleGenerate(e)} aria-label="Generate setup files">
        <label>
          Coding tool
          <select value={client} onChange={(e) => setClient(e.target.value as CodingClient)}>{clients.map((c) => <option key={c} value={c}>{CLIENT_LABEL[c]}</option>)}</select>
        </label>
        <label>
          Repository
          <select value={repositoryId} onChange={(e) => setRepositoryId(e.target.value)}>
            <option value="">Whole project</option>
            {(repositories.data ?? []).map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </label>
        <label>
          MCP server
          <select value={transport} onChange={(e) => setTransport(e.target.value as SetupRequest['transport'])}>
            <option value="http">AAE server started with aae start (HTTP)</option>
            <option value="stdio">Started by the tool (stdio, source checkout, AAE stopped)</option>
          </select>
        </label>
        {transport === 'http' ? (
          <label>URL<input value={mcpUrl} placeholder="http://127.0.0.1:8100/mcp" onChange={(e) => setMcpUrl(e.target.value)} /></label>
        ) : (
          <label>aae-mcp directory<input value={mcpDir} placeholder="this installation's" onChange={(e) => setMcpDir(e.target.value)} /></label>
        )}
        <Button type="submit" size="sm" variant="primary" leftIcon="sparkles" loading={isBusy}>Generate files</Button>
      </form>
      {error ? <p role="alert" className={styles.error}>{error}</p> : null}
      {setup ? (
        <>
          <p className={styles.muted} style={{ marginTop: 12 }}>For {setup.agent}. {setup.notes.join(' ')}</p>
          {setup.files.map((f) => <CopyableFile key={f.path} path={f.path} description={f.description} content={f.content} />)}
        </>
      ) : null}
    </Card>
  );
}
