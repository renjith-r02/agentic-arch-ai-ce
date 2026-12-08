import { useCallback, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { projectService, type ProjectQuery } from '@/services/projectService';
import { useAsync } from '@/hooks/useAsync';
import { useDebouncedValue } from '@/hooks/useDebouncedValue';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSession } from '@/app/SessionContext';
import { Icon } from '@/components/icons/Icon';
import { Button, ErrorState, IconButton, PageHeader, Spinner } from '@/components/ui';
import type { Project } from '@/types';
import { DeleteProjectDialog } from './DeleteProjectDialog';
import { ProjectCard } from './ProjectCard';
import styles from './ProjectSelectorPage.module.css';

const PAGE_SIZE = 5;

export default function ProjectSelectorPage() {
  useDocumentTitle('Projects');
  const navigate = useNavigate();
  const location = useLocation();
  const nav = location.state as { created?: string; repositories?: number; scanning?: number; warnings?: string[] } | null;
  const created = nav?.created;
  const { setCurrentProject, refreshProjects, me } = useSession();
  const [deleting, setDeleting] = useState<Project>();
  const [deletedName, setDeletedName] = useState<string>();
  // Project admins (and platform admins) can delete; while access enforcement is off everyone can.
  const canDelete = (p: Project) => !me?.enforce || me.platformAdmin || Boolean(me.projects[p.id]?.admin);

  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<NonNullable<ProjectQuery['status']>>('All');
  const [sortBy, setSortBy] = useState<NonNullable<ProjectQuery['sortBy']>>('updatedAt');
  const [direction, setDirection] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebouncedValue(search);

  const { data: projects = [], loading, error, reload } = useAsync(
    () => projectService.list({ search: debouncedSearch, status, sortBy, direction }),
    [debouncedSearch, status, sortBy, direction],
  );

  const pageCount = Math.max(1, Math.ceil(projects.length / PAGE_SIZE));
  const currentPage = Math.min(page, pageCount);
  const visible = projects.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);
  const from = projects.length ? (currentPage - 1) * PAGE_SIZE + 1 : 0;
  const to = (currentPage - 1) * PAGE_SIZE + visible.length;

  const handleSelect = useCallback((project: Project) => setCurrentProject(project), [setCurrentProject]);

  return (
    <>
      <PageHeader
        title="Project Selector"
        description="Select a project to manage or onboard a new one."
        actions={
          <Button variant="primary" size="lg" leftIcon="plus" onClick={() => navigate('/projects/new')}>
            Onboard New Project
          </Button>
        }
      />

      {deletedName && (
        <p className={styles.banner} role="status">
          <Icon name="checkCircle" size={18} /> Project “{deletedName}” and everything linked to it was deleted.
        </p>
      )}
      {created && (
        <p className={styles.banner} role="status">
          <Icon name="checkCircle" size={18} /> Project “{created}” was created successfully.
          {nav?.repositories ? ` ${nav.repositories} repositor${nav.repositories === 1 ? 'y' : 'ies'} onboarded (.aae-repo.config written).` : ''}
          {nav?.scanning ? ' Scanning into the code graph — follow progress on the Repositories page.' : ''}
          {nav?.warnings?.length ? ` ${nav.warnings.join(' ')}` : ''}
        </p>
      )}

      <div className={styles.toolbar} role="search">
        <label className={styles.search}>
          <Icon name="search" size={18} />
          <span className="sr-only">Search projects</span>
          <input
            type="search"
            placeholder="Search projects..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </label>
        <label className={styles.selectBox}>
          <span className="sr-only">Filter by status</span>
          <select value={status} onChange={(e) => setStatus(e.target.value as typeof status)}>
            <option value="All">All Status</option>
            <option value="Active">Active</option>
            <option value="Maintenance">Maintenance</option>
            <option value="Archived">Archived</option>
          </select>
          <Icon name="chevronDown" size={16} />
        </label>
        <label className={styles.selectBox}>
          <span className="sr-only">Sort by</span>
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value as typeof sortBy)}>
            <option value="updatedAt">Last Updated</option>
            <option value="name">Name</option>
          </select>
          <Icon name="chevronDown" size={16} />
        </label>
        <IconButton
          bordered
          icon="arrowUpDown"
          label={`Sort ${direction === 'desc' ? 'ascending' : 'descending'}`}
          onClick={() => setDirection((d) => (d === 'desc' ? 'asc' : 'desc'))}
          className={styles.sortBtn}
        />
      </div>

      {error ? (
        <ErrorState message="Could not load projects." onRetry={reload} />
      ) : loading && !projects.length ? (
        <Spinner label="Loading projects" />
      ) : visible.length === 0 ? (
        <div className={styles.empty}>
          <Icon name="folder" size={32} />
          <p>No projects match your filters.</p>
        </div>
      ) : (
        <div className={styles.list} aria-busy={loading}>
          {visible.map((p) => (
            <ProjectCard key={p.id} project={p} onSelect={handleSelect} onDelete={canDelete(p) ? setDeleting : undefined} />
          ))}
        </div>
      )}

      {deleting && (
        <DeleteProjectDialog
          project={deleting}
          onClose={() => setDeleting(undefined)}
          onDeleted={(name) => {
            setDeleting(undefined);
            setDeletedName(name);
            reload();
            void refreshProjects();
          }}
        />
      )}

      <footer className={styles.pagination}>
        <span aria-live="polite">
          Showing {from} to {to} of {projects.length} projects
        </span>
        <nav aria-label="Pagination" className={styles.pager}>
          <IconButton bordered icon="chevronLeft" label="Previous page" disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)} />
          {Array.from({ length: pageCount }, (_, i) => i + 1).map((n) => (
            <button key={n} type="button" className={n === currentPage ? styles.pageActive : styles.pageBtn} aria-current={n === currentPage ? 'page' : undefined} onClick={() => setPage(n)}>
              {n}
            </button>
          ))}
          <IconButton bordered icon="chevronRight" label="Next page" disabled={currentPage === pageCount} onClick={() => setPage(currentPage + 1)} />
        </nav>
      </footer>
    </>
  );
}
