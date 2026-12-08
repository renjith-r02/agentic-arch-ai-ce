import type { Requirement } from '@/types';
import styles from './TasksSection.module.css';

type TestCasesTableProps = { requirement: Requirement | undefined };

/** The test cases the analysis created, one per acceptance criterion. */
export function TestCasesTable({ requirement }: TestCasesTableProps) {
  const cases = requirement?.testCases ?? [];
  const criteria = requirement?.acceptanceCriteria ?? [];
  if (cases.length === 0) {
    return (
      <p className={styles.empty}>
        {criteria.length > 0 ? `No test cases were recorded for this analysis run. Acceptance criteria: ${criteria.join('; ')}` : 'No test cases yet. They are created when the requirement is analysed.'}
      </p>
    );
  }
  return (
    <table className={styles.table} aria-label="Test cases">
      <thead>
        <tr><th scope="col">ID</th><th scope="col">Test case</th><th scope="col">Acceptance criterion</th></tr>
      </thead>
      <tbody>
        {cases.map((c) => (
          <tr key={c.id}>
            <td className={styles.id}>{c.id}</td>
            <td>{c.title}</td>
            <td>{c.criterion}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
