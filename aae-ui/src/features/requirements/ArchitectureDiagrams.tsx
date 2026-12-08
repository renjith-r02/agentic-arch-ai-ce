import { requirementsService } from '@/services/requirementsService';
import { useAsync } from '@/hooks/useAsync';
import { useJobRunner } from '@/hooks/useJobRunner';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, CardHeader } from '@/components/ui';
import type { ArchitectureDiagram } from '@/types';
import { formatDateTime } from '@/utils/format';
import { MermaidDiagram } from './MermaidDiagram';
import arch from './Architecture.module.css';
import styles from './Diagrams.module.css';

type ArchitectureDiagramsProps = { projectId: string; reqRef: string; refreshKey: number; onPlanNeeded: () => void };

const KIND_LABEL: Record<ArchitectureDiagram['kind'], string> = { component: 'Component view', sequence: 'Sequence', data: 'Data model', deployment: 'Deployment', flow: 'Flow' };

/** Step 3 of the Architecture section: the Mermaid diagrams drawn from the change plan, the architect inputs and the requirement. */
export function ArchitectureDiagrams({ projectId, reqRef, refreshKey, onPlanNeeded }: ArchitectureDiagramsProps) {
  const diagrams = useAsync(() => requirementsService.getDiagrams(projectId, reqRef), [projectId, reqRef, refreshKey]);
  const regeneration = useJobRunner('Diagram generation failed.');
  const set = diagrams.data;

  const handleRegenerate = async () => {
    if (await regeneration.run(() => requirementsService.regenerateDiagrams(projectId, reqRef))) diagrams.reload();
  };
  const subtitle = set?.generatedAt ? `Generated ${formatDateTime(set.generatedAt)} · ${set.source === 'llm' ? 'by LLM from the change plan and architect inputs' : 'from the change plan'}` : undefined;
  const actions = set?.planAvailable ? (
    <Button size="sm" variant="primary" leftIcon="refresh" onClick={() => void handleRegenerate()} loading={regeneration.isBusy}>{set.items.length > 0 ? 'Regenerate' : 'Generate'}</Button>
  ) : undefined;

  return (
    <section id="sec-diagrams" className={arch.sub}>
      <CardHeader level={3} title="Architecture Diagrams" icon="layers" subtitle={subtitle} actions={actions} />
      {regeneration.error ? <p role="alert" className={styles.renderError}>{regeneration.error}</p> : null}
      {regeneration.isBusy && regeneration.log.length > 0 ? <ol className={styles.muted} aria-label="Diagram progress">{regeneration.log.slice(-4).map((line) => <li key={line}>{line}</li>)}</ol> : null}
      {set?.stale && set.items.length > 0 ? (
        <p className={styles.stale} role="status"><Icon name="alert" size={16} /> {set.staleReasons.join(' ')} Regenerate to bring the diagrams up to date.</p>
      ) : null}
      {set && !set.planAvailable ? (
        <p className={styles.muted}>Diagrams are generated right after the change plan is analyzed. <Button size="sm" variant="link" onClick={onPlanNeeded}>Analyze the change plan</Button></p>
      ) : null}
      {set?.planAvailable && set.items.length === 0 && !regeneration.isBusy ? <p className={styles.muted}>No diagrams yet. Generate them from the change plan.</p> : null}
      {set?.warnings.map((warning) => <p key={warning} className={styles.muted}><Icon name="info" size={14} /> {warning}</p>)}
      {set?.items.map((item) => (
        <section key={item.id} className={styles.item} aria-label={item.title}>
          <div className={styles.itemHead}>
            <h4 className={styles.itemTitle}>{item.title}</h4>
            <Badge tone="blue">{KIND_LABEL[item.kind] ?? item.kind}</Badge>
          </div>
          {item.description ? <p className={styles.muted}>{item.description}</p> : null}
          <MermaidDiagram source={item.mermaid} title={item.title} />
        </section>
      ))}
    </section>
  );
}
