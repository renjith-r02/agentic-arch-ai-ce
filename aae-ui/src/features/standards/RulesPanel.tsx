import { useMemo, useState } from 'react';
import type { RuleLevel, StandardCategory, StandardContent, StandardRule } from '@/types';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Tabs, type TabItem, type Tone } from '@/components/ui';
import { cx } from '@/utils/format';
import { ImportRulesDialog } from './ImportRulesDialog';
import styles from './Standards.module.css';

type Tab = 'rules' | 'metadata' | 'notes';
const TABS: TabItem<Tab>[] = [
  { id: 'rules', label: 'Rules' },
  { id: 'metadata', label: 'Metadata' },
  { id: 'notes', label: 'Notes' },
];
const LEVELS: RuleLevel[] = ['Required', 'Recommended', 'Optional'];
const levelTone: Record<RuleLevel, Tone> = { Required: 'green', Recommended: 'orange', Optional: 'gray' };

interface Props {
  content: StandardContent;
  readOnly: boolean;
  onChange: (c: StandardContent) => void;
  /** Label for the add button, e.g. "Rule". */
  noun?: string;
  /** The standard being edited: enables "Import from text" (the text is read by the server). */
  standardId?: string;
  /** Category, technology and user of that standard: rules recognised as another category are filed in that category's standard. */
  category?: StandardCategory;
  techStack?: string | null;
  by?: string;
  /** Called after rules were filed in other standards (their drafts changed). */
  onGrouped?: () => void;
}

const newId = () => `new-${Math.random().toString(36).slice(2, 10)}`;

function RuleEditor({ rule, onSave, onCancel }: { rule: StandardRule; onSave: (r: StandardRule) => void; onCancel: () => void }) {
  const [draft, setDraft] = useState(rule);
  const valid = draft.title.trim().length > 0;
  return (
    <form
      className={styles.ruleForm}
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) onSave({ ...draft, title: draft.title.trim(), description: draft.description.trim() });
      }}
    >
      <label>
        Title
        <input value={draft.title} maxLength={200} onChange={(e) => setDraft({ ...draft, title: e.target.value })} aria-invalid={!valid} />
      </label>
      <label>
        Description
        <textarea rows={3} value={draft.description} onChange={(e) => setDraft({ ...draft, description: e.target.value })} />
      </label>
      <label>
        Level
        <select value={draft.level} onChange={(e) => setDraft({ ...draft, level: e.target.value as RuleLevel })}>
          {LEVELS.map((l) => (
            <option key={l}>{l}</option>
          ))}
        </select>
      </label>
      <div className={styles.ruleFormActions}>
        <Button variant="primary" size="sm" type="submit" disabled={!valid}>
          Done
        </Button>
        <Button size="sm" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

export function RulesPanel({ content, readOnly, onChange, noun = 'Rule', standardId, category, techStack, by, onGrouped }: Props) {
  const [tab, setTab] = useState<Tab>('rules');
  const [search, setSearch] = useState('');
  const [level, setLevel] = useState<RuleLevel | 'All'>('All');
  const [editing, setEditing] = useState<string | null>(null);
  const [menu, setMenu] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const [note, setNote] = useState<string>();

  const rules = useMemo(() => {
    const term = search.trim().toLowerCase();
    return content.rules.filter((r) => (level === 'All' || r.level === level) && (!term || `${r.title} ${r.description}`.toLowerCase().includes(term)));
  }, [content.rules, search, level]);

  const setRules = (next: StandardRule[]) => onChange({ ...content, rules: next });
  const update = (r: StandardRule) => setRules(content.rules.map((x) => (x.id === r.id ? r : x)));

  const add = () => {
    const rule: StandardRule = { id: newId(), title: '', description: '', level: 'Required', tags: [] };
    setRules([...content.rules, rule]);
    setEditing(rule.id);
    setSearch('');
    setLevel('All');
  };

  const remove = (r: StandardRule) => {
    if (!window.confirm(`Delete the rule "${r.title}"? It is removed from this draft; discard the draft to get it back.`)) return;
    setRules(content.rules.filter((x) => x.id !== r.id));
    setNote(`Deleted "${r.title}".`);
  };
  const removeAll = () => {
    const n = content.rules.length;
    if (!window.confirm(`Delete all ${n} ${noun.toLowerCase()}${n === 1 ? '' : 's'} from this draft? Publish the draft to make it count; discarding the draft brings them back.`)) return;
    setRules([]);
    setEditing(null);
    setNote(`Deleted all ${n} ${noun.toLowerCase()}${n === 1 ? '' : 's'}.`);
  };
  const addImported = (rules: StandardRule[], replace: boolean, elsewhere?: string) => {
    if (elsewhere) onGrouped?.();
    if (rules.length === 0 && elsewhere) {
      setImporting(false);
      setNote(elsewhere);
      return;
    }
    const have = new Set((replace ? [] : content.rules).map((r) => r.title.trim().toLowerCase()));
    const fresh = rules.filter((r) => !have.has(r.title.trim().toLowerCase()));
    setRules([...(replace ? [] : content.rules), ...fresh]);
    setImporting(false);
    setNote(`${replace ? 'Replaced the rules with' : 'Added'} ${fresh.length} imported ${noun.toLowerCase()}${fresh.length === 1 ? '' : 's'}${rules.length > fresh.length ? ` (${rules.length - fresh.length} duplicate title${rules.length - fresh.length === 1 ? '' : 's'} skipped)` : ''}. Save the draft to keep them.${elsewhere ? ` ${elsewhere}` : ''}`);
  };

  const cancelEdit = (r: StandardRule) => {
    if (r.title === '') setRules(content.rules.filter((x) => x.id !== r.id)); // abandon an unsaved new rule
    setEditing(null);
  };

  return (
    <>
      <div className={styles.tabsPad}>
        <Tabs tabs={TABS} active={tab} onChange={setTab} label="Content sections" idPrefix="std" />
      </div>
      <div role="tabpanel" id={`std-panel-${tab}`} aria-labelledby={`std-tab-${tab}`} className={styles.editorBody}>
        {tab === 'rules' && (
          <>
            <div className={styles.ruleTools}>
              <label className={styles.searchBox}>
                <Icon name="search" size={16} />
                <span className="sr-only">Search rules</span>
                <input type="search" placeholder="Search rules..." value={search} onChange={(e) => setSearch(e.target.value)} />
              </label>
              <label className={styles.filterBox}>
                <Icon name="filter" size={16} />
                <span className="sr-only">Filter by level</span>
                <select value={level} onChange={(e) => setLevel(e.target.value as RuleLevel | 'All')}>
                  <option value="All">All levels</option>
                  {LEVELS.map((l) => (
                    <option key={l}>{l}</option>
                  ))}
                </select>
              </label>
            </div>
            <ul className={styles.rules}>
              {rules.map((r) => (
                <li key={r.id} className={styles.rule}>
                  {editing === r.id ? (
                    <RuleEditor
                      rule={r}
                      onSave={(x) => {
                        update(x);
                        setEditing(null);
                      }}
                      onCancel={() => cancelEdit(r)}
                    />
                  ) : (
                    <>
                      <span className={cx(styles.ruleIcon, r.level === 'Required' && styles.ruleIconOk)} aria-hidden>
                        <Icon name={r.level === 'Optional' ? 'info' : 'checkCircle'} size={18} />
                      </span>
                      <div className={styles.ruleText}>
                        <strong>{r.title}</strong>
                        <span className={styles.muted}>{r.description}</span>
                      </div>
                      <Badge tone={levelTone[r.level]}>{r.level}</Badge>
                      {!readOnly && (
                        <div className={styles.menuWrap}>
                          <button type="button" className={styles.menuBtn} aria-label={`Actions for ${r.title}`} aria-expanded={menu === r.id} onClick={() => setMenu(menu === r.id ? null : r.id)}>
                            <Icon name="moreH" size={18} />
                          </button>
                          {menu === r.id && (
                            <div className={styles.menu} role="menu">
                              <button type="button" role="menuitem" onClick={() => { setMenu(null); setEditing(r.id); }}>
                                Edit
                              </button>
                              <button type="button" role="menuitem" className={styles.danger} onClick={() => { setMenu(null); remove(r); }}>
                                Delete
                              </button>
                            </div>
                          )}
                        </div>
                      )}
                    </>
                  )}
                </li>
              ))}
              {rules.length === 0 && <li className={styles.emptyRules}>{content.rules.length === 0 ? `No ${noun.toLowerCase()}s yet.` : `No ${noun.toLowerCase()}s match the filter.`}</li>}
            </ul>
            {note && <p className={styles.muted} role="status">{note}</p>}
            {!readOnly && (
              <div className={styles.ruleActions}>
                <Button variant="link" leftIcon="plus" onClick={add} className={styles.addRule}>
                  Add {noun}
                </Button>
                {standardId && <Button variant="link" leftIcon="upload" onClick={() => setImporting(true)}>Import from text</Button>}
                <Button variant="link" leftIcon="x" className={styles.deleteAll} disabled={content.rules.length === 0} onClick={removeAll}>Delete all {noun.toLowerCase()}s</Button>
              </div>
            )}
            {importing && standardId && <ImportRulesDialog standardId={standardId} category={category} techStack={techStack} by={by} existingCount={content.rules.length} onClose={() => setImporting(false)} onAdd={addImported} />}
          </>
        )}

        {tab === 'metadata' && (
          <div className={styles.metaForm}>
            <label>
              Owner
              <input disabled={readOnly} value={content.metadata.owner} onChange={(e) => onChange({ ...content, metadata: { ...content.metadata, owner: e.target.value } })} placeholder="Team or person accountable for this standard" />
            </label>
            <label>
              Applies to
              <input disabled={readOnly} value={content.metadata.appliesTo} onChange={(e) => onChange({ ...content, metadata: { ...content.metadata, appliesTo: e.target.value } })} placeholder="e.g. All Python services" />
            </label>
            <label>
              Tags (comma separated)
              <input
                disabled={readOnly}
                value={content.metadata.tags.join(', ')}
                onChange={(e) => onChange({ ...content, metadata: { ...content.metadata, tags: e.target.value.split(',').map((t) => t.trim()).filter(Boolean) } })}
              />
            </label>
          </div>
        )}

        {tab === 'notes' && (
          <div className={styles.metaForm}>
            <label>
              Notes
              <textarea disabled={readOnly} rows={10} value={content.notes} onChange={(e) => onChange({ ...content, notes: e.target.value })} placeholder="Rationale, examples, links, exceptions process…" />
            </label>
          </div>
        )}
      </div>
    </>
  );
}
