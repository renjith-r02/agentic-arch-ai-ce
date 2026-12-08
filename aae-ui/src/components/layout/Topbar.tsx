import { useNavigate } from 'react-router-dom';
import { Icon } from '@/components/icons/Icon';
import { Avatar, Button, IconButton } from '@/components/ui';
import { useSession } from '@/app/SessionContext';
import styles from './Topbar.module.css';

export function Topbar({ onMenuClick }: { onMenuClick: () => void }) {
  const navigate = useNavigate();
  const { user, users, switchUser, projects, currentProject, setCurrentProject } = useSession();

  return (
    <header className={styles.topbar}>
      <IconButton icon="menu" label="Open navigation" className={styles.menu} onClick={onMenuClick} />

      <div className={styles.projectSwitcher}>
        <Icon name="briefcase" size={18} />
        <label htmlFor="project-switcher" className={styles.switchLabel}>
          Project
        </label>
        <div className={styles.selectWrap}>
          <select
            id="project-switcher"
            value={currentProject?.id ?? ''}
            onChange={(e) => {
              const next = projects.find((p) => p.id === e.target.value);
              if (next) setCurrentProject(next);
            }}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <Icon name="chevronDown" size={16} />
        </div>
      </div>

      <div className={styles.right}>
        <Button variant="primary" leftIcon="plus" onClick={() => navigate('/projects/new')} className={styles.onboard}>
          Onboard New Project
        </Button>
        <IconButton icon="help" label="Help" />
        <span className={styles.bellWrap}>
          <IconButton icon="bell" label="Notifications (1 unread)" />
          <span className={styles.dot} aria-hidden />
        </span>
        <label className={styles.userPick}>
          <span className="sr-only">Signed in as</span>
          <select aria-label="Switch user" value={user.id} onChange={(e) => switchUser(e.target.value)}>
            {users.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
          </select>
        </label>
        <Avatar name={user.name} tone="blue" />
      </div>
    </header>
  );
}
