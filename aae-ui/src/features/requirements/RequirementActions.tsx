import { Card, CardHeader } from '@/components/ui';
import type { Requirement } from '@/types';
import { RequirementAssignee } from './RequirementAssignee';
import { StatusPanel } from './StatusPanel';
import styles from './RequirementDetail.module.css';

type RequirementActionsProps = { projectId: string; requirement: Requirement; onChanged: () => void };

/** Actions on a requirement: who it is assigned to, and its status (with a note) and the history of status changes. */
export function RequirementActions({ projectId, requirement, onChanged }: RequirementActionsProps) {
  return (
    <Card>
      <CardHeader title="Actions" icon="sparkles" />
      <div className={styles.actionsStack}>
        <RequirementAssignee projectId={projectId} requirement={requirement} onChanged={onChanged} />
        <StatusPanel projectId={projectId} requirement={requirement} onChanged={onChanged} />
      </div>
    </Card>
  );
}
