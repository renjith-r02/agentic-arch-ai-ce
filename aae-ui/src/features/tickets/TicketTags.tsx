import { useState, type FormEvent } from 'react';
import { Badge, Button } from '@/components/ui';
import styles from './TicketTags.module.css';

type TicketTagsProps = {
  tags: string[];
  canEdit: boolean;
  onChange: (tags: string[]) => Promise<unknown> | void;
};

const SUGGESTIONS = ['sprint:', 'release:'];
const isAuto = (tag: string) => tag.startsWith('layer:');
const tagTone = (tag: string) => (tag === 'layer:ui' ? 'purple' : tag === 'layer:service' ? 'teal' : 'gray');

/** The tags of a ticket: automatic ones from the analysis (layer:ui, layer:service) and custom ones such as sprint:24 or release:2026-12-15. */
export function TicketTags({ tags, canEdit, onChange }: TicketTagsProps) {
  const [draft, setDraft] = useState('');
  const value = draft.trim();
  const isDuplicate = tags.some((t) => t.toLowerCase() === value.toLowerCase());

  const handleAdd = async (e: FormEvent) => {
    e.preventDefault();
    if (!value || isDuplicate) return;
    await onChange([...tags, value]);
    setDraft('');
  };

  return (
    <div className={styles.tags}>
      <ul className={styles.list} aria-label="Tags">
        {tags.length === 0 && <li className={styles.none}>None</li>}
        {tags.map((tag) => (
          <li key={tag}>
            <Badge tone={tagTone(tag)} title={isAuto(tag) ? 'Added automatically by the analysis' : undefined}>{tag}</Badge>
            {canEdit && (
              <button type="button" className={styles.remove} aria-label={`Remove tag ${tag}`} onClick={() => void onChange(tags.filter((t) => t !== tag))}>×</button>
            )}
          </li>
        ))}
      </ul>
      {canEdit && (
        <form className={styles.add} onSubmit={(e) => void handleAdd(e)}>
          <input aria-label="Add tag" list="ticket-tag-suggestions" placeholder="sprint:24 or release:2026-12-15" maxLength={50} value={draft} onChange={(e) => setDraft(e.target.value)} />
          <datalist id="ticket-tag-suggestions">{SUGGESTIONS.map((s) => <option key={s} value={s} />)}</datalist>
          <Button size="sm" type="submit" disabled={!value || isDuplicate}>Add</Button>
        </form>
      )}
    </div>
  );
}
