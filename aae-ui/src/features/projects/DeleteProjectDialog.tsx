import { useEffect, useState } from 'react';
import { projectService } from '@/services/projectService';
import { useAsync } from '@/hooks/useAsync';
import { Icon } from '@/components/icons/Icon';
import { Button, Spinner } from '@/components/ui';
import type { Project } from '@/types';
import styles from './DeleteProjectDialog.module.css';

const LABELS: Array<[string, string]> = [
  ['requirements', 'requirements'],
  ['analysisRuns', 'analysis runs'],
  ['tickets', 'tickets (with comments, links and audit trail)'],
  ['implementationBriefs', 'implementation briefs'],
  ['architectureViews', 'combined architecture views'],
  ['repositories', 'repositories (registrations, code graph and code index)'],
  ['accessGrants', 'access grants'],
];
/** Confirmation before deleting a project: shows what will be removed and requires typing the project's name. */
export function DeleteProjectDialog({ project, onClose, onDeleted }: { project: Project; onClose: () => void; onDeleted: (name: string) => void }) {
  const preview = useAsync(() => projectService.deletionPreview(project.id), [project.id]);
  const [typed, setTyped] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !busy && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose, busy]);

  const p = preview.data;
  const matches = typed.trim().toLowerCase() === project.name.toLowerCase();
  const running = (p?.runningJobs.length ?? 0) > 0;

  const remove = async () => {
    setBusy(true);
    setError(undefined);
    try {
      await projectService.remove(project.id, typed.trim());
      onDeleted(project.name);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The project could not be deleted.');
      setBusy(false);
    }
  };

  return (
    <div role="presentation" className={styles.backdrop} onMouseDown={(e) => e.target === e.currentTarget && !busy && onClose()}>
      <div role="alertdialog" aria-modal="true" aria-labelledby="delete-project-title" aria-describedby="delete-project-body" className={styles.dialog}>
        <h2 id="delete-project-title" className={styles.title}><Icon name="alert" size={20} /> Delete “{project.name}”?</h2>
        <div id="delete-project-body" className={styles.body}>
          <p>This <strong>permanently deletes the project and everything linked to it</strong>. It cannot be undone.</p>
          {preview.error && <p className={styles.error} role="alert">{preview.error.message}</p>}
          {!p && !preview.error && <Spinner label="Checking what will be deleted" />}
          {p && (
            <>
              <ul className={styles.list} aria-label="Data that will be deleted">
                {LABELS.map(([key, label]) => <li key={key}><strong>{(p.counts as Record<string, number | null>)[key] ?? 0}</strong> {label}</li>)}
                <li><strong>{p.counts.codeChunks ?? '?'}</strong> code chunks in Qdrant and <strong>{p.counts.graphNodes.toLocaleString()}</strong> graph nodes in FalkorDB</li>
              </ul>
              <p className={styles.note}>
                Your own repository folders are <strong>not</strong> deleted; only the <code>.aae-repo.config</code> file AAE added to them is removed
                {p.repositories.length > 0 && <> ({p.repositories.map((r) => r.name).join(', ')})</>}.
                {p.clonedFiles && <> Repositories AAE cloned for this project and its generated docs are deleted.</>}
              </p>
              {running && <p className={styles.error} role="alert">{p.runningJobs.length} job(s) are still running for this project. Wait for them to finish before deleting.</p>}
            </>
          )}
          <label className={styles.confirm}>
            Type <strong>{project.name}</strong> to confirm
            <input value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" spellCheck={false} aria-label="Type the project name to confirm" />
          </label>
          {error && <p className={styles.error} role="alert">{error}</p>}
        </div>
        <div className={styles.actions}>
          <Button onClick={onClose} disabled={busy}>Cancel</Button>
          <Button variant="primary" className={styles.danger} loading={busy} disabled={!matches || !p || running} onClick={() => void remove()}>Delete project permanently</Button>
        </div>
      </div>
    </div>
  );
}
