import { Badge, Button, Card, CardHeader } from '@/components/ui';
import type { StandardTag, TaggedStandard } from '@/types';
import { StandardsTagger } from './StandardsTagger';
import styles from './Tickets.module.css';

interface Props {
  standards: TaggedStandard[];
  canWrite: boolean;
  /** Replaces the tagged standards; resolves true when it was saved. */
  onSave: (next: StandardTag[]) => Promise<unknown>;
}

/** The standards tagged on a ticket, at the tagged version with their rules: what an implementer (or a coding agent via MCP) must follow. */
export function TicketStandards({ standards, canWrite, onSave }: Props) {
  const tags = standards.map((s) => ({ id: s.id, version: s.version }));
  return (
    <Card>
      <CardHeader title={`Standards (${standards.length})`} icon="shield" />
      <p className={styles.muted}>Pulled in, at the tagged version, when this ticket is implemented.</p>
      {standards.map((s) => (
        <details key={s.id} className={styles.standard}>
          <summary>
            <strong>{s.title}</strong> v{s.version} <Badge tone="gray">{s.rules.length} rule{s.rules.length === 1 ? '' : 's'}</Badge>
            {s.outdated && <Badge tone="orange">v{s.latestVersion} available</Badge>}
            {!s.available && <Badge tone="red">version no longer available</Badge>}
          </summary>
          <ul className={styles.list}>
            {s.rules.map((r) => <li key={r.title}><Badge tone={r.level === 'Required' ? 'blue' : 'gray'}>{r.level}</Badge> <strong>{r.title}</strong>{r.description ? `: ${r.description}` : ''}</li>)}
          </ul>
          {canWrite && s.outdated && s.latestVersion && (
            <Button size="sm" onClick={() => void onSave(tags.map((t) => (t.id === s.id ? { ...t, version: s.latestVersion! } : t)))}>Move to v{s.latestVersion}</Button>
          )}
        </details>
      ))}
      <StandardsTagger value={tags} disabled={!canWrite} onChange={(next) => void onSave(next)} />
    </Card>
  );
}
