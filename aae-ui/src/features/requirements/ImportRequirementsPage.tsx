import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useCan } from '@/app/useCan';
import { useSession } from '@/app/SessionContext';
import { Icon } from '@/components/icons/Icon';
import { Button, Card, ErrorState, PageHeader } from '@/components/ui';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useJobPolling } from '@/hooks/useJobPolling';
import { requirementsService } from '@/services/requirementsService';
import type { ImportFormat } from '@/types';
import styles from './Analyze.module.css';

const FORMATS: Array<{ value: ImportFormat; label: string; hint: string }> = [
  { value: 'lines', label: 'List, one per line', hint: 'Each line becomes one requirement. No AI is used.' },
  { value: 'document', label: 'Document (uses AI)', hint: 'Free text such as a specification. The AI model splits it into requirements with one call.' },
  { value: 'json', label: 'JSON', hint: 'A list of objects with id, title, description, module and acceptance_criteria; only a title or description is needed. No AI is used.' },
  { value: 'csv', label: 'CSV', hint: 'A header row with a title or description column, and optionally id, stakeholder, module and acceptance criteria. No AI is used.' },
];
const BY_EXTENSION: Record<string, ImportFormat> = { json: 'json', csv: 'csv', md: 'document', markdown: 'document', txt: 'document' };

/** Imports requirements that are already implemented: they join the backlog as Implemented, without being analysed. */
export default function ImportRequirementsPage() {
  useDocumentTitle('Import existing requirements');
  const navigate = useNavigate();
  const { currentProject, projectsError, refreshProjects, user } = useSession();
  const canWrite = useCan('requirements');
  const [text, setText] = useState('');
  const [fileName, setFileName] = useState('');
  const [format, setFormat] = useState<ImportFormat>('lines');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { job, error, setError, track, reset, running } = useJobPolling();
  const isBusy = isSubmitting || running;

  const handleFile = async (file: File | undefined) => {
    if (!file) return;
    setFileName(file.name);
    setFormat(BY_EXTENSION[file.name.split('.').pop()?.toLowerCase() ?? ''] ?? 'document');
    setText(await file.text());
  };

  const handleImport = async () => {
    if (!currentProject) return;
    reset();
    setIsSubmitting(true);
    try {
      track(await requirementsService.importRequirements(currentProject.id, { text, format, by: user.name }));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not start the import.');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!currentProject) return <ErrorState message={projectsError ?? 'Select a project first.'} onRetry={() => void refreshProjects()} />;

  return (
    <>
      <PageHeader
        title="Import existing requirements"
        description={`Add requirements that are already implemented in ${currentProject.name}. They are marked as Implemented and are not analysed: no tasks, tickets or scores.`}
        actions={<Link to="/requirements"><Button leftIcon="arrowLeft">Back to backlog</Button></Link>}
      />

      <Card>
        <div className={styles.form}>
          <label className={styles.field}>
            <span>Implemented requirements</span>
            <textarea rows={14} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste the requirements, or upload a file…" disabled={isBusy} aria-describedby="import-hint" />
          </label>
          <p id="import-hint" className={styles.hint}>
            {FORMATS.find((f) => f.value === format)?.hint} Requirements the backlog already has are skipped.
          </p>
          <div className={styles.row}>
            <label className={styles.file}>
              <Icon name="upload" size={16} /> Upload file (.json, .csv, .md, .txt)
              <input type="file" accept=".json,.csv,.md,.markdown,.txt" onChange={(e) => void handleFile(e.target.files?.[0])} disabled={isBusy} />
            </label>
            {fileName ? <span className={styles.hint}>{fileName}</span> : null}
            <label className={`${styles.field} ${styles.name}`}>
              <span>Format</span>
              <select value={format} onChange={(e) => setFormat(e.target.value as ImportFormat)} disabled={isBusy}>
                {FORMATS.map((f) => <option key={f.value} value={f.value}>{f.label}</option>)}
              </select>
            </label>
            <Button variant="primary" size="lg" leftIcon="upload" onClick={() => void handleImport()} disabled={isBusy || !canWrite || !text.trim()}>
              {isBusy ? 'Importing…' : 'Import as implemented'}
            </Button>
          </div>
        </div>
      </Card>

      {error ? <p role="alert" className={styles.error}><Icon name="alert" size={18} /> {error}</p> : null}

      {job ? (
        <Card className={styles.progressCard}>
          <h2 className={styles.progressTitle} aria-live="polite">{job.status === 'succeeded' ? <Icon name="checkCircle" size={18} /> : null} Import {job.status}</h2>
          <ol className={styles.log} aria-label="Progress">
            {job.progress.length > 0 ? job.progress.map((line) => <li key={line}>{line}</li>) : <li>Starting…</li>}
          </ol>
          {job.status === 'succeeded' ? <Button variant="primary" rightIcon="arrowRight" onClick={() => navigate('/requirements')}>View backlog</Button> : null}
        </Card>
      ) : null}
    </>
  );
}
