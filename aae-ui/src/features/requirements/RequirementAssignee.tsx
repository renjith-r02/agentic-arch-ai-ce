import { useState } from 'react';
import { requirementsService } from '@/services/requirementsService';
import { useSession } from '@/app/SessionContext';
import { useCan } from '@/app/useCan';
import { AssigneeSelect, useAssignees, type Assignee } from '@/features/tickets/AssigneeSelect';
import type { Requirement } from '@/types';
import styles from './RequirementDetail.module.css';

type RequirementAssigneeProps = { projectId: string; requirement: Requirement; onChanged: () => void };

/** Who the requirement is assigned to. A coding agent assigned the requirement works all its tasks and test cases. */
export function RequirementAssignee({ projectId, requirement, onChanged }: RequirementAssigneeProps) {
  const { user } = useSession();
  const canWrite = useCan('requirements');
  const assignees = useAssignees();
  const [error, setError] = useState<string>();

  const handleChange = async (next: Assignee) => {
    setError(undefined);
    try {
      await requirementsService.assign(projectId, requirement.id, next.name, next.type, user.name);
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not assign the requirement.');
    }
  };

  return (
    <div className={styles.statusPanel}>
      <h3 className={styles.statusHeading}>Assignee</h3>
      <AssigneeSelect
        label="Requirement assignee"
        disabled={!canWrite}
        value={{ name: requirement.assignee ?? null, type: requirement.assigneeType ?? null }}
        users={assignees.users}
        agents={assignees.agents}
        onChange={(next) => void handleChange(next)}
      />
      <p className={styles.qNote}>A coding agent assigned the requirement pulls all its tasks and test cases and marks the tasks done.</p>
      {error ? <p role="alert" className={styles.qNote}>{error}</p> : null}
    </div>
  );
}
