import { NavLink } from 'react-router-dom';
import { cx } from '@/utils/format';
import { Icon } from '@/components/icons/Icon';
import { Avatar } from '@/components/ui';
import { useSession } from '@/app/SessionContext';
import { primaryNav } from './navigation';
import { Logo } from './Logo';
import styles from './Sidebar.module.css';

interface SidebarProps {
  open: boolean;
  collapsed: boolean;
  onClose: () => void;
  onToggleCollapse: () => void;
}

export function Sidebar({ open, collapsed, onClose, onToggleCollapse }: SidebarProps) {
  const { user } = useSession();

  return (
    <>
      <div className={cx(styles.backdrop, open && styles.backdropVisible)} onClick={onClose} aria-hidden />
      <aside className={cx(styles.sidebar, open && styles.open, collapsed && styles.collapsed)} aria-label="Main navigation">
        <Logo compact={collapsed} />

        <nav className={styles.nav}>
          <ul>
            {primaryNav.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  onClick={onClose}
                  title={collapsed ? item.label : undefined}
                  className={({ isActive }) => cx(styles.navLink, isActive && styles.active)}
                >
                  <Icon name={item.icon} size={20} />
                  <span className={styles.navLabel}>{item.label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <div className={styles.footer}>
          {!collapsed && (
            <a className={styles.help} href="https://example.com/docs" target="_blank" rel="noreferrer">
              <Icon name="help" size={22} />
              <span>
                <strong>Need help?</strong>
                <span className={styles.helpSub}>
                  Visit our documentation <Icon name="external" size={13} />
                </span>
              </span>
            </a>
          )}

          <button type="button" className={styles.collapseBtn} onClick={onToggleCollapse} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
            <Icon name={collapsed ? 'chevronRight' : 'chevronLeft'} size={18} />
            {!collapsed && <span>Collapse</span>}
          </button>

          <div className={styles.user}>
            <Avatar name={user.name} />
            {!collapsed && (
              <div className={styles.userText}>
                <div className={styles.userName}>{user.name}</div>
                <div className={styles.userMeta}>{user.email}</div>
              </div>
            )}
          </div>
        </div>
      </aside>
    </>
  );
}
