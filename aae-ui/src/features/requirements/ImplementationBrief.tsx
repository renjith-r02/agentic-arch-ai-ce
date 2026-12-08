import { useState } from 'react';
import { requirementsService } from '@/services/requirementsService';
import { useAsync } from '@/hooks/useAsync';
import { useSession } from '@/app/SessionContext';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, CardHeader } from '@/components/ui';
import { formatDateTime } from '@/utils/format';
import arch from './Architecture.module.css';
import styles from './Diagrams.module.css';

function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

/** The saved implementation brief of a requirement: everything generated for it, ready to hand to an LLM for code generation. */
export function ImplementationBrief({ projectId, reqRef, label, refreshKey }: { projectId: string; reqRef: string; label: string; refreshKey?: string }) {
  const { user } = useSession();
  const [version, setVersion] = useState<number>();
  const brief = useAsync(() => requirementsService.getBrief(projectId, reqRef, version), [projectId, reqRef, version, refreshKey]);
  const versions = useAsync(() => requirementsService.briefVersions(projectId, reqRef), [projectId, reqRef, refreshKey]);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string>();
  const [error, setError] = useState<string>();
  const [copied, setCopied] = useState<'prompt' | 'markdown' | null>(null);

  const b = brief.data;
  const save = async () => {
    setBusy(true);
    setError(undefined);
    setNote(undefined);
    try {
      const saved = await requirementsService.saveBrief(projectId, reqRef, user.name);
      setNote(saved.created ? `Saved as version ${saved.version}.` : `Nothing changed since version ${saved.version}.`);
      setVersion(undefined);
      brief.reload();
      versions.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the brief.');
    } finally {
      setBusy(false);
    }
  };
  const copy = (what: 'prompt' | 'markdown') => {
    if (b) void navigator.clipboard.writeText(b[what]).then(() => setCopied(what));
  };
  const fileBase = `implementation-brief-${label.toLowerCase().replace(/[^\w.-]+/g, '-')}${b ? `-v${b.version}` : ''}`;

  return (
    <section id="sec-brief" className={arch.sub}>
      <CardHeader
        level={3}
        title="Implementation brief"
        icon="rocket"
        subtitle="Everything generated for this requirement, saved against the project and ready to give to an LLM for code generation."
        actions={<Button size="sm" variant="primary" leftIcon="save" onClick={() => void save()} loading={busy}>Save new version</Button>}
      />
      {error && <p role="alert" className={styles.renderError}>{error}</p>}
      {note && <p role="status" className={styles.muted}>{note}</p>}
      {brief.loading && !b && <p className={styles.muted}>Loading…</p>}
      {!brief.loading && !b && <p className={styles.muted}>No brief saved yet. One is saved automatically after the requirement is analyzed (Change plan → Analyze); you can also save it here once it has been analyzed.</p>}
      {b && (
        <>
          <div className={styles.itemHead}>
            <Badge tone={b.stale ? 'orange' : 'green'}>{b.stale ? 'out of date' : 'up to date'}</Badge>
            {versions.data && versions.data.length > 1 ? (
              <label className={styles.muted}>
                Version{' '}
                <select value={b.version} onChange={(e) => setVersion(Number(e.target.value))} aria-label="Brief version">
                  {versions.data.map((v) => <option key={v.version} value={v.version}>v{v.version} · {formatDateTime(v.createdAt)}</option>)}
                </select>
              </label>
            ) : (
              <span className={styles.muted}>v{b.version}</span>
            )}
            <span className={styles.muted}>saved {formatDateTime(b.createdAt)} by {b.createdBy}</span>
          </div>
          {b.stale && (
            <p className={styles.stale} role="status">
              <Icon name="alert" size={16} /> {b.staleReasons.join(' ')} Save a new version to include the latest changes.
            </p>
          )}
          <div className={styles.toolbar}>
            <Button size="sm" leftIcon="sparkles" onClick={() => copy('prompt')}>{copied === 'prompt' ? 'Copied' : 'Copy for LLM (prompt + brief)'}</Button>
            <Button size="sm" onClick={() => copy('markdown')}>{copied === 'markdown' ? 'Copied' : 'Copy Markdown'}</Button>
            <Button size="sm" leftIcon="download" onClick={() => download(`${fileBase}.md`, b.markdown, 'text/markdown')}>Markdown</Button>
            <Button size="sm" leftIcon="download" onClick={() => download(`${fileBase}.json`, JSON.stringify(b.content, null, 2), 'application/json')}>JSON</Button>
          </div>
          <details>
            <summary>Preview the brief</summary>
            <pre className={styles.source} style={{ maxHeight: 420 }}>{b.markdown}</pre>
          </details>
        </>
      )}
    </section>
  );
}
