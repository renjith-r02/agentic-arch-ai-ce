import { requirementsService } from '@/services/requirementsService';
import { useJobRunner } from '@/hooks/useJobRunner';
import { Button } from '@/components/ui';
import type { Requirement, TestCaseOverview } from '@/types';
import { TestCasesTable } from './TestCasesTable';
import styles from './TasksSection.module.css';

type TestCasesProps = { projectId: string; requirement: Requirement; overview: TestCaseOverview | undefined; hasTasks: boolean; onChanged: () => void };

/** The test cases of a requirement: create them (with their tasks) from the requirement and its architecture, run them, and see the results. */
export function TestCases({ projectId, requirement, overview: view, hasTasks, onChanged }: TestCasesProps) {
  const design = useJobRunner('Creating the test cases failed.');
  const execution = useJobRunner('Running the test cases failed.');
  const isBusy = design.isBusy || execution.isBusy;
  const log = design.isBusy ? design.log : execution.log;
  const error = design.error ?? execution.error;
  const retired = view?.analysis?.impacts.filter((i) => i.action === 'retired') ?? [];
  const notes = [...(view?.staleReasons ?? []), ...(view?.analysis?.warnings ?? []), ...(view?.analysis?.openQuestions ?? []).map((q) => `Open question: ${q}`), ...retired.map((r) => `Retired ${r.id} (${r.title}): ${r.reason}`)];

  const handleDesign = async () => {
    if (hasTasks && !window.confirm('Create the test cases again? Existing cases are updated, kept or retired, and quality-engineering tasks nobody has touched are rewritten or removed.')) return;
    if (await design.run(() => requirementsService.designTestCases(projectId, requirement.id))) onChanged();
  };
  const handleRun = async () => {
    if (!window.confirm("Run the tests of these cases? This executes the code of the project's repositories on the AAE server.")) return;
    if (await execution.run(() => requirementsService.runTestCases(projectId, requirement.id))) onChanged();
  };

  return (
    <>
      <div className={styles.actions}>
        <Button size="sm" variant="primary" leftIcon="sparkles" onClick={() => void handleDesign()} loading={design.isBusy} disabled={isBusy}>Create test cases</Button>
        <span className={styles.empty}>From the requirement and its architecture, with the tasks that automate them.</span>
        {view?.executionEnabled ? <Button size="sm" onClick={() => void handleRun()} loading={execution.isBusy} disabled={isBusy || view.testCases.length === 0}>Run test cases</Button> : null}
      </div>
      {error ? <p role="alert" className={styles.empty}>{error}</p> : null}
      {isBusy && log.length > 0 ? <ol className={styles.empty} aria-label="Test case progress">{log.slice(-3).map((line) => <li key={line}>{line}</li>)}</ol> : null}
      {view?.analysis?.summary ? <p className={styles.empty}>{view.analysis.summary}</p> : null}
      {notes.length > 0 ? <ul className={styles.empty} aria-label="Test analysis notes">{notes.map((n) => <li key={n}>{n}</li>)}</ul> : null}
      <TestCasesTable cases={view?.testCases ?? requirement.testCases ?? []} criteria={requirement.acceptanceCriteria} />
    </>
  );
}
