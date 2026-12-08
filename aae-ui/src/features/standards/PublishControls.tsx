import type { ChangeType, Person, StandardVersion } from '@/types';
import { Badge, Button, Card } from '@/components/ui';
import { cx } from '@/utils/format';
import styles from './Standards.module.css';

export interface PublishForm {
  changeType: ChangeType;
  versionNotes: string;
  reviewers: string[];
}

interface Props {
  version: StandardVersion | undefined;
  /** Version number the draft will get for each change type */
  targets: Record<ChangeType, string>;
  form: PublishForm;
  onForm: (f: PublishForm) => void;
  people: Person[];
  rulesCount: number;
  changes: number;
  dirty: boolean;
  busy: boolean;
  canEdit: boolean;
  onSave: () => void;
  onPublish: () => void;
  onDiscard: () => void;
  onStartDraft: () => void;
}

const LABEL: Record<ChangeType, string> = { Major: 'Major Update', Minor: 'Minor Update', Patch: 'Patch' };

export function PublishControls({ version, targets, form, onForm, people, rulesCount, changes, dirty, busy, canEdit, onSave, onPublish, onDiscard, onStartDraft }: Props) {
  const draft = version?.status === 'draft';
  const ready = draft && rulesCount > 0 && (changes > 0 || dirty || !version?.baseVersion);
  const problem = !draft ? '' : rulesCount === 0 ? 'Add at least one rule.' : !ready ? 'No changes to publish yet.' : '';
  const toggleReviewer = (id: string) =>
    onForm({ ...form, reviewers: form.reviewers.includes(id) ? form.reviewers.filter((r) => r !== id) : [...form.reviewers, id] });

  return (
    <Card as="aside" className={styles.publish} aria-label="Publish controls">
      <h2 className={styles.panelTitle}>Publish Controls</h2>
      <p className={styles.currentVersion}>
        Current Version <Badge tone={draft ? 'blue' : 'green'}>{draft ? `v${version?.targetVersion} Draft` : `v${version?.version}`}</Badge>
      </p>

      {!draft && (
        <div className={styles.publishBox}>
          <p className={styles.muted}>
            {version ? `v${version.version} is published and read-only.` : 'Nothing published yet.'} Create a draft to change this standard.
          </p>
          <Button variant="primary" block onClick={onStartDraft} disabled={busy}>
            {version ? `Edit as new draft` : 'Start draft'}
          </Button>
        </div>
      )}

      {draft && (
        <>
          <div className={styles.publishBox}>
            <h3 className={styles.miniTitle}>Publish Summary</h3>
            <p>
              {(version?.changes?.added ?? 0) + (version?.changes?.updated ?? 0)} new or updated rules
            </p>
            <p>{version?.changes?.removed ?? 0} rules deprecated</p>
            {dirty && <p className={styles.warn}>Unsaved edits are saved when you publish.</p>}
            <p className={cx(styles.ready, !ready && styles.notReady)} role="status">
              {ready ? '✓ Ready to publish' : problem}
            </p>
          </div>

          <label className={styles.field}>
            Version Notes
            <textarea rows={4} maxLength={500} value={form.versionNotes} placeholder="Enter release notes or changes summary…" onChange={(e) => onForm({ ...form, versionNotes: e.target.value })} />
            <span className={styles.counter}>{form.versionNotes.length}/500</span>
          </label>

          <label className={styles.field}>
            Change Type
            <select value={form.changeType} onChange={(e) => onForm({ ...form, changeType: e.target.value as ChangeType })}>
              {(Object.keys(LABEL) as ChangeType[]).map((c) => (
                <option key={c} value={c}>
                  {LABEL[c]} (v{targets[c]})
                </option>
              ))}
            </select>
          </label>

          <fieldset className={styles.reviewers}>
            <legend>Reviewers (optional)</legend>
            {people.map((p) => (
              <label key={p.id}>
                <input type="checkbox" checked={form.reviewers.includes(p.id)} onChange={() => toggleReviewer(p.id)} />
                {p.name} <span className={styles.muted}>{p.role}</span>
              </label>
            ))}
          </fieldset>

          <div className={styles.publishButtons}>
            <Button variant="primary" leftIcon="upload" block onClick={onPublish} disabled={!ready || busy || !canEdit}>
              Publish Version v{targets[form.changeType]}
            </Button>
            <Button block onClick={onSave} disabled={busy || !dirty}>
              Save Draft
            </Button>
            <Button variant="link" onClick={onDiscard} disabled={busy}>
              Discard draft
            </Button>
          </div>
        </>
      )}
    </Card>
  );
}
