import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ticketService } from '@/services/ticketService';
import { useAsync } from '@/hooks/useAsync';
import { useCan } from '@/app/useCan';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSession } from '@/app/SessionContext';
import { Icon, type IconName } from '@/components/icons/Icon';
import { Button, Card, ErrorState, PageHeader, Spinner } from '@/components/ui';
import type { Ticket, TicketStatus, TicketType } from '@/types';
import { formatDate } from '@/utils/format';
import { CreateTicketDialog } from './CreateTicketDialog';
import { AssigneeSelect, useAssignees } from './AssigneeSelect';
import { PriorityBadge, StatusBadge, TypeLabel } from './TicketBits';
import { statusLabel, typeLabel } from './ticketMeta';
import styles from './Tickets.module.css';

type Queue = 'all' | 'mine' | TicketStatus | `agent:${string}`;
type View = 'list' | 'board';
const QUEUES: TicketStatus[] = ['incoming', 'triaged', 'in-progress', 'awaiting-input', 'done'];
const queueIcon: Record<TicketStatus, IconName> = { incoming: 'clock', triaged: 'list', 'in-progress': 'refresh', 'awaiting-input': 'alert', done: 'check' };

export default function TicketsPage() {
  useDocumentTitle('Tickets');
  const { currentProject, projectsError, refreshProjects, user } = useSession();
  const navigate = useNavigate();
  const projectId = currentProject?.id;
  const meta = useAsync(() => (projectId ? ticketService.meta(projectId) : Promise.resolve(undefined)), [projectId]);
  const list = useAsync(() => (projectId ? ticketService.list(projectId) : Promise.resolve([] as Ticket[])), [projectId]);
  const assignees = useAssignees();
  const canWrite = useCan('tickets');
  const [queue, setQueue] = useState<Queue>('all');
  const [type, setType] = useState<TicketType | ''>('');
  const [search, setSearch] = useState('');
  const [view, setView] = useState<View>('list');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string>();

  const all = useMemo(() => list.data ?? [], [list.data]);
  const counts = useMemo(() => Object.fromEntries(QUEUES.map((s) => [s, all.filter((t) => t.status === s).length])) as Record<TicketStatus, number>, [all]);
  const mineCount = all.filter((t) => t.assignee === user.name && t.status !== 'done').length;
  const rows = useMemo(() => {
    const term = search.trim().toLowerCase();
    return all
      .filter((t) => (queue === 'all' ? true : queue === 'mine' ? t.assignee === user.name && t.status !== 'done' : queue.startsWith('agent:') ? t.assigneeType === 'agent' && t.assignee === queue.slice(6) && t.status !== 'done' : t.status === queue))
      .filter((t) => !type || t.type === type)
      .filter((t) => !term || `${t.key} ${t.title} ${t.description} ${t.labels.join(' ')}`.toLowerCase().includes(term));
  }, [all, queue, type, search, user.name]);
  const titles = useMemo(() => new Map(all.map((t) => [t.key, t])), [all]);

  const assign = async (t: Ticket, a: { name: string | null; type: 'user' | 'agent' | null }) => {
    if (!projectId) return;
    setError(undefined);
    try {
      await ticketService.update(projectId, t.key, { assignee: a.name, assigneeType: a.type, by: user.name });
      list.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not change the assignee.');
    }
  };

  const move = async (t: Ticket, status: TicketStatus) => {
    if (!projectId) return;
    setError(undefined);
    try {
      await ticketService.transition(projectId, t.key, status, user.name);
      list.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not move the ticket.');
    }
  };

  if (!currentProject) return <ErrorState message={projectsError ?? 'Select a project first.'} onRetry={() => void refreshProjects()} />;
  if (list.error || meta.error) return <ErrorState message={(list.error ?? meta.error)!.message} onRetry={() => { list.reload(); meta.reload(); }} />;
  if (!list.data || !meta.data) return <Spinner label="Loading tickets" />;

  const railItem = (id: Queue, label: string, icon: IconName, count?: number) => (
    <button key={id} type="button" className={styles.railItem} aria-current={queue === id} onClick={() => setQueue(id)}>
      <Icon name={icon} size={17} /> {label}
      {count !== undefined && <span className={styles.railCount}>{count}</span>}
    </button>
  );

  return (
    <>
      <PageHeader
        title="Tickets"
        description={`Work items of ${currentProject.name}. The tasks of every analysed requirement's implementation brief are created here automatically.`}
        actions={<Button variant="primary" leftIcon="plus" disabled={!canWrite} title={canWrite ? undefined : 'You have read-only access to tickets in this project'} onClick={() => setCreating(true)}>Create Ticket</Button>}
      />
      <div className={styles.layout}>
        <Card padded={false} className={styles.rail} aria-label="Ticket queues">
          <div className={styles.railGroup}>
            <h2 className={styles.railTitle}>Favorites</h2>
            {railItem('all', 'All Tickets', 'grid', all.length)}
            {railItem('mine', 'My Open Tickets', 'user', mineCount)}
          </div>
          <div className={styles.railGroup}>
            <h2 className={styles.railTitle}>Agents</h2>
            {assignees.agents.filter((a) => a.enabled).map((a) => railItem(`agent:${a.name}`, a.name, 'bot', all.filter((t) => t.assigneeType === 'agent' && t.assignee === a.name && t.status !== 'done').length))}
          </div>
          <div className={styles.railGroup}>
            <h2 className={styles.railTitle}>Queues</h2>
            {QUEUES.map((s) => railItem(s, statusLabel[s], queueIcon[s], counts[s]))}
          </div>
        </Card>

        <Card padded={false}>
          <div className={styles.toolbar}>
            <label className={styles.search}>
              <Icon name="search" size={16} />
              <input type="search" aria-label="Search tickets" placeholder="Search tickets" value={search} onChange={(e) => setSearch(e.target.value)} />
            </label>
            <select className={styles.select} aria-label="Filter by type" value={type} onChange={(e) => setType(e.target.value as TicketType | '')}>
              <option value="">All types</option>
              {meta.data.types.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
            </select>
            <span className={styles.spacer} />
            <div className={styles.row} role="group" aria-label="View">
              <Button size="sm" variant={view === 'list' ? 'primary' : 'secondary'} aria-pressed={view === 'list'} leftIcon="list" onClick={() => setView('list')}>List</Button>
              <Button size="sm" variant={view === 'board' ? 'primary' : 'secondary'} aria-pressed={view === 'board'} leftIcon="grid" onClick={() => setView('board')}>Board</Button>
            </div>
          </div>
          {error && <p className={styles.error} role="alert" style={{ margin: 12 }}>{error}</p>}

          {view === 'list' ? (
            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr><th>Key</th><th>Type</th><th>Title</th><th>Status</th><th>Priority</th><th>Assignee</th><th>Updated</th></tr>
                </thead>
                <tbody>
                  {rows.length === 0 && <tr><td colSpan={7} className={styles.empty}>No tickets here. Create one, or analyse a requirement to generate its tasks.</td></tr>}
                  {rows.map((t) => (
                    <tr key={t.key}>
                      <td><Link className={styles.keyLink} to={`/tickets/${encodeURIComponent(t.key)}`}>{t.key}</Link></td>
                      <td><TypeLabel type={t.type} /></td>
                      <td className={styles.title}>
                        {t.title}
                        {t.parentKey && <div className={styles.indent}>in {t.parentKey}{titles.get(t.parentKey) ? `: ${titles.get(t.parentKey)!.title}` : ''}</div>}
                      </td>
                      <td><StatusBadge status={t.status} /></td>
                      <td><PriorityBadge priority={t.priority} /></td>
                      <td>
                        <AssigneeSelect disabled={!canWrite} label={`Assignee of ${t.key}`} value={{ name: t.assignee, type: t.assigneeType }} users={assignees.users} agents={assignees.agents} onChange={(a) => void assign(t, a)} />
                      </td>
                      <td className={styles.muted}>{formatDate(t.updatedAt)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className={styles.board}>
              {meta.data.statuses.map((s) => (
                <section key={s.id} className={styles.column} aria-label={`${s.label} column`}>
                  <div className={styles.columnHead}><span>{s.label}</span><span className={styles.muted}>{rows.filter((t) => t.status === s.id).length}</span></div>
                  {rows.filter((t) => t.status === s.id).map((t) => (
                    <article key={t.key} className={styles.cardItem}>
                      <Link className={styles.keyLink} to={`/tickets/${encodeURIComponent(t.key)}`}>{t.key}</Link>
                      <span className={styles.cardTitle}>{t.title}</span>
                      <span className={styles.cardMeta}><TypeLabel type={t.type} /><PriorityBadge priority={t.priority} /></span>
                      <select className={styles.select} disabled={!canWrite} aria-label={`Move ${t.key}`} value={t.status} onChange={(e) => void move(t, e.target.value as TicketStatus)}>
                        <option value={t.status}>{statusLabel[t.status]}</option>
                        {s.transitions.map((to) => <option key={to} value={to}>{statusLabel[to]}</option>)}
                      </select>
                    </article>
                  ))}
                </section>
              ))}
            </div>
          )}
        </Card>
      </div>
      <p className={styles.muted} style={{ marginTop: 8 }}>{rows.length} of {all.length} ticket{all.length === 1 ? '' : 's'} · {Object.entries(typeLabel).length} issue types</p>
      {creating && (
        <CreateTicketDialog
          projectId={currentProject.id}
          meta={meta.data}
          tickets={all}
          reporter={user.name}
          assignees={assignees}
          onClose={() => setCreating(false)}
          onCreated={(t) => { setCreating(false); list.reload(); meta.reload(); navigate(`/tickets/${encodeURIComponent(t.key)}`); }}
        />
      )}
    </>
  );
}
