import { useState } from 'react';
import { codingAgentService } from '@/services/codingAgentService';
import { useAsync } from '@/hooks/useAsync';
import { useSession } from '@/app/SessionContext';
import { ErrorState, Spinner } from '@/components/ui';
import { AgentSetupFiles } from './AgentSetupFiles';
import { CodingAgentList } from './CodingAgentList';
import { ProjectAgents } from './ProjectAgents';
import styles from './Settings.module.css';

/** Settings > Coding agents: the agents, the ones each project supports, and the files to set a repository up for them. */
export function CodingAgentsTab() {
  const { projects, currentProject, user } = useSession();
  const agents = useAsync(() => codingAgentService.list(), []);
  const [chosenId, setChosenId] = useState<string>();
  const [version, setVersion] = useState(0);
  const project = projects.find((p) => p.id === chosenId) ?? currentProject;

  if (agents.error) return <ErrorState message={agents.error.message} onRetry={agents.reload} />;
  if (!agents.data) return <Spinner label="Loading coding agents" />;
  const handleChanged = () => {
    agents.reload();
    setVersion((v) => v + 1);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <CodingAgentList data={agents.data} onChanged={handleChanged} />
      {project ? (
        <>
          <div className={styles.row}>
            <label>
              Project
              <select value={project.id} onChange={(e) => setChosenId(e.target.value)}>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
            </label>
          </div>
          <ProjectAgents projectId={project.id} projectName={project.name} updatedBy={user.name} refreshKey={version} onChanged={() => setVersion((v) => v + 1)} />
          <AgentSetupFiles projectId={project.id} clients={agents.data.clients} />
        </>
      ) : (
        <p className={styles.muted}>No project yet.</p>
      )}
    </div>
  );
}
