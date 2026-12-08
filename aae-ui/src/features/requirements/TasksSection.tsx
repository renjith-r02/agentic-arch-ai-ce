import { requirementsService } from '@/services/requirementsService';
import { useJobRunner } from '@/hooks/useJobRunner';
import { useTaskCode } from '@/hooks/useTaskCode';
import { Badge, Button, Card, CardHeader, type Tone } from '@/components/ui';
import type { ImpactAnalysis, Requirement } from '@/types';
import { ImpactPanel } from './ImpactPanel';
import { TaskCodeList } from './TaskCodeList';
import { TaskRow } from './TaskRow';
import { matchTaskCode, unmatchedCode } from './taskMatching';
import styles from './TasksSection.module.css';

type TasksSectionProps = { projectId: string; requirement: Requirement; onTasksChanged: () => void };

const RISK_TONE: Record<ImpactAnalysis['risk'], Tone> = { High: 'red', Medium: 'orange', Low: 'green', Unknown: 'gray' };
const CREATE_TASKS_CONFIRMATION = 'Write the tasks again from the architecture? The draft tasks are replaced, and the tickets of draft tasks nobody has started are removed.';

/** The implementation tasks of a requirement, each with the existing code it touches. Created from the architecture on request. */
export function TasksSection({ projectId, requirement, onTasksChanged }: TasksSectionProps) {
  const code = useTaskCode(projectId, requirement.id);
  const creation = useJobRunner('Creating the tasks failed.');
  const tasks = requirement.taskDetails;
  const impacted = code.impact?.components ?? [];
  const leftOver = unmatchedCode(tasks, impacted, code.classes);

  const handleCreate = async () => {
    if (!window.confirm(CREATE_TASKS_CONFIRMATION)) return;
    if (await creation.run(() => requirementsService.generateTasks(projectId, requirement.id))) onTasksChanged();
  };
  const actions = (
    <div className={styles.actions}>
      <Button size="sm" leftIcon="refresh" onClick={() => void code.runImpact()} loading={code.analysis.isBusy}>{code.impact ? 'Re-run impact analysis' : 'Run impact analysis'}</Button>
      <Button size="sm" variant="primary" leftIcon="sparkles" onClick={() => void handleCreate()} loading={creation.isBusy}>Create tasks from the architecture</Button>
    </div>
  );

  return (
    <Card id="sec-tasks">
      <CardHeader
        title="Tasks"
        icon="list"
        subtitle={`${tasks.length} ${tasks.length === 1 ? 'task' : 'tasks'} · ${requirement.effortTokens.toLocaleString()} coding tokens (${requirement.effort} effort)`}
        actions={actions}
      />
      {creation.error ?? code.analysis.error ? <p role="alert" className={styles.empty}>{creation.error ?? code.analysis.error}</p> : null}
      {creation.isBusy && creation.log.length > 0 ? <ol className={styles.empty} aria-label="Task creation progress">{creation.log.slice(-4).map((line) => <li key={line}>{line}</li>)}</ol> : null}
      {code.impact ? (
        <p className={styles.impact}><Badge tone={RISK_TONE[code.impact.risk]}>{code.impact.risk} impact</Badge> {code.impact.summary || 'No summary.'}</p>
      ) : (
        <p className={styles.empty}>{code.isLoading ? 'Loading…' : 'No impact analysis yet: run it to see the existing code each task touches.'}</p>
      )}
      {tasks.length === 0 ? (
        <p className={styles.empty}>No tasks yet. They are created when the requirement is analysed.</p>
      ) : (
        <table className={styles.table} aria-label="Tasks">
          <thead>
            <tr><th scope="col">ID</th><th scope="col">Task</th><th scope="col" className={styles.num}>Est. tokens</th></tr>
          </thead>
          <tbody>
            {tasks.map((task, index) => <TaskRow key={task.id || `${index}:${task.title}`} task={task} code={matchTaskCode(task, impacted, code.classes)} />)}
          </tbody>
        </table>
      )}
      {leftOver.components.length + leftOver.classes.length > 0 ? (
        <details className={styles.details}>
          <summary>Existing code not matched to a task ({leftOver.components.length + leftOver.classes.length})</summary>
          <TaskCodeList code={leftOver} />
        </details>
      ) : null}
      {code.impact ? (
        <details className={styles.details}>
          <summary>Full impact analysis (risks, endpoints, new components, tests to update)</summary>
          <ImpactPanel impact={code.impact} />
        </details>
      ) : null}
    </Card>
  );
}
