import { useState } from 'react';
import { requirementsService } from '@/services/requirementsService';
import { useAsync } from '@/hooks/useAsync';
import { useJobRunner } from '@/hooks/useJobRunner';
import { Button, CardHeader } from '@/components/ui';
import { formatDateTime } from '@/utils/format';
import { ChangePlanPanel } from './ChangePlanPanel';
import arch from './Architecture.module.css';
import styles from './RequirementDetail.module.css';

type ChangePlanSectionProps = { projectId: string; reqRef: string; refreshKey: number; onChanged: () => void };

function downloadMarkdown(fileName: string, markdown: string) {
  const url = URL.createObjectURL(new Blob([markdown], { type: 'text/markdown' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}

/** Step 2 of the Architecture section: the change plan, written with the architect inputs. Analyzing also refreshes the diagrams and the brief. */
export function ChangePlanSection({ projectId, reqRef, refreshKey, onChanged }: ChangePlanSectionProps) {
  const plan = useAsync(() => requirementsService.getPlan(projectId, reqRef), [projectId, reqRef, refreshKey]);
  const analysis = useJobRunner('The analysis failed.');
  const [deleteError, setDeleteError] = useState<string>();
  const [isCopied, setIsCopied] = useState(false);
  const saved = plan.data;

  const handleAnalyze = async () => {
    setIsCopied(false);
    setDeleteError(undefined);
    if (await analysis.run(() => requirementsService.runPlan(projectId, reqRef))) onChanged();
  };
  const handleDelete = async () => {
    if (!window.confirm('Delete the saved change plan of this requirement?')) return;
    try {
      await requirementsService.deletePlan(projectId, reqRef);
      onChanged();
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : 'Could not delete the plan.');
    }
  };

  const actions = (
    <div className={styles.planActions}>
      {saved ? (
        <>
          <Button size="sm" leftIcon="download" onClick={() => downloadMarkdown(`change-plan-${reqRef.toLowerCase()}.md`, saved.markdown)}>Download</Button>
          <Button size="sm" onClick={() => void navigator.clipboard.writeText(saved.markdown).then(() => setIsCopied(true))}>{isCopied ? 'Copied' : 'Copy Markdown'}</Button>
          <Button size="sm" onClick={() => void handleDelete()} disabled={analysis.isBusy}>Delete</Button>
        </>
      ) : null}
      <Button size="sm" variant="primary" leftIcon="sparkles" onClick={() => void handleAnalyze()} loading={analysis.isBusy}>{saved ? 'Re-analyze' : 'Analyze'}</Button>
    </div>
  );
  const subtitle = saved ? `Saved ${formatDateTime(saved.plan.generatedAt)} · ${saved.plan.source === 'llm' ? 'written by LLM' : 'structural estimate'}` : 'Follows the architect inputs above.';
  const error = analysis.error ?? deleteError;

  return (
    <section id="sec-plan" className={arch.sub}>
      <CardHeader level={3} title="Change plan" icon="file" subtitle={subtitle} actions={actions} />
      {error ? <p role="alert" className={styles.qNote}>{error}</p> : null}
      {analysis.isBusy && analysis.log.length > 0 ? <ol className={styles.qNote} aria-label="Analysis progress">{analysis.log.slice(-5).map((line) => <li key={line}>{line}</li>)}</ol> : null}
      {saved?.stale ? <p role="status" className={styles.qNote}>{(saved.staleReasons ?? []).join(' ') || 'The architect inputs changed after this plan was written. Re-analyze to apply them.'}</p> : null}
      {saved ? (
        <ChangePlanPanel plan={saved.plan} />
      ) : (
        <p className={styles.qNote}>{plan.loading ? 'Loading…' : 'No change plan yet. Analyze describes in detail the changes needed to implement this requirement, using the architect inputs, the requirements index, the code index and the code graph, and saves it against the project.'}</p>
      )}
    </section>
  );
}
