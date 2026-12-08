import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ticketService } from '@/services/ticketService';
import { useAsync } from '@/hooks/useAsync';
import { useCan } from '@/app/useCan';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSession } from '@/app/SessionContext';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Card, CardHeader, ErrorState, Spinner } from '@/components/ui';
import type { TicketDetail, TicketLinkType, TicketPriority, TicketStatus } from '@/types';
import { formatDateTime } from '@/utils/format';
import { AssigneeSelect, useAssignees } from './AssigneeSelect';
import { CreateTicketDialog } from './CreateTicketDialog';
import { AssigneeLabel, PriorityBadge, StatusBadge, TypeLabel } from './TicketBits';
import { statusLabel } from './ticketMeta';
import { TicketAnalysis } from './TicketAnalysis';
import { TicketStandards } from './TicketStandards';
import { TicketTags } from './TicketTags';
import styles from './Tickets.module.css';

export default function TicketDetailPage() {
  const { key = '' } = useParams();
  useDocumentTitle(key);
  const { currentProject, projectsError, refreshProjects, user } = useSession();
  const navigate = useNavigate();
  const projectId = currentProject?.id;
  const detail = useAsync(() => (projectId ? ticketService.get(projectId, key) : Promise.resolve(undefined)), [projectId, key]);
  const meta = useAsync(() => (projectId ? ticketService.meta(projectId) : Promise.resolve(undefined)), [projectId]);
  const all = useAsync(() => (projectId ? ticketService.list(projectId) : Promise.resolve([])), [projectId, key]);
  const assignees = useAssignees();
  const canWrite = useCan('tickets');
  const [error, setError] = useState<string>();
  const [editing, setEditing] = useState<{ title: string; description: string }>();
  const [comment, setComment] = useState('');
  const [linkKey, setLinkKey] = useState('');
  const [linkType, setLinkType] = useState<TicketLinkType>('relates to');
  const [adding, setAdding] = useState(false);

  if (!currentProject) return <ErrorState message={projectsError ?? 'Select a project first.'} onRetry={() => void refreshProjects()} />;
  if (detail.error) return <ErrorState message={detail.error.message} onRetry={detail.reload} />;
  if (!detail.data || !meta.data) return <Spinner label="Loading ticket" />;
  const t: TicketDetail = detail.data;
  const pid = currentProject.id;

  const run = async (fn: () => Promise<unknown>) => {
    setError(undefined);
    try {
      await fn();
      detail.reload();
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The change could not be saved.');
      return false;
    }
  };
  const patch = (p: Parameters<typeof ticketService.update>[2]) => run(() => ticketService.update(pid, t.key, { ...p, by: user.name }));
  const others = (all.data ?? []).filter((x) => x.key !== t.key);
  const canAddChild = t.type !== 'task' && t.type !== 'bug'; // only the AAE intermediate types take child Tasks

  return (
    <>
      <nav className={styles.crumbs} aria-label="Breadcrumb">
        <Link to="/tickets">Tickets</Link> / {t.parent && <><Link to={`/tickets/${encodeURIComponent(t.parent.key)}`}>{t.parent.key}</Link> / </>}<strong>{t.key}</strong>
      </nav>
      <div className={styles.titleRow}>
        {editing ? (
          <label className={styles.field} style={{ flex: 1 }}>
            Title
            <input value={editing.title} onChange={(e) => setEditing({ ...editing, title: e.target.value })} maxLength={300} />
          </label>
        ) : (
          <h1 style={{ margin: 0, fontSize: 22 }}>{t.title}</h1>
        )}
        <TypeLabel type={t.type} />
        <StatusBadge status={t.status} />
      </div>
      {error && <p className={styles.error} role="alert" style={{ marginTop: 12 }}>{error}</p>}

      <div className={styles.detail} style={{ marginTop: 16 }}>
        <div className={styles.stack}>
          <Card>
            <CardHeader
              title="Description"
              icon="file"
              actions={editing ? (
                <div className={styles.row}>
                  <Button size="sm" onClick={() => setEditing(undefined)}>Cancel</Button>
                  <Button size="sm" variant="primary" leftIcon="check" onClick={async () => { if (await patch(editing)) setEditing(undefined); }}>Save</Button>
                </div>
              ) : canWrite && <Button size="sm" leftIcon="edit" onClick={() => setEditing({ title: t.title, description: t.description })}>Edit</Button>}
            />
            {editing ? (
              <label className={styles.field}>
                Description
                <textarea rows={8} value={editing.description} maxLength={20000} onChange={(e) => setEditing({ ...editing, description: e.target.value })} />
              </label>
            ) : (
              <p className={styles.description}>{t.description || <span className={styles.muted}>No description.</span>}</p>
            )}
            {t.source.kind === 'brief' && <p className={styles.muted} style={{ marginTop: 10 }}><Icon name="sparkles" size={14} /> Generated from the implementation brief v{t.source.briefVersion ?? ''} of the requirement analysis.</p>}
          </Card>

          {(t.type === 'task' || t.type === 'bug') && (
            <TicketAnalysis projectId={pid} ticket={t} canWrite={canWrite} onAnalyzed={detail.reload}
              onSaveAsComment={(md) => run(() => ticketService.comment(pid, t.key, `${`Analysis of ${t.key}\n\n${md}`.slice(0, 7900)}`, user.name))} />
          )}
          <Card>
            <CardHeader
              title={`Child tickets (${t.children.length})`}
              icon="list"
              actions={canWrite && canAddChild && <Button size="sm" leftIcon="plus" onClick={() => setAdding(true)}>Add task</Button>}
            />
            {t.children.length === 0 ? <p className={styles.muted}>No child tickets.</p> : (
              <ul className={styles.list}>
                {t.children.map((c) => (
                  <li key={c.key}>
                    <Link to={`/tickets/${encodeURIComponent(c.key)}`} className={styles.keyLink}>{c.key}</Link>
                    <span className={styles.grow}>{c.title}</span>
                    <TypeLabel type={c.type} /><AssigneeLabel name={c.assignee} type={c.assigneeType} /><PriorityBadge priority={c.priority} /><StatusBadge status={c.status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <TicketStandards standards={t.standards} canWrite={canWrite} onSave={(next) => patch({ standards: next })} />

          <Card>
            <CardHeader title="Linked tickets" icon="link" />
            {t.links.length === 0 && <p className={styles.muted}>No links.</p>}
            <ul className={styles.list}>
              {t.links.map((l) => (
                <li key={`${l.type}-${l.key}`}>
                  <span className={styles.muted}>{l.type}</span>
                  <Link to={`/tickets/${encodeURIComponent(l.key)}`} className={styles.keyLink}>{l.key}</Link>
                  <span className={styles.grow}>{l.title}</span>
                  <StatusBadge status={l.status} />
                  <Button size="sm" variant="ghost" aria-label={`Remove link to ${l.key}`} onClick={() => void run(() => ticketService.unlink(pid, t.key, l.key))}>Remove</Button>
                </li>
              ))}
            </ul>
            <div className={styles.row} style={{ marginTop: 10 }}>
              <select className={styles.select} aria-label="Link type" value={linkType} onChange={(e) => setLinkType(e.target.value as TicketLinkType)}>
                {meta.data.linkTypes.map((l) => <option key={l}>{l}</option>)}
              </select>
              <select className={styles.select} aria-label="Ticket to link" value={linkKey} onChange={(e) => setLinkKey(e.target.value)}>
                <option value="">Select a ticket…</option>
                {others.map((o) => <option key={o.key} value={o.key}>{o.key}: {o.title}</option>)}
              </select>
              <Button size="sm" disabled={!linkKey} onClick={async () => { if (await run(() => ticketService.link(pid, t.key, linkKey, linkType, user.name))) setLinkKey(''); }}>Link</Button>
            </div>
          </Card>

          {t.artifacts.length > 0 && (
            <Card>
              <CardHeader title="Linked artifacts" icon="layers" />
              <ul className={styles.list}>
                {t.artifacts.map((a) => (
                  <li key={`${a.ref}-${a.title}`}>
                    <Badge tone="blue">{a.kind}</Badge>
                    <span className={styles.grow}>{a.title}{a.subtitle && <span className={styles.muted}> · {a.subtitle}</span>}</span>
                    {a.ref.startsWith('/') ? <Link to={a.ref}>Open</Link> : <Link to={`/tickets/${encodeURIComponent(a.ref)}`}>Open</Link>}
                  </li>
                ))}
              </ul>
            </Card>
          )}

          <Card>
            <CardHeader title={`Comments (${t.comments.length})`} icon="edit" />
            {t.comments.map((c) => (
              <div key={c.id} className={styles.comment}>
                <strong>{c.author}</strong> <span className={styles.muted}>{formatDateTime(c.createdAt)}</span>
                <p>{c.body}</p>
              </div>
            ))}
            <div className={styles.field} style={{ marginTop: 10 }}>
              <label htmlFor="new-comment">Add a comment</label>
              <textarea id="new-comment" disabled={!canWrite} rows={3} value={comment} maxLength={8000} onChange={(e) => setComment(e.target.value)} />
              <div><Button size="sm" variant="primary" disabled={!canWrite || !comment.trim()} onClick={async () => { if (await run(() => ticketService.comment(pid, t.key, comment, user.name))) setComment(''); }}>Comment</Button></div>
            </div>
          </Card>

          <Card>
            <CardHeader title="Activity" icon="clock" subtitle="Audit trail of every change" />
            <ul className={styles.list}>
              {t.activity.map((a, i) => (
                <li key={i}><strong>{a.actor}</strong> {a.action}{a.detail && <span className={styles.muted}> · {a.detail}</span>}<span className={styles.muted} style={{ marginLeft: 'auto' }}>{formatDateTime(a.at)}</span></li>
              ))}
            </ul>
          </Card>
        </div>

        <aside className={styles.stack}>
          <Card>
            <CardHeader title="Details" />
            <dl className={styles.kv}>
              <div>
                <dt>Status</dt>
                <dd>
                  <select className={styles.select} disabled={!canWrite} aria-label="Status" value={t.status} onChange={(e) => void run(() => ticketService.transition(pid, t.key, e.target.value as TicketStatus, user.name))}>
                    <option value={t.status}>{statusLabel[t.status]}</option>
                    {t.transitions.map((s) => <option key={s} value={s}>{statusLabel[s]}</option>)}
                  </select>
                </dd>
              </div>
              <div>
                <dt>Priority</dt>
                <dd>
                  <select className={styles.select} disabled={!canWrite} aria-label="Priority" value={t.priority} onChange={(e) => void patch({ priority: e.target.value as TicketPriority })}>
                    {meta.data.priorities.map((p) => <option key={p}>{p}</option>)}
                  </select>
                </dd>
              </div>
              <div>
                <dt>Assignee</dt>
                <dd>
<AssigneeSelect disabled={!canWrite} value={{ name: t.assignee, type: t.assigneeType }} users={assignees.users} agents={assignees.agents} onChange={(a) => void patch({ assignee: a.name, assigneeType: a.type })} />
                </dd>
              </div>
              <div><dt>Reporter</dt><dd>{t.reporter}</dd></div>
              <div><dt>Tags</dt><dd><TicketTags tags={t.labels} canEdit={canWrite} onChange={(labels) => patch({ labels })} /></dd></div>
              <div><dt>Created</dt><dd>{formatDateTime(t.createdAt)}</dd></div>
              <div><dt>Updated</dt><dd>{formatDateTime(t.updatedAt)}</dd></div>
              {t.resolvedAt && <div><dt>Resolved</dt><dd>{formatDateTime(t.resolvedAt)}</dd></div>}
            </dl>
          </Card>
          {canWrite && <Button variant="ghost" onClick={async () => { if (window.confirm(`Delete ${t.key}?`) && (await run(() => ticketService.remove(pid, t.key)))) navigate('/tickets'); }}>Delete ticket</Button>}
        </aside>
      </div>
      {adding && meta.data && (
        <CreateTicketDialog
          projectId={pid}
          meta={meta.data}
          tickets={all.data ?? []}
          reporter={user.name}
          assignees={assignees}
          defaultType="task"
          defaultParent={t.key}
          onClose={() => setAdding(false)}
          onCreated={() => { setAdding(false); detail.reload(); all.reload(); }}
        />
      )}
    </>
  );
}
