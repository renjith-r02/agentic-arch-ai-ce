import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { projectService } from '@/services/projectService';
import { settingsService } from '@/services/settingsService';
import type { AccessArea, Me, Project, User } from '@/types';

interface SessionValue {
  /** The developer using this local installation (there is one user and no login). */
  user: User;
  me: Me | undefined;
  /** Kept for the pages that ask: the local user may do everything. */
  can: (area: AccessArea, level?: 'read' | 'write') => boolean;
  projects: Project[];
  currentProject: Project | undefined;
  setCurrentProject: (project: Project) => void;
  refreshProjects: () => Promise<void>;
  /** Set when the project list could not be loaded (e.g. API not running). */
  projectsError: string | undefined;
}

const SessionContext = createContext<SessionValue | null>(null);
const KEY = 'aae.currentProject';
/** Shown until /api/me answers. */
const PLACEHOLDER: User = { id: 'u-local', name: 'You', email: '', role: 'Developer' };

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me>();
  const user = me?.user ?? PLACEHOLDER;
  const [projects, setProjects] = useState<Project[]>([]);
  const [currentId, setCurrentId] = useState<string | undefined>(() => localStorage.getItem(KEY) ?? undefined);
  const [projectsError, setProjectsError] = useState<string>();

  const refreshProjects = useCallback(async () => {
    try {
      setProjects(await projectService.list());
      setProjectsError(undefined);
    } catch (e) {
      setProjectsError(e instanceof Error ? e.message : 'Could not load projects');
    }
  }, []);

  useEffect(() => {
    void settingsService.me().then(setMe).catch(() => undefined);
    void refreshProjects();
  }, [refreshProjects]);

  const currentProject = useMemo(() => projects.find((p) => p.id === currentId) ?? projects[0], [projects, currentId]);
  const setCurrentProject = useCallback((p: Project) => {
    localStorage.setItem(KEY, p.id);
    setCurrentId(p.id);
  }, []);

  const can = useCallback(() => true, []);

  const value = useMemo(
    () => ({ user, me, can, projects, currentProject, setCurrentProject, refreshProjects, projectsError }),
    [user, me, can, projects, currentProject, setCurrentProject, refreshProjects, projectsError],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useSession(): SessionValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error('useSession must be used within <SessionProvider>');
  return ctx;
}
