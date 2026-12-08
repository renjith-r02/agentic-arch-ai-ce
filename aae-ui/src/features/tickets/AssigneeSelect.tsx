import { ticketService } from '@/services/ticketService';
import { projectService } from '@/services/projectService';
import { useAsync } from '@/hooks/useAsync';
import type { Agent } from '@/types';
import styles from './Tickets.module.css';

export interface Assignee {
  name: string | null;
  type: 'user' | 'agent' | null;
}

/** People and AI agents a ticket can be assigned to. */
export function useAssignees() {
  const users = useAsync(() => projectService.getOnboardingOptions().then((o) => o.users.map((u) => u.name)), []);
  const agents = useAsync(() => ticketService.agents(), []);
  return { users: users.data ?? [], agents: agents.data ?? ([] as Agent[]) };
}

/** One dropdown with Users and Agents groups; picking "Unassigned" clears the assignee. */
export function AssigneeSelect({ value, users, agents, onChange, label = 'Assignee', className = styles.select, disabled }: {
  value: Assignee;
  users: string[];
  agents: Agent[];
  onChange: (a: Assignee) => void;
  label?: string;
  className?: string;
  disabled?: boolean;
}) {
  const current = value.name && value.type ? `${value.type}:${value.name}` : '';
  const hasUser = users.includes(value.name ?? '');
  const hasAgent = agents.some((a) => a.name === value.name && a.enabled);
  return (
    <select
      className={className}
      aria-label={label}
      disabled={disabled}
      value={current}
      onChange={(e) => {
        const v = e.target.value;
        if (!v) return onChange({ name: null, type: null });
        const i = v.indexOf(':');
        onChange({ type: v.slice(0, i) as 'user' | 'agent', name: v.slice(i + 1) });
      }}
    >
      <option value="">Unassigned</option>
      {value.name && value.type === 'user' && !hasUser && <option value={current}>{value.name}</option>}
      {value.name && value.type === 'agent' && !hasAgent && <option value={current}>{value.name} (disabled)</option>}
      <optgroup label="Users">{users.map((u) => <option key={u} value={`user:${u}`}>{u}</option>)}</optgroup>
      <optgroup label="Agents">{agents.filter((a) => a.enabled).map((a) => <option key={a.id} value={`agent:${a.name}`}>{a.name}</option>)}</optgroup>
    </select>
  );
}
