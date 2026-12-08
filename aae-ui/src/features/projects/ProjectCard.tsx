import { memo, useState } from 'react';
import { Link } from 'react-router-dom';
import type { Project } from '@/types';
import { Icon } from '@/components/icons/Icon';
import { Badge, IconButton, type Tone } from '@/components/ui';
import { cx, formatDate } from '@/utils/format';
import styles from './ProjectSelectorPage.module.css';

const statusTone: Record<Project['status'], Tone> = { Active: 'green', Maintenance: 'gray', Archived: 'orange' };

interface ProjectCardProps {
  project: Project;
  onSelect: (project: Project) => void;
  /** Offer "Delete project" in the actions menu (project admins). */
  onDelete?: (project: Project) => void;
}

export const ProjectCard = memo(function ProjectCard({ project, onSelect, onDelete }: ProjectCardProps) {
  const [menu, setMenu] = useState(false);
  return (
    <article className={styles.card}>
      <span className={cx(styles.projectIcon, styles[project.accent])} aria-hidden>
        <Icon name={project.icon} size={30} />
      </span>
      <div className={styles.cardBody}>
        <h2 className={styles.cardTitle}>
          <Link to="/requirements" onClick={() => onSelect(project)} className={styles.cardLink}>
            {project.name}
          </Link>
          <Badge tone={project.status === 'Active' && project.accent === 'blue' ? 'blue' : statusTone[project.status]}>{project.status}</Badge>
        </h2>
        <p className={styles.cardDesc}>{project.description}</p>
        <ul className={styles.meta}>
          <li>
            <Icon name="folder" size={16} />
            {project.team}
          </li>
          <li>
            <Icon name="clock" size={16} />
            Last updated: <time dateTime={project.updatedAt}>{formatDate(project.updatedAt)}</time>
          </li>
          <li>
            <Icon name="user" size={16} />
            Updated by: {project.updatedBy}
          </li>
        </ul>
      </div>
      <div className={styles.cardActions}>
        <div className={styles.menuWrap}>
          <IconButton icon="more" label={`More actions for ${project.name}`} aria-haspopup="menu" aria-expanded={menu} onClick={() => setMenu((v) => !v)} />
          {menu && (
            <div role="menu" tabIndex={-1} className={styles.menu} onMouseLeave={() => setMenu(false)}>
              <Link role="menuitem" to="/requirements" onClick={() => onSelect(project)}>Open project</Link>
              {onDelete && <button type="button" role="menuitem" className={styles.menuDanger} onClick={() => { setMenu(false); onDelete(project); }}>Delete project…</button>}
            </div>
          )}
        </div>
        <Icon name="chevronRight" size={20} className={styles.chevron} />
      </div>
    </article>
  );
});
