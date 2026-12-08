import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { users as fallbackUsers } from '@/data/mockData';
import { projectService } from '@/services/projectService';
import { settingsService } from '@/services/settingsService';
import { setActingUser } from '@/services/http';
import type { AccessArea, Me, Project, User } from '@/types';

interface SessionValue {
  user: User;
  /** People you can act as (there is no login yet). */
  users: User[];
  switchUser: (id: string) => void;
  /** What the signed-in user may do; undefined until loaded. */
  me: Me | undefined;
  /** Whether the user may read / write an area of the current project. Always true while access enforcement is off or unknown. */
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
const USER_KEY = 'aae.user';

export function SessionProvider({ children }: { children: ReactNode }) {
  // In a real app the user comes from your auth provider; for now anyone in the directory can be selected.
  const [users, setUsers] = useState<User[]>(fallbackUsers);
  const [userId, setUserId] = useState<string>(() => localStorage.getItem(USER_KEY) ?? fallbackUsers[0]!.id);
  const [me, setMe] = useState<Me>();
  setActingUser(userId);
  const user = users.find((u) => u.id === userId) ?? users[0]!;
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
    void projectService.getOnboardingOptions().then((o) => o.users.length && setUsers(o.users)).catch(() => undefined);
  }, []);

  useEffect(() => {
    setMe(undefined);
    void settingsService.me().then(setMe).catch(() => undefined);
    void refreshProjects();
  }, [refreshProjects, userId]);

  const switchUser = useCallback((id: string) => {
    localStorage.setItem(USER_KEY, id);
    setActingUser(id);
    setUserId(id);
  }, []);

  const currentProject = useMemo(() => projects.find((p) => p.id === currentId) ?? projects[0], [projects, currentId]);
  const setCurrentProject = useCallback((p: Project) => {
    localStorage.setItem(KEY, p.id);
    setCurrentId(p.id);
  }, []);

  const can = useCallback(
    (area: AccessArea, level: 'read' | 'write' = 'write') => {
      if (!me?.enforce || !currentProject) return true;
      const grant = me.projects[currentProject.id]?.access[area] ?? 'none';
      return grant === 'write' || (grant === 'read' && level === 'read');
    },
    [me, currentProject],
  );

  const value = useMemo(
    () => ({ user, users, switchUser, me, can, projects, currentProject, setCurrentProject, refreshProjects, projectsError }),
    [user, users, switchUser, me, can, projects, currentProject, setCurrentProject, refreshProjects, projectsError],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useSession(): SessionValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error('useSession must be used within <SessionProvider>');
  return ctx;
}
