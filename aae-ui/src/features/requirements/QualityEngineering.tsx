import { Card, CardHeader } from '@/components/ui';
import type { Requirement, RequirementDetail } from '@/types';
import { QualityEvaluation } from './QualityEvaluation';
import { QualityTasks } from './QualityTasks';
import { TestCasesTable } from './TestCasesTable';
import styles from './TasksSection.module.css';

type QualityEngineeringProps = { projectId: string; requirement: Requirement | undefined; quality: RequirementDetail['quality'] };

/** Quality Engineering: test cases, the testing tasks planned from the architect inputs and the tasks, and the quality evaluation. */
export function QualityEngineering({ projectId, requirement, quality }: QualityEngineeringProps) {
  const caseCount = requirement?.testCases?.length ?? 0;
  return (
    <Card id="sec-quality">
      <CardHeader title="Quality Engineering" icon="sparkles" subtitle={requirement ? `${caseCount} test ${caseCount === 1 ? 'case' : 'cases'}` : undefined} />
      <h3 className={styles.heading}>Test cases</h3>
      <TestCasesTable requirement={requirement} />
      {requirement ? (
        <>
          <h3 className={styles.heading}>Quality engineering tasks</h3>
          <QualityTasks projectId={projectId} reqRef={requirement.id} hasTasks={requirement.taskDetails.length > 0} />
        </>
      ) : null}
      <h3 className={styles.heading}>Quality evaluation</h3>
      <QualityEvaluation quality={quality} />
    </Card>
  );
}
