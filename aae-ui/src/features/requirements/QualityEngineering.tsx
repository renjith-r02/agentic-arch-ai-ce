import { Card, CardHeader } from '@/components/ui';
import { useAsync } from '@/hooks/useAsync';
import { requirementsService } from '@/services/requirementsService';
import type { Requirement, RequirementDetail } from '@/types';
import { QualityEvaluation } from './QualityEvaluation';
import { QualityTasks } from './QualityTasks';
import { TestCases } from './TestCases';
import { TestCasesTable } from './TestCasesTable';
import styles from './TasksSection.module.css';

type QualityEngineeringProps = { projectId: string; requirement: Requirement | undefined; quality: RequirementDetail['quality'] };

const count = (n: number, noun: string) => `${n} ${noun}${n === 1 ? '' : 's'}`;

/** Quality Engineering: one step creates the test cases from the requirement and its architecture, and the tasks that automate them. */
export function QualityEngineering({ projectId, requirement, quality }: QualityEngineeringProps) {
  const reqId = requirement?.id;
  const overview = useAsync(() => (reqId ? requirementsService.testCases(projectId, reqId) : Promise.resolve(undefined)), [projectId, reqId]);
  const tickets = useAsync(() => (reqId ? requirementsService.qualityTasks(projectId, reqId) : Promise.resolve([])), [projectId, reqId]);
  const tasks = tickets.data ?? [];
  const caseCount = (overview.data ?? requirement)?.testCases?.length ?? 0;
  const loadError = overview.error ?? tickets.error;

  const handleChanged = () => {
    overview.reload();
    tickets.reload();
  };

  return (
    <Card id="sec-quality">
      <CardHeader title="Quality Engineering" icon="sparkles" subtitle={requirement ? `${count(caseCount, 'test case')} · ${count(tasks.length, 'task')}` : undefined} />
      {loadError ? <p role="alert" className={styles.empty}>{loadError.message}</p> : null}
      <h3 className={styles.heading}>Test cases</h3>
      {requirement ? <TestCases projectId={projectId} requirement={requirement} overview={overview.data} hasTasks={tasks.length > 0} onChanged={handleChanged} /> : <TestCasesTable cases={[]} criteria={[]} />}
      {requirement ? (
        <>
          <h3 className={styles.heading}>Quality engineering tasks</h3>
          <QualityTasks tickets={tasks} isLoading={tickets.loading} />
        </>
      ) : null}
      <h3 className={styles.heading}>Quality evaluation</h3>
      <QualityEvaluation quality={quality} />
    </Card>
  );
}
