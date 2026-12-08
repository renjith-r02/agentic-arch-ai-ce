import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { requirementsService } from '@/services/requirementsService';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useJobPolling } from '@/hooks/useJobPolling';
import { useSession } from '@/app/SessionContext';
import { Icon } from '@/components/icons/Icon';
import { Button, Card, ErrorState, PageHeader } from '@/components/ui';
import type { AnalysisRequest } from '@/types';
import styles from './Analyze.module.css';

const SAMPLE = `Online ordering
Customers must be able to browse the catalogue, place an order and pay online by card. Orders over 500 EUR need manager approval.

Order status notifications
Customers should be told by email or SMS whenever the state of their order changes.`;

/** .json arrays are sent as an explicit requirement list; everything else is analysed as one document. */
function toRequest(fileName: string, text: string, name: string): AnalysisRequest {
  const base = { name: name.trim() || undefined };
  if (fileName.toLowerCase().endsWith('.json')) {
    try {
      const data: unknown = JSON.parse(text);
      const arr = Array.isArray(data) ? data : (data as { requirements?: unknown }).requirements;
      if (Array.isArray(arr)) {
        const requirements = arr.map((r, i) =>
          typeof r === 'string'
            ? { id: `BR-${String(i + 1).padStart(3, '0')}`, title: r.slice(0, 80), description: r }
            : { id: String(r.id ?? `BR-${String(i + 1).padStart(3, '0')}`), title: String(r.title ?? r.description ?? '').slice(0, 80), description: r.description, stakeholder: r.stakeholder },
        );
        return { ...base, mode: 'list', requirements };
      }
    } catch {
      /* not JSON after all — treat as text */
    }
  }
  return { ...base, mode: 'document', text };
}

export default function AnalyzeRequirementsPage() {
  useDocumentTitle('Analyze requirements');
  const navigate = useNavigate();
  const { currentProject, projectsError, refreshProjects } = useSession();
  const [text, setText] = useState('');
  const [fileName, setFileName] = useState('');
  const [name, setName] = useState('');
  const { job, error, setError, track, reset, running: jobRunning } = useJobPolling();
  const [submitting, setSubmitting] = useState(false);
  const running = submitting || jobRunning;

  const submit = async () => {
    if (!currentProject) return;
    reset();
    setSubmitting(true);
    try {
      track(await requirementsService.startAnalysis(currentProject.id, toRequest(fileName, text, name)));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not start the analysis.');
    } finally {
      setSubmitting(false);
    }
  };

  const onFile = async (file: File | undefined) => {
    if (!file) return;
    setFileName(file.name);
    setText(await file.text());
  };

  if (!currentProject) return <ErrorState message={projectsError ?? 'Select a project first.'} onRetry={() => void refreshProjects()} />;

  return (
    <>
      <PageHeader
        title="Analyze requirements"
        description={`Paste or upload a requirements document for ${currentProject.name}. The agent extracts each requirement, breaks it into coding-ready tasks, scores impact and effort, and ranks the backlog.`}
        actions={
          <Link to="/requirements">
            <Button leftIcon="arrowLeft">Back to backlog</Button>
          </Link>
        }
      />

      <Card>
        <div className={styles.form}>
          <label className={styles.field}>
            <span>Requirements document</span>
            <textarea
              rows={14}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Paste a BRD / PRD / list of requirements…"
              disabled={running}
              aria-describedby="analyze-hint"
            />
          </label>
          <p id="analyze-hint" className={styles.hint}>
            Plain text or Markdown is read as one whole document. A .json file with an array of requirements is analysed as an explicit list.
          </p>
          <div className={styles.row}>
            <label className={styles.file}>
              <Icon name="upload" size={16} /> Upload file (.txt, .md, .json)
              <input type="file" accept=".txt,.md,.markdown,.json,text/plain,text/markdown,application/json" onChange={(e) => void onFile(e.target.files?.[0])} disabled={running} />
            </label>
            {fileName && <span className={styles.hint}>{fileName}</span>}
            <button type="button" className={styles.linkBtn} onClick={() => { setText(SAMPLE); setFileName(''); }} disabled={running}>
              Use sample
            </button>
            <label className={styles.field + ' ' + styles.name}>
              <span>Run name (optional)</span>
              <input type="text" value={name} onChange={(e) => setName(e.target.value)} disabled={running} placeholder="e.g. Release 1 scope" />
            </label>
            <Button variant="primary" size="lg" leftIcon="sparkles" onClick={() => void submit()} disabled={running || !text.trim()}>
              {running ? 'Analysing…' : 'Run analysis'}
            </Button>
          </div>
        </div>
      </Card>

      {error && (
        <p role="alert" className={styles.error}>
          <Icon name="alert" size={18} /> {error}
        </p>
      )}

      {job && (
        <Card className={styles.progressCard}>
          <h2 className={styles.progressTitle} aria-live="polite">
            {job.status === 'succeeded' ? <Icon name="checkCircle" size={18} /> : null} Analysis {job.status}
          </h2>
          <ol className={styles.log} aria-label="Progress">
            {job.progress.map((l, i) => (
              <li key={i}>{l}</li>
            ))}
            {job.progress.length === 0 && <li>Starting…</li>}
          </ol>
          {job.status === 'succeeded' && (
            <Button variant="primary" rightIcon="arrowRight" onClick={() => navigate('/requirements')}>
              View prioritised backlog
            </Button>
          )}
        </Card>
      )}
    </>
  );
}
