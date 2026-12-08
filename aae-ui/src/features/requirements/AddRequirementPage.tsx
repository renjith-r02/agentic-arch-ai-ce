import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { requirementsService } from '@/services/requirementsService';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useJobPolling } from '@/hooks/useJobPolling';
import { useSession } from '@/app/SessionContext';
import { Icon } from '@/components/icons/Icon';
import { Button, Card, Checkbox, ErrorState, PageHeader } from '@/components/ui';
import type { ImpactAnalysis } from '@/types';
import { ChangePlanPanel } from './ChangePlanPanel';
import { ImpactPanel } from './ImpactPanel';
import styles from './Analyze.module.css';

export default function AddRequirementPage() {
  useDocumentTitle('Add requirement');
  const navigate = useNavigate();
  const { currentProject, projectsError, refreshProjects } = useSession();
  const [externalId, setExternalId] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [stakeholder, setStakeholder] = useState('');
  const [analyzeImpact, setAnalyzeImpact] = useState(true);
  const [mode, setMode] = useState<'add' | 'analyze'>('add');
  const [copied, setCopied] = useState(false);
  const [impact, setImpact] = useState<ImpactAnalysis | null>();
  const [submitting, setSubmitting] = useState(false);
  const { job, error, setError, track, reset, running: jobRunning } = useJobPolling();
  const running = submitting || jobRunning;

  // When the job finishes, show the impact on the existing code.
  const ref = job?.status === 'succeeded' && mode === 'add' ? job.requirementRef : null;
  const projectId = currentProject?.id;
  useEffect(() => {
    if (!ref || !projectId || !analyzeImpact) return;
    void requirementsService.getImpact(projectId, ref).then(setImpact).catch(() => setImpact(null));
  }, [ref, projectId, analyzeImpact]);

  if (!currentProject) return <ErrorState message={projectsError ?? 'Select a project first.'} onRetry={() => void refreshProjects()} />;

  const submit = async (e?: FormEvent, as: 'add' | 'analyze' = 'add') => {
    e?.preventDefault();
    if (!title.trim()) return;
    setMode(as);
    setCopied(false);
    reset();
    setImpact(undefined);
    setSubmitting(true);
    try {
      const body = { externalId: externalId.trim() || undefined, title: title.trim(), description: description.trim() || undefined, stakeholder: stakeholder.trim() || undefined };
      track(as === 'analyze' ? await requirementsService.analyzeOnly(currentProject.id, body) : await requirementsService.addRequirement(currentProject.id, { ...body, analyzeImpact }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add the requirement.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Add requirement"
        description={`Add a single requirement to the ${currentProject.name} backlog (analysed on its own, receives system IDs, backlog re-prioritised, human priority changes kept) — or use “Just analyze” to see the detailed changes needed to implement it without adding it.`}
        actions={
          <Link to="/requirements">
            <Button leftIcon="arrowLeft">Back to backlog</Button>
          </Link>
        }
      />

      <Card>
        <form className={styles.form} onSubmit={(e) => void submit(e, 'add')}>
          <label className={styles.field}>
            <span>External ID (optional)</span>
            <input value={externalId} onChange={(e) => setExternalId(e.target.value)} maxLength={80} placeholder="Your own reference, e.g. JIRA-123 or M7" disabled={running} aria-describedby="ext-hint" />
          </label>
          <p id="ext-hint" className={styles.hint}>
            The system always assigns its own internal ID (REQ-AAE-01…). Your external ID (e.g. JIRA-123) is kept for traceability and can be used to look the requirement up. It must be unique in this project.
          </p>
          <label className={styles.field}>
            <span>Title *</span>
            <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required disabled={running} placeholder="Short name of the requirement" />
          </label>
          <label className={styles.field}>
            <span>Description</span>
            <textarea rows={8} value={description} onChange={(e) => setDescription(e.target.value)} disabled={running} placeholder="What is needed and why; acceptance conditions, constraints, release hints…" />
          </label>
          <label className={styles.field}>
            <span>Stakeholder (optional)</span>
            <input value={stakeholder} onChange={(e) => setStakeholder(e.target.value)} maxLength={120} disabled={running} />
          </label>
          <Checkbox
            label="Analyze impact on existing code"
            description="Searches the project's code index (Qdrant) and code graph (FalkorDB) for the components this requirement affects. Needs a scanned repository."
            checked={analyzeImpact}
            onChange={(e) => setAnalyzeImpact(e.target.checked)}
            disabled={running}
          />
          <div className={styles.row}>
            <Button variant="primary" size="lg" leftIcon="sparkles" type="submit" disabled={running || !title.trim()}>
              {running && mode === 'add' ? 'Analysing…' : 'Add and analyse'}
            </Button>
            <Button size="lg" leftIcon="search" disabled={running || !title.trim()} onClick={() => void submit(undefined, 'analyze')}
              title="Describe the changes needed to implement this requirement, using the indexed requirements, code and graph. Nothing is added to the backlog.">
              {running && mode === 'analyze' ? 'Analysing…' : 'Just analyze'}
            </Button>
          </div>
        </form>
      </Card>

      {error && (
        <p role="alert" className={styles.error}>
          <Icon name="alert" size={18} /> {error}
        </p>
      )}

      {job && (
        <Card className={styles.progressCard}>
          <h2 className={styles.progressTitle} aria-live="polite">
            {job.status === 'succeeded' ? <Icon name="checkCircle" size={18} /> : null} {job.status}
          </h2>
          <ol className={styles.log} aria-label="Progress">
            {job.progress.map((l, i) => (
              <li key={i}>{l}</li>
            ))}
            {job.progress.length === 0 && <li>Starting…</li>}
          </ol>
          {job.status === 'succeeded' && mode === 'add' && (
            <Button variant="primary" rightIcon="arrowRight" onClick={() => navigate('/requirements')}>
              View backlog
            </Button>
          )}
        </Card>
      )}

      {job?.status === 'succeeded' && mode === 'analyze' && job.result?.plan && (
        <Card className={styles.progressCard}>
          <h2 className={styles.progressTitle}>
            <Icon name="file" size={18} /> Change plan <span className={styles.hint}>· not added to the backlog</span>
          </h2>
          <div className={styles.row} style={{ marginBottom: 12 }}>
            <Button variant="primary" leftIcon="plus" onClick={() => void submit(undefined, 'add')} disabled={running}>
              Add to backlog
            </Button>
            <Button
              leftIcon="download"
              onClick={() => {
                const url = URL.createObjectURL(new Blob([job.result!.markdown], { type: 'text/markdown' }));
                const a = document.createElement('a');
                a.href = url;
                a.download = `change-plan-${(externalId.trim() || title.trim()).replace(/[^\w.-]+/g, '-').toLowerCase()}.md`;
                a.click();
                URL.revokeObjectURL(url);
              }}
            >
              Download Markdown
            </Button>
            <Button leftIcon="file" onClick={() => void navigator.clipboard.writeText(job.result!.markdown).then(() => setCopied(true))}>
              {copied ? 'Copied' : 'Copy Markdown'}
            </Button>
          </div>
          <ChangePlanPanel plan={job.result.plan} />
        </Card>
      )}

      {job?.status === 'succeeded' && mode === 'add' && analyzeImpact && (
        <Card className={styles.progressCard}>
          <h2 className={styles.progressTitle}>
            <Icon name="target" size={18} /> Impact on existing code
          </h2>
          {impact === undefined ? <p className={styles.hint}>Loading the impact analysis…</p> : impact ? <ImpactPanel impact={impact} /> : <p className={styles.hint}>No impact analysis was produced.</p>}
        </Card>
      )}
    </>
  );
}
