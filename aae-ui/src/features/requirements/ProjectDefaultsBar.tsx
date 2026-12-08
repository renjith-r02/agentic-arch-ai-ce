import { useState } from 'react';
import { requirementsService } from '@/services/requirementsService';
import { useSession } from '@/app/SessionContext';
import { Button } from '@/components/ui';
import type { ProjectArchitectInputs } from '@/types';
import { formatDateTime } from '@/utils/format';
import { wouldChange, type ArchitectInputsForm } from './architectDefaults';
import styles from './Diagrams.module.css';

type ProjectDefaultsBarProps = {
  projectId: string;
  /** The project's defaults, or null/undefined when none were saved. */
  defaults: ProjectArchitectInputs | null | undefined;
  /** What the form holds now: it becomes the project's defaults. */
  form: ArchitectInputsForm;
  /** Fills the empty fields of the form from the defaults. */
  onLoad: () => void;
  onSaved: () => void;
};

const CONFIRMATION = 'Make these the architect inputs of the whole project? Every requirement uses them for the fields it leaves empty, and the plans, diagrams and briefs built with the old defaults become out of date.';

/** Saves the form as the project's default architect inputs, so they are entered once and reused by every requirement. */
export function ProjectDefaultsBar({ projectId, defaults, form, onLoad, onSaved }: ProjectDefaultsBarProps) {
  const { user } = useSession();
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();
  const hasContent = Boolean(form.decisions.trim() || form.constraints.trim() || form.rationale.trim() || form.stacks.length > 0);

  const handleSave = async () => {
    if (!window.confirm(CONFIRMATION)) return;
    setIsSaving(true);
    setError(undefined);
    try {
      await requirementsService.saveProjectArchitectInputs(projectId, { ...form, by: user.name });
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the project defaults.');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className={styles.formActions}>
      <Button size="sm" onClick={onLoad} disabled={!defaults?.revision || !wouldChange(form, defaults)}>Load project defaults</Button>
      <Button size="sm" onClick={() => void handleSave()} loading={isSaving} disabled={!hasContent}>Save as project defaults</Button>
      <span className={styles.muted}>
        {defaults?.revision
          ? `Project defaults apply to every field this requirement leaves empty. Saved ${formatDateTime(defaults.updatedAt ?? '')} by ${defaults.updatedBy ?? 'unknown'}.`
          : 'No project defaults yet: save these once and every requirement can reuse them.'}
      </span>
      {error ? <p role="alert" className={styles.renderError}>{error}</p> : null}
    </div>
  );
}
