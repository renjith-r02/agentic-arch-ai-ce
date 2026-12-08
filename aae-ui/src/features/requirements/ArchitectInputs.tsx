import { useState } from 'react';
import { requirementsService } from '@/services/requirementsService';
import { standardsService } from '@/services/standardsService';
import { useAsync } from '@/hooks/useAsync';
import { Button, CardHeader } from '@/components/ui';
import type { ArchitectInputs as ArchitectInputsData } from '@/types';
import { formatDateTime } from '@/utils/format';
import { fillFromDefaults } from './architectDefaults';
import { ProjectDefaultsBar } from './ProjectDefaultsBar';
import { StackPicker } from './StackPicker';
import arch from './Architecture.module.css';
import styles from './Diagrams.module.css';

type ArchitectInputsProps = { projectId: string; reqRef: string; onSaved: () => void };
type Draft = Pick<ArchitectInputsData, 'decisions' | 'constraints' | 'rationale' | 'stacks'>;

const TEXT_FIELDS = [
  { key: 'decisions', label: 'Architectural Decisions', placeholder: 'e.g. Use the existing payment gateway adapter; expose through the orders API' },
  { key: 'constraints', label: 'Constraints', placeholder: 'e.g. PCI DSS; no direct database access from controllers' },
  { key: 'rationale', label: 'Notes / Rationale', placeholder: '' },
] as const;

const isSame = (a: Draft, b: ArchitectInputsData) =>
  a.decisions === b.decisions && a.constraints === b.constraints && a.rationale === b.rationale && a.stacks.join('|') === (b.stacks ?? []).join('|');

/** Step 1 of the Architecture section: the architect's decisions, constraints and stacks. The change plan, diagrams and brief follow from them. */
export function ArchitectInputs({ projectId, reqRef, onSaved }: ArchitectInputsProps) {
  const inputs = useAsync(() => requirementsService.getArchitectInputs(projectId, reqRef), [projectId, reqRef]);
  const codingStacks = useAsync(() => standardsService.list('coding'), []);
  const [draft, setDraft] = useState<Draft>();
  const [isSaving, setIsSaving] = useState(false);
  const [hasSaved, setHasSaved] = useState(false);
  const [error, setError] = useState<string>();

  const saved = inputs.data;
  const form: Draft | undefined = draft ?? (saved ? { decisions: saved.decisions, constraints: saved.constraints, rationale: saved.rationale, stacks: saved.stacks ?? [] } : undefined);
  const isDirty = Boolean(draft && saved && !isSame(draft, saved));
  const inheritedHint = (key: (typeof TEXT_FIELDS)[number]['key']) => (saved?.project?.[key] ? `Project default: ${saved.project[key]}` : undefined);
  const edit = (change: Partial<Draft>) => {
    if (form) setDraft({ ...form, ...change });
    setHasSaved(false);
  };

  const handleSave = async () => {
    if (!form) return;
    setIsSaving(true);
    setError(undefined);
    try {
      await requirementsService.saveArchitectInputs(projectId, reqRef, form);
      setDraft(undefined);
      setHasSaved(true);
      inputs.reload();
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the architect inputs.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <section id="sec-architect" className={`${arch.sub} ${arch.first}`}>
      <CardHeader level={3} title="Architect Inputs" icon="edit" subtitle="Decisions and constraints you give here steer the change plan, the diagrams and the implementation brief." />
      {form ? (
        <div className={styles.form}>
          {TEXT_FIELDS.map((f) => (
            <label key={f.key}>
              {f.label}
              <textarea rows={3} value={form[f.key]} maxLength={8000} placeholder={inheritedHint(f.key) ?? (f.placeholder || undefined)} onChange={(e) => edit({ [f.key]: e.target.value })} />
            </label>
          ))}
          <StackPicker stacks={form.stacks} inherited={saved?.project?.stacks ?? []} available={(codingStacks.data ?? []).flatMap((x) => (x.techStack ? [x.techStack] : []))} onChange={(stacks) => edit({ stacks })} />
          <ProjectDefaultsBar projectId={projectId} defaults={saved?.project} form={form} onLoad={() => { if (saved?.project) setDraft(fillFromDefaults(form, saved.project)); setHasSaved(false); }} onSaved={() => { inputs.reload(); onSaved(); }} />
          <div className={styles.formActions}>
            <Button variant="primary" size="sm" leftIcon="check" onClick={() => void handleSave()} loading={isSaving} disabled={!isDirty}>Save architect inputs</Button>
            {hasSaved ? <span className={styles.muted} role="status">Saved. Analyze the change plan again to apply them.</span> : null}
            {saved?.updatedAt ? <span className={styles.muted}>Last saved {formatDateTime(saved.updatedAt)} by {saved.updatedBy}</span> : null}
          </div>
          {error ? <p role="alert" className={styles.renderError}>{error}</p> : null}
        </div>
      ) : (
        <p className={styles.muted}>{inputs.error ? inputs.error.message : 'Loading…'}</p>
      )}
    </section>
  );
}
