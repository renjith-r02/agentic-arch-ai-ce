import { useEffect, useRef, useState } from 'react';
import { ticketService } from '@/services/ticketService';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, IconButton } from '@/components/ui';
import type { StandardTag, Ticket, TicketArtifact, TicketMeta, TicketPriority, TicketSuggestion, TicketType } from '@/types';
import { cx } from '@/utils/format';
import type { Assignee } from './AssigneeSelect';
import { AssigneeSelect, useAssignees } from './AssigneeSelect';
import { typeIcon } from './ticketMeta';
import { StandardsTagger } from './StandardsTagger';
import styles from './Tickets.module.css';

interface Props {
  projectId: string;
  meta: TicketMeta;
  tickets: Ticket[];
  reporter: string;
  /** Pass the page's loaded users / agents to avoid fetching them again. */
  assignees?: ReturnType<typeof useAssignees>;
  defaultType?: TicketType;
  defaultParent?: string;
  onClose: () => void;
  onCreated: (t: Ticket) => void;
}

const impactTone = { High: 'orange', Medium: 'blue', Low: 'gray' } as const;

/** Create a ticket (any issue type) with an optional AA-RAG preview of the architecture context and artifacts to link. */
export function CreateTicketDialog({ projectId, meta, tickets, reporter, assignees, defaultType = 'task', defaultParent = '', onClose, onCreated }: Props) {
  const [type, setType] = useState<TicketType>(defaultType);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState<TicketPriority>('Medium');
  const [assignee, setAssignee] = useState<Assignee>({ name: null, type: null });
  const [parentKey, setParentKey] = useState(defaultParent);
  const [suggestion, setSuggestion] = useState<TicketSuggestion>();
  const [picked, setPicked] = useState<TicketArtifact[]>([]);
  const [standards, setStandards] = useState<StandardTag[]>([]);
  const [showAll, setShowAll] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string>();
  const titleRef = useRef<HTMLInputElement>(null);
  const own = useAssignees();
  const { users, agents } = assignees ?? own;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const def = meta.types.find((t) => t.id === type)!;
  const parents = tickets.filter((t) => def.parents.includes(t.type));
  const parentValue = parents.some((p) => p.key === parentKey) ? parentKey : '';

  const generate = async () => {
    setGenerating(true);
    setError(undefined);
    try {
      const s = await ticketService.suggest(projectId, type, description);
      setSuggestion(s);
      if (!title.trim() && s.title) setTitle(s.title);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not generate the AA-RAG suggestions.');
    } finally {
      setGenerating(false);
    }
  };

  const toggle = (a: TicketArtifact) => setPicked((p) => (p.some((x) => x.ref === a.ref && x.title === a.title) ? p.filter((x) => !(x.ref === a.ref && x.title === a.title)) : [...p, a]));
  const isPicked = (a: TicketArtifact) => picked.some((x) => x.ref === a.ref && x.title === a.title);

  const create = async () => {
    if (!title.trim()) return setError('Enter a title.');
    setSaving(true);
    setError(undefined);
    try {
      onCreated(await ticketService.create(projectId, { type, title: title.trim(), description, priority, assignee: assignee.name, assigneeType: assignee.type, parentKey: parentValue || null, artifacts: picked, standards, by: reporter }));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not create the ticket.');
      setSaving(false);
    }
  };

  const artifacts = suggestion ? (showAll ? suggestion.allArtifacts : suggestion.artifacts) : [];
  return (
    <div role="presentation" className={styles.backdrop} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={styles.dialog} role="dialog" aria-modal="true" aria-labelledby="create-ticket-title">
        <div className={styles.dialogHead}>
          <div>
            <h2 id="create-ticket-title">Create Ticket / AAE Generation</h2>
            <p>Create a new ticket and leverage AA-RAG to suggest context and artifacts.</p>
          </div>
          <IconButton icon="x" label="Close" onClick={onClose} />
        </div>
        <div className={styles.dialogBody}>
          <fieldset style={{ border: 0, padding: 0, margin: 0 }}>
            <legend className={styles.sectionTitle}>Issue Type</legend>
            <p className={styles.muted}>Select the type of ticket you are creating.</p>
            <div className={styles.typeGrid} style={{ marginTop: 8 }}>
              {meta.types.map((t) => (
                <label key={t.id} className={cx(styles.typeCard, t.id === type && styles.checked)}>
                  <input type="radio" name="ticket-type" value={t.id} checked={t.id === type} onChange={() => setType(t.id)} aria-label={t.label} />
                  <Badge tone={typeIcon[t.id].tone} className={styles.typeIcon}>
                    <Icon name={typeIcon[t.id].icon} size={16} />
                  </Badge>
                  <span>
                    <span className={styles.typeName}>{t.label}</span>
                    <span className={styles.typeDesc}>{t.description}</span>
                  </span>
                  {t.id === type && <Icon name="check" size={16} />}
                </label>
              ))}
            </div>
          </fieldset>

          <div className={styles.row}>
            <label className={styles.field} style={{ flex: 1, minWidth: 220 }}>
              Parent (optional)
              <select value={parentValue} onChange={(e) => setParentKey(e.target.value)}>
                <option value="">{def.parents.length ? 'None' : 'Top level: no parent'}</option>
                {parents.map((p) => <option key={p.key} value={p.key}>{p.key}: {p.title}</option>)}
              </select>
            </label>
            <label className={styles.field}>
              Priority
              <select value={priority} onChange={(e) => setPriority(e.target.value as TicketPriority)}>
                {meta.priorities.map((p) => <option key={p}>{p}</option>)}
              </select>
            </label>
            <div className={styles.field}>
              <span>Assignee</span>
              <AssigneeSelect label="Assignee" value={assignee} users={users} agents={agents} onChange={setAssignee} className="" />
            </div>
          </div>

          <label className={styles.field}>
            Title *
            <input ref={titleRef} value={title} maxLength={300} onChange={(e) => setTitle(e.target.value)} placeholder="Short summary" />
          </label>
          <label className={styles.field}>
            Description
            <textarea rows={4} value={description} maxLength={20000} onChange={(e) => setDescription(e.target.value)} placeholder="Describe the requirement, change, or issue…" />
          </label>
          <fieldset style={{ border: 0, padding: 0, margin: 0 }}>
            <legend className={styles.sectionTitle}>Standards</legend>
            <p className={styles.muted}>Tag the standards (at a published version) to follow when this ticket is implemented. Their rules are pulled in with the ticket.</p>
            <div style={{ marginTop: 8 }}><StandardsTagger value={standards} onChange={setStandards} /></div>
          </fieldset>
          <div className={styles.ragBar}>
            <p className={styles.muted}><Icon name="info" size={14} /> Tip: be specific about the scope, impacted systems and expected outcomes. AA-RAG analyses your input and suggests context, diagrams, decisions and related artifacts.</p>
            <Button variant="primary" leftIcon="sparkles" onClick={() => void generate()} loading={generating} disabled={!description.trim()}>Generate with AA-RAG</Button>
          </div>

          {suggestion && (
            <section aria-label="AA-RAG preview">
              <h3 className={styles.sectionTitle}>Preview of Suggested Architecture Context &amp; Linked Artifacts <Badge tone="purple">AA-RAG Preview</Badge></h3>
              <div className={styles.preview} style={{ marginTop: 8 }}>
                <div className={styles.previewBox}>
                  <strong>Suggested Architecture Context</strong>
                  <div className={styles.previewRow}>
                    <span>Impacted Systems<small>{suggestion.impactedSystems.length ? suggestion.impactedSystems.map((s) => s.name).join(', ') : 'No matching code found (is a repository scanned?)'}</small></span>
                    {suggestion.impact && <Badge tone={impactTone[suggestion.impact]}>{suggestion.impact} Impact</Badge>}
                  </div>
                  <div className={styles.previewRow}>
                    <span>Technology &amp; Standards<small>{[...suggestion.technology, ...suggestion.standards.map((s) => s.title)].join(', ') || 'None'}</small></span>
                    <Badge tone="blue">Context</Badge>
                  </div>
                </div>
                <div className={styles.previewBox}>
                  <strong>Linked Artifacts (Suggested)</strong>
                  {artifacts.length === 0 && <p className={styles.muted}>No related artifacts found.</p>}
                  {artifacts.map((a) => (
                    <div key={`${a.ref}-${a.title}`} className={styles.previewRow}>
                      <span>{a.title}<small>{a.subtitle}</small></span>
                      <button type="button" className={styles.addBtn} aria-pressed={isPicked(a)} aria-label={`${isPicked(a) ? 'Remove' : 'Link'} ${a.title}`} onClick={() => toggle(a)}>
                        <Icon name={isPicked(a) ? 'check' : 'plus'} size={14} />
                      </button>
                    </div>
                  ))}
                  {suggestion.totalArtifacts > suggestion.artifacts.length && (
                    <Button variant="link" size="sm" onClick={() => setShowAll((v) => !v)}>{showAll ? 'Show fewer' : `View all suggested artifacts (${suggestion.totalArtifacts})`}</Button>
                  )}
                </div>
              </div>
            </section>
          )}
          {error && <p className={styles.error} role="alert">{error}</p>}
        </div>
        <div className={styles.dialogFoot}>
          <span className={styles.muted}>This ticket will be created in the {projectId.toUpperCase()} queue{assignee.name ? ` and assigned to ${assignee.name}` : ''}.</span>
          <div className={styles.row}>
            <Button onClick={onClose}>Cancel</Button>
            <Button variant="primary" leftIcon="plus" onClick={() => void create()} loading={saving}>Create Ticket</Button>
          </div>
        </div>
      </div>
    </div>
  );
}
