import { useState } from 'react';
import { settingsService } from '@/services/settingsService';
import { useAsync } from '@/hooks/useAsync';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Card, CardHeader, ErrorState, Spinner } from '@/components/ui';
import type { AccessArea, AccessLevel, AccessRole, AccessView, ProjectMember } from '@/types';
import styles from './Settings.module.css';

const message = (e: unknown, fallback: string) => (e instanceof Error ? e.message : fallback);
type OnView = (v: AccessView) => void;

/** Runs a mutation that returns the refreshed view; keeps the busy/error state of one card. */
function useAction(onView: OnView) {
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<AccessView>, after?: () => void) => {
    setBusy(true);
    setError(undefined);
    try {
      onView(await fn());
      after?.();
    } catch (e) {
      setError(message(e, 'Could not save.'));
    } finally {
      setBusy(false);
    }
  };
  return { run, error, busy };
}

const sel = { padding: '7px 9px', borderRadius: 8, border: '1px solid var(--color-border-strong)', background: 'var(--color-surface)', font: 'inherit' } as const;

function EnforceCard({ view, onView }: { view: AccessView; onView: OnView }) {
  const { run, error, busy } = useAction(onView);
  return (
    <Card>
      <CardHeader title="Access enforcement" icon="shield" subtitle="Off: permissions are informational and everyone can do everything. On: the API refuses requests the signed-in user has no access for." />
      <div className={styles.row}>
        {view.enforce ? <Badge tone="green">Enforced</Badge> : <Badge tone="gray">Not enforced</Badge>}
        <Button size="sm" variant={view.enforce ? 'secondary' : 'primary'} loading={busy} onClick={() => void run(() => settingsService.setEnforce(!view.enforce))}>
          {view.enforce ? 'Turn enforcement off' : 'Turn enforcement on'}
        </Button>
      </div>
      <p className={styles.warn} style={{ marginTop: 10 }}><Icon name="alert" size={16} /> There is no login yet: the caller is identified by the user selected in the top bar (sent as a header), so this is a guard rail and not a security boundary. Platform admins always have full access. Add real authentication before exposing the API.</p>
      {error && <p className={styles.error} role="alert">{error}</p>}
    </Card>
  );
}

function UsersCard({ view, onView }: { view: AccessView; onView: OnView }) {
  const { run, error, busy } = useAction(onView);
  const [form, setForm] = useState({ name: '', email: '', title: '', platformAdmin: false });
  return (
    <Card>
      <CardHeader title="Users" icon="users" subtitle="Platform admins manage Settings and every project. Inactive users cannot sign in or be assigned work." />
      <table className={styles.table}>
        <thead><tr><th>User</th><th>Title</th><th>Platform admin</th><th>Active</th></tr></thead>
        <tbody>
          {view.users.map((u) => (
            <tr key={u.id}>
              <td><strong>{u.name}</strong><p className={styles.muted}>{u.email}</p></td>
              <td>{u.title}</td>
              <td><input type="checkbox" aria-label={`${u.name} is a platform admin`} checked={u.platformAdmin} disabled={busy} onChange={(e) => void run(() => settingsService.updateUser(u.id, { platformAdmin: e.target.checked }))} /></td>
              <td><input type="checkbox" aria-label={`${u.name} is active`} checked={u.active} disabled={busy} onChange={(e) => void run(() => settingsService.updateUser(u.id, { active: e.target.checked }))} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className={styles.row} style={{ marginTop: 12 }}>
        <label className={styles.field}>Name<input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
        <label className={styles.field}>Email<input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
        <label className={styles.field}>Title<input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></label>
        <label className={styles.field}><span>Platform admin</span><input type="checkbox" checked={form.platformAdmin} onChange={(e) => setForm({ ...form, platformAdmin: e.target.checked })} /></label>
        <Button size="sm" variant="primary" leftIcon="plus" disabled={!form.name.trim() || !form.email.trim()} loading={busy} onClick={() => void run(() => settingsService.createUser(form), () => setForm({ name: '', email: '', title: '', platformAdmin: false }))}>Add user</Button>
      </div>
      {error && <p className={styles.error} role="alert">{error}</p>}
    </Card>
  );
}

function GroupsCard({ view, onView }: { view: AccessView; onView: OnView }) {
  const { run, error, busy } = useAction(onView);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [draft, setDraft] = useState<Record<string, string[]>>({});
  const active = view.users.filter((u) => u.active);
  return (
    <Card>
      <CardHeader title="Groups" icon="users" subtitle="Give a team the same access to a project at once. A user gets the highest level from their own and their groups' grants." />
      {view.groups.length === 0 && <p className={styles.muted}>No groups yet.</p>}
      {view.groups.map((g) => {
        const members = draft[g.id] ?? g.memberIds;
        const dirty = members.slice().sort().join() !== g.memberIds.slice().sort().join();
        return (
          <fieldset key={g.id} className={styles.provider} style={{ marginBottom: 10 }} aria-label={`Group ${g.name}`}>
            <div className={styles.providerHead}>
              <h3 className={styles.providerName}>{g.name}</h3>
              <Button size="sm" variant="ghost" disabled={busy} aria-label={`Delete group ${g.name}`} onClick={() => void run(() => settingsService.deleteGroup(g.id))}>Delete</Button>
            </div>
            {g.description && <p className={styles.muted}>{g.description}</p>}
            <div className={styles.row}>
              {active.map((u) => (
                <label key={u.id} style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 13 }}>
                  <input type="checkbox" checked={members.includes(u.id)} onChange={(e) => setDraft({ ...draft, [g.id]: e.target.checked ? [...members, u.id] : members.filter((x) => x !== u.id) })} /> {u.name}
                </label>
              ))}
            </div>
            <div><Button size="sm" variant="primary" disabled={!dirty} loading={busy} aria-label={`Save members of ${g.name}`} onClick={() => void run(() => settingsService.setGroupMembers(g.id, members), () => setDraft((d) => { const next = { ...d }; delete next[g.id]; return next; }))}>Save members</Button></div>
          </fieldset>
        );
      })}
      <div className={styles.row}>
        <label className={styles.field}>Group name<input value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label className={styles.field} style={{ flex: 1 }}>Description<input value={description} onChange={(e) => setDescription(e.target.value)} /></label>
        <Button size="sm" variant="primary" leftIcon="plus" disabled={!name.trim()} loading={busy} onClick={() => void run(() => settingsService.createGroup({ name, description }), () => { setName(''); setDescription(''); })}>Add group</Button>
      </div>
      {error && <p className={styles.error} role="alert">{error}</p>}
    </Card>
  );
}

const AREAS: AccessArea[] = ['tickets', 'requirements', 'repositories', 'architecture'];
const LEVEL_LABEL: Record<AccessLevel, string> = { none: 'No access', read: 'Read only', write: 'Read & write' };

function MemberRow({ m, view, projectId, onView }: { m: ProjectMember; view: AccessView; projectId: string; onView: OnView }) {
  const { run, error, busy } = useAction(onView);
  const [draft, setDraft] = useState<{ role: AccessRole; access: Record<AccessArea, AccessLevel> }>();
  const cur = draft ?? { role: m.role, access: m.access };
  const custom = cur.role === 'custom';
  const dirty = cur.role !== m.role || (custom && AREAS.some((a) => cur.access[a] !== m.access[a]));
  const presetAccess = (role: AccessRole, from: Record<AccessArea, AccessLevel>) => (role === 'custom' ? from : (Object.fromEntries(AREAS.map((a) => [a, role === 'viewer' ? 'read' : 'write'])) as Record<AccessArea, AccessLevel>));
  return (
    <tr>
      <td><span className={styles.row} style={{ alignItems: 'center' }}><Icon name={m.subjectType === 'group' ? 'users' : 'user'} size={15} /> <strong>{m.name}</strong> {m.subjectType === 'group' && <Badge tone="gray">group</Badge>}</span></td>
      <td>
        <select style={sel} aria-label={`Role of ${m.name}`} value={cur.role} onChange={(e) => { const role = e.target.value as AccessRole; setDraft({ role, access: presetAccess(role, cur.access) }); }}>
          {(Object.keys(view.roles) as AccessRole[]).map((r) => <option key={r} value={r}>{view.roles[r]}</option>)}
        </select>
      </td>
      {AREAS.map((a) => (
        <td key={a}>
          <select style={sel} aria-label={`${view.areas[a]} access of ${m.name}`} disabled={!custom} value={cur.access[a]} onChange={(e) => setDraft({ role: 'custom', access: { ...cur.access, [a]: e.target.value as AccessLevel } })}>
            {view.levels.map((l) => <option key={l} value={l}>{LEVEL_LABEL[l]}</option>)}
          </select>
        </td>
      ))}
      <td>
        <div className={styles.row}>
          <Button size="sm" variant="primary" disabled={!dirty} loading={busy} aria-label={`Save ${m.name}`} onClick={() => void run(() => settingsService.setMember(projectId, { subjectType: m.subjectType, subjectId: m.subjectId, role: cur.role, access: custom ? cur.access : undefined }), () => setDraft(undefined))}>Save</Button>
          <Button size="sm" variant="ghost" disabled={busy} aria-label={`Remove ${m.name}`} onClick={() => void run(() => settingsService.removeMember(projectId, m.subjectType, m.subjectId))}>Remove</Button>
        </div>
        {error && <p className={styles.bad} role="alert">{error}</p>}
      </td>
    </tr>
  );
}

function ProjectAccessCard({ view, onView }: { view: AccessView; onView: OnView }) {
  const { run, error, busy } = useAction(onView);
  const [pid, setPid] = useState<string>();
  const project = view.projects.find((p) => p.id === pid) ?? view.projects[0];
  const [add, setAdd] = useState<{ type: 'user' | 'group'; subject: string; role: AccessRole }>({ type: 'user', subject: '', role: 'contributor' });
  if (!project) return <Card><CardHeader title="Project access" icon="folder" /><p className={styles.muted}>No projects to manage.</p></Card>;
  const taken = new Set(project.members.map((m) => `${m.subjectType}:${m.subjectId}`));
  const options = (add.type === 'user' ? view.users.filter((u) => u.active).map((u) => ({ id: u.id, name: u.name })) : view.groups.map((g) => ({ id: g.id, name: g.name }))).filter((o) => !taken.has(`${add.type}:${o.id}`));
  return (
    <Card>
      <CardHeader
        title="Project access"
        icon="folder"
        subtitle="Project admins manage a project's members. Everyone else gets read, read & write or no access to each area."
        actions={
          <select style={sel} aria-label="Project" value={project.id} onChange={(e) => setPid(e.target.value)}>
            {view.projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        }
      />
      <table className={styles.table}>
        <thead><tr><th>Member</th><th>Role</th>{AREAS.map((a) => <th key={a}>{view.areas[a]}</th>)}<th><span className="sr-only">Actions</span></th></tr></thead>
        <tbody>
          {project.members.length === 0 && <tr><td colSpan={7} className={styles.muted}>No one has been given access yet. Platform admins always have access.</td></tr>}
          {project.members.map((m) => <MemberRow key={`${project.id}-${m.subjectType}-${m.subjectId}-${m.role}-${JSON.stringify(m.access)}`} m={m} view={view} projectId={project.id} onView={onView} />)}
        </tbody>
      </table>
      <div className={styles.row} style={{ marginTop: 12 }}>
        <label className={styles.field}>Add
          <select style={sel} aria-label="Member type" value={add.type} onChange={(e) => setAdd({ ...add, type: e.target.value as 'user' | 'group', subject: '' })}>
            <option value="user">User</option><option value="group">Group</option>
          </select>
        </label>
        <label className={styles.field}>Who
          <select style={sel} aria-label="Member" value={add.subject} onChange={(e) => setAdd({ ...add, subject: e.target.value })}>
            <option value="">Select…</option>
            {options.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
          </select>
        </label>
        <label className={styles.field}>Role
          <select style={sel} aria-label="New member role" value={add.role} onChange={(e) => setAdd({ ...add, role: e.target.value as AccessRole })}>
            {(Object.keys(view.roles) as AccessRole[]).filter((r) => r !== 'custom').map((r) => <option key={r} value={r}>{view.roles[r]}</option>)}
          </select>
        </label>
        <Button size="sm" variant="primary" leftIcon="plus" disabled={!add.subject} loading={busy} onClick={() => void run(() => settingsService.setMember(project.id, { subjectType: add.type, subjectId: add.subject, role: add.role }), () => setAdd({ ...add, subject: '' }))}>Add to project</Button>
      </div>
      <p className={styles.muted} style={{ marginTop: 6 }}>Choose <em>Custom</em> on a member afterwards to set the access per area.</p>
      {error && <p className={styles.error} role="alert">{error}</p>}
    </Card>
  );
}

export function AccessTab() {
  const load = useAsync(() => settingsService.access(), []);
  const [override, setOverride] = useState<AccessView>();
  const view = override ?? load.data;
  if (load.error && !view) return <ErrorState message={load.error.message} onRetry={load.reload} />;
  if (!view) return <Spinner label="Loading access settings" />;
  return (
    <div className={styles.stack}>
      {view.canManageGlobal && <EnforceCard view={view} onView={setOverride} />}
      {view.canManageGlobal && <UsersCard view={view} onView={setOverride} />}
      {view.canManageGlobal && <GroupsCard view={view} onView={setOverride} />}
      <ProjectAccessCard view={view} onView={setOverride} />
    </div>
  );
}
