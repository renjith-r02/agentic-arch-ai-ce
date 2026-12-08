import { useState } from 'react';
import { requirementsService } from '@/services/requirementsService';
import { useAsync } from '@/hooks/useAsync';
import { useCan } from '@/app/useCan';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Card, CardHeader } from '@/components/ui';
import { formatDateTime } from '@/utils/format';
import { MermaidDiagram } from '@/features/requirements/MermaidDiagram';
import type { ArchitectureView, RequirementDiagrams } from '@/types';
import styles from '@/features/requirements/Diagrams.module.css';

const label = (r: RequirementDiagrams) => r.requirement.externalId ?? r.requirement.id;

/** Combine the diagrams of the whole project, or of the requirements ticked, into one saved architecture view. */
export function CombinedArchitecture({ projectId, requirements }: { projectId: string; requirements: RequirementDiagrams[] }) {
  const canWrite = useCan('architecture');
  const views = useAsync(() => requirementsService.architectureViews(projectId), [projectId]);
  const [picked, setPicked] = useState<string[]>([]);
  const [useLlm, setUseLlm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState<string[]>([]);
  const [error, setError] = useState<string>();
  const [openId, setOpenId] = useState<number>();

  const list = views.data ?? [];
  const current: ArchitectureView | undefined = list.find((v) => v.id === openId) ?? list[0];

  const combine = async (requirementIds: string[] | undefined, name?: string) => {
    setBusy(true);
    setError(undefined);
    setLog([]);
    try {
      let job = await requirementsService.combineDiagrams(projectId, { requirementIds, name, useLlm });
      while (job.status === 'queued' || job.status === 'running') {
        await new Promise((r) => setTimeout(r, 1500));
        job = await requirementsService.getJob(job.id);
        setLog(job.progress);
      }
      if (job.status === 'failed') throw new Error(job.error ?? 'Combining the diagrams failed.');
      if (job.result?.id !== undefined) setOpenId(job.result.id);
      views.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Combining the diagrams failed.');
    } finally {
      setBusy(false);
    }
  };

  const remove = async (v: ArchitectureView) => {
    setError(undefined);
    try {
      await requirementsService.deleteArchitectureView(projectId, v.id);
      setOpenId(undefined);
      views.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not delete the view.');
    }
  };

  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));

  return (
    <Card className={styles.reqGroup} id="combined-architecture">
      <CardHeader title="Combined architecture" icon="layers" subtitle="Merge the diagrams of several requirements into one view of the system. Shared components become one node." />
      <fieldset className={styles.form} disabled={busy || !canWrite}>
        <legend className={styles.muted}>Requirements to combine (none ticked = the whole project)</legend>
        <div className={styles.toolbar}>
          {requirements.map((r) => (
            <label key={r.requirement.id}>
              <input type="checkbox" checked={picked.includes(r.requirement.id)} onChange={() => toggle(r.requirement.id)} /> {label(r)}
            </label>
          ))}
        </div>
        <label>
          <input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} /> Also consolidate into a layered diagram with the LLM
        </label>
        <div className={styles.formActions}>
          <Button variant="primary" leftIcon="layers" loading={busy} onClick={() => void combine(undefined)}>Combine all</Button>
          <Button leftIcon="layers" loading={busy} disabled={picked.length === 0} onClick={() => void combine(picked)}>Combine selected ({picked.length})</Button>
          {busy && log.length > 0 && <span className={styles.muted} role="status">{log[log.length - 1]}</span>}
        </div>
      </fieldset>
      {error && <p className={styles.renderError} role="alert">{error}</p>}

      {list.length > 0 && (
        <div className={styles.toolbar} role="tablist" aria-label="Saved architecture views">
          {list.map((v) => (
            <Button key={v.id} role="tab" aria-selected={v.id === current?.id} variant={v.id === current?.id ? 'primary' : 'secondary'} size="sm" onClick={() => setOpenId(v.id)}>
              {v.name}{v.stale ? ' •' : ''}
            </Button>
          ))}
        </div>
      )}
      {current && (
        <section aria-label={`View ${current.name}`}>
          <h3 className={styles.reqHead}>
            {current.name} <Badge tone="blue">{current.requirementIds.length} requirement{current.requirementIds.length === 1 ? '' : 's'}</Badge>
            {current.stale && <Badge tone="orange">out of date</Badge>}
            <span className={styles.muted}>combined {formatDateTime(current.updatedAt)}</span>
          </h3>
          {current.stale && (
            <p className={styles.stale} role="status">
              <Icon name="alert" size={16} /> {current.staleReasons.join(' ')}
              <Button size="sm" disabled={busy} onClick={() => void combine(current.scope.all ? undefined : current.requirementIds, current.name)}>Re-combine</Button>
            </p>
          )}
          {current.warnings.map((w) => <p key={w} className={styles.muted}>{w}</p>)}
          {current.items.map((d) => (
            <section key={d.title} className={styles.item} aria-label={`Combined ${d.title}`}>
              <div className={styles.itemHead}>
                <h4 className={styles.itemTitle}>{d.title}</h4>
                <Badge tone="blue">{d.kind}</Badge>
              </div>
              {d.description && <p className={styles.muted}>{d.description}</p>}
              <MermaidDiagram source={d.mermaid} title={`${current.name}: ${d.title}`} />
            </section>
          ))}
          <div className={styles.formActions}>
            <Button variant="ghost" size="sm" onClick={() => void remove(current)}>Delete view</Button>
          </div>
        </section>
      )}
    </Card>
  );
}
