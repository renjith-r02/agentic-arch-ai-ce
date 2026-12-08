import { useEffect, useState } from 'react';
import { standardsService } from '@/services/standardsService';
import { Badge, Button, IconButton } from '@/components/ui';
import type { ImportPreview, RuleLevel, StandardCategory, StandardRule } from '@/types';
import styles from './Standards.module.css';

const LEVELS: RuleLevel[] = ['Required', 'Recommended', 'Optional'];
const CATEGORIES: { id: StandardCategory; label: string }[] = [
  { id: 'coding', label: 'Coding' }, { id: 'security', label: 'Security' }, { id: 'architecture', label: 'Architecture' }, { id: 'testing', label: 'Testing' },
];
const LABEL = Object.fromEntries(CATEGORIES.map((c) => [c.id, c.label])) as Record<StandardCategory, string>;
interface Row {
  category: StandardCategory;
  title: string;
  description: string;
  level: RuleLevel;
  exists: boolean;
  keep: boolean;
}

/** Paste (or load) the text of a standard, preview the rules read from it, pick the ones to add. Nothing is saved here: the rules go into the open draft. */
export function ImportRulesDialog({ standardId, category, techStack, by = 'ui-user', existingCount, onClose, onAdd }: {
  standardId: string;
  /** The standard being edited: rules recognised as another category are filed in that category's standard (the same technology's when it has one). */
  category?: StandardCategory;
  techStack?: string | null;
  by?: string;
  existingCount: number;
  onClose: () => void;
  onAdd: (rules: StandardRule[], replace: boolean, elsewhere?: string) => void;
}) {
  const [text, setText] = useState('');
  const [useAi, setUseAi] = useState(false);
  const [replace, setReplace] = useState(false);
  const [group, setGroup] = useState(true);  // file each rule under its category (coding / security / architecture / testing)
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [preview, setPreview] = useState<ImportPreview>();
  const [rows, setRows] = useState<Row[]>([]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const read = async () => {
    setBusy(true);
    setError(undefined);
    try {
      const p = await standardsService.previewImport(standardId, text, useAi);
      setPreview(p);
      setRows(p.rules.map((r) => ({ ...r, keep: !r.exists })));  // rules that are already there start unticked
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not read the text.');
    } finally {
      setBusy(false);
    }
  };
  const load = async (file: File | undefined) => {
    if (!file) return;
    setText(await file.text());
    setPreview(undefined);
  };
  const patch = (i: number, p: Partial<Row>) => setRows((all) => all.map((r, n) => (n === i ? { ...r, ...p } : r)));
  const chosen = rows.filter((r) => r.keep && r.title.trim());
  const grouping = group && category !== undefined;
  const here = grouping ? chosen.filter((r) => r.category === category) : chosen;
  const elsewhere = grouping ? chosen.filter((r) => r.category !== category) : [];
  const toRule = (r: Row, i: number): StandardRule => ({ id: `new-${Date.now().toString(36)}${i}`, title: r.title.trim(), description: r.description.trim(), level: r.level, tags: [] });
  const add = async () => {
    let summary: string | undefined;
    if (elsewhere.length) {
      setBusy(true);
      setError(undefined);
      try {
        const res = await standardsService.importGrouped(elsewhere.map((r) => ({ title: r.title.trim(), description: r.description.trim(), level: r.level, category: r.category })), techStack ?? undefined, by);
        const parts = res.groups.map((g) => `${g.added} in ${LABEL[g.category].toLowerCase()} (${g.standardId})`);
        summary = `${parts.length ? `Filed ${parts.join(', ')} as drafts.` : ''}${res.unplaced.length ? ` ${res.unplaced.length} coding rule${res.unplaced.length === 1 ? '' : 's'} not filed: coding standards are per technology, open one to import them.` : ''}`.trim();
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Could not file the rules.');
        return;
      } finally {
        setBusy(false);
      }
    }
    onAdd(here.map(toRule), replace && here.length > 0, summary);
  };

  return (
    <div role="presentation" className={styles.backdrop} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-labelledby="import-title" className={styles.importDialog}>
        <div className={styles.importHead}>
          <div>
            <h2 id="import-title">Import rules from text</h2>
            <p className={styles.muted}>Paste the text of the standard. Bullets, numbered lists, headings, [Required] tags and must / should / may wording are turned into rules; you review them before they go into the draft.</p>
          </div>
          <IconButton icon="x" label="Close" onClick={onClose} />
        </div>
        <label className={styles.importField}>
          Text
          <textarea rows={9} value={text} maxLength={100000} onChange={(e) => { setText(e.target.value); setPreview(undefined); }} placeholder={'- [Required] Encrypt data in transit: all traffic must use TLS 1.2 or newer.\n- [Recommended] Rotate keys every 90 days.'} />
        </label>
        <div className={styles.importRow}>
          <label className={styles.fileBtn}>
            Load a .txt / .md file
            <input type="file" accept=".txt,.md,.markdown,text/plain,text/markdown" hidden aria-label="Load a text file" onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ''; }} />
          </label>
          <label><input type="checkbox" checked={useAi} onChange={(e) => { setUseAi(e.target.checked); setPreview(undefined); }} /> Use AI to structure free-form text <span className={styles.muted}>(costs tokens; the default reader is free)</span></label>
          {category !== undefined && (
            <label><input type="checkbox" checked={group} onChange={(e) => setGroup(e.target.checked)} /> Group automatically into coding, security, architecture and testing standards</label>
          )}
          <Button variant="primary" size="sm" leftIcon="sparkles" loading={busy} disabled={!text.trim()} onClick={() => void read()}>Preview rules</Button>
        </div>
        {error && <p className={styles.importError} role="alert">{error}</p>}

        {preview && (
          <section aria-label="Rules read from the text">
            {preview.warnings.map((w) => <p key={w} className={styles.muted} role="status">{w}</p>)}
            {rows.length === 0 ? <p className={styles.muted}>No rules were found.</p> : (
              <ul className={styles.importList}>
                {rows.map((r, i) => (
                  <li key={i} className={styles.importRule}>
                    <input type="checkbox" aria-label={`Add rule ${i + 1}`} checked={r.keep} onChange={(e) => patch(i, { keep: e.target.checked })} />
                    <div className={styles.importRuleBody}>
                      <input aria-label={`Title of rule ${i + 1}`} value={r.title} maxLength={200} onChange={(e) => patch(i, { title: e.target.value })} />
                      {r.description && <span className={styles.muted}>{r.description}</span>}
                      {r.exists && <Badge tone="orange">already in the standard</Badge>}
                    </div>
                    {grouping && (
                      <select aria-label={`Category of rule ${i + 1}`} value={r.category} onChange={(e) => patch(i, { category: e.target.value as StandardCategory })}>
                        {CATEGORIES.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
                      </select>
                    )}
                    <select aria-label={`Level of rule ${i + 1}`} value={r.level} onChange={(e) => patch(i, { level: e.target.value as RuleLevel })}>
                      {LEVELS.map((l) => <option key={l}>{l}</option>)}
                    </select>
                  </li>
                ))}
              </ul>
            )}
            {existingCount > 0 && rows.length > 0 && (
              <label><input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} /> Replace the {existingCount} existing rule{existingCount === 1 ? '' : 's'} instead of adding to them</label>
            )}
          </section>
        )}
        <div className={styles.importFoot}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" leftIcon="plus" loading={busy} disabled={!preview || chosen.length === 0} onClick={() => void add()}>
            {chosen.length === 0 ? 'Add rules' : elsewhere.length ? `Add ${here.length} here and file ${elsewhere.length} in other standards` : `Add ${chosen.length} rule${chosen.length === 1 ? '' : 's'} to the draft`}
          </Button>
        </div>
      </div>
    </div>
  );
}
