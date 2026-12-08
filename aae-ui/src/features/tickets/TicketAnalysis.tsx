import { useState } from 'react';
import { ticketService } from '@/services/ticketService';
import { useJobRunner } from '@/hooks/useJobRunner';
import { Button, Card, CardHeader } from '@/components/ui';
import type { Ticket, TicketAnalysisData } from '@/types';
import { formatDateTime } from '@/utils/format';
import { ChangePlanPanel } from '../requirements/ChangePlanPanel';
import styles from './Tickets.module.css';

type TicketAnalysisProps = {
  projectId: string;
  ticket: Pick<Ticket, 'key' | 'type' | 'analysis'>;
  canWrite: boolean;
  /** Called after a new analysis was saved on the ticket, so the ticket is read again. */
  onAnalyzed: () => void;
  /** Saves the analysis on the ticket as a comment; resolves true when it was saved. */
  onSaveAsComment: (markdown: string) => Promise<boolean>;
};

const isSavedAnalysis = (analysis: Ticket['analysis']): analysis is TicketAnalysisData => Boolean(analysis?.plan && analysis.markdown);

/** "Analyze" for a Task or Bug: what implementing it would change. The result is saved on the ticket, so it survives a refresh and coding agents can read it. */
export function TicketAnalysis({ projectId, ticket, canWrite, onAnalyzed, onSaveAsComment }: TicketAnalysisProps) {
  const analysis = useJobRunner('The analysis failed.');
  const [isCommentSaved, setIsCommentSaved] = useState(false);
  const label = ticket.type === 'bug' ? 'bug' : 'task';
  const saved = isSavedAnalysis(ticket.analysis) ? ticket.analysis : undefined;

  const handleAnalyze = async () => {
    setIsCommentSaved(false);
    if (await analysis.run(() => ticketService.analyze(projectId, ticket.key))) onAnalyzed();
  };
  const handleSaveAsComment = async (markdown: string) => setIsCommentSaved(await onSaveAsComment(markdown));
  const subtitle = saved ? `Saved ${formatDateTime(saved.generatedAt)} · ${saved.source === 'llm' ? `written by ${saved.model}` : 'structural estimate'}` : undefined;

  return (
    <Card id="sec-analysis">
      <CardHeader
        title="Analysis"
        icon="sparkles"
        subtitle={subtitle}
        actions={<Button size="sm" leftIcon="sparkles" onClick={() => void handleAnalyze()} loading={analysis.isBusy} disabled={!canWrite}>{saved ? 'Analyze again' : `Analyze ${label}`}</Button>}
      />
      {saved || analysis.isBusy || analysis.error ? null : <p className={styles.muted}>Find out what implementing this {label} would change: related code, impacted endpoints, standards, steps and risks. The analysis is saved on the ticket.</p>}
      {analysis.isBusy ? <p className={styles.muted} role="status">Analyzing… {analysis.log[analysis.log.length - 1] ?? ''}</p> : null}
      {analysis.error ? <p className={styles.error} role="alert">{analysis.error}</p> : null}
      {saved ? (
        <>
          <ChangePlanPanel plan={saved.plan} />
          <div className={styles.row} style={{ marginTop: 12 }}>
            <Button size="sm" leftIcon="edit" disabled={!canWrite || isCommentSaved} onClick={() => void handleSaveAsComment(saved.markdown)}>{isCommentSaved ? 'Saved as a comment' : 'Save as a comment'}</Button>
          </div>
        </>
      ) : null}
    </Card>
  );
}
