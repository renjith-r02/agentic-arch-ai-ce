import { Badge, type Tone } from '@/components/ui';
import type { TestCaseDetail, TestCaseStatus } from '@/types';
import styles from './TasksSection.module.css';

type CaseRow = Pick<TestCaseDetail, 'id' | 'title' | 'criterion'> & Partial<TestCaseDetail>;
type TestCasesTableProps = { cases: CaseRow[]; criteria: string[] };

const STATUS: Record<TestCaseStatus, string> = { passed: 'Passed', failed: 'Failed', error: 'Error', skipped: 'Skipped', not_implemented: 'Not implemented' };

const TONE: Record<TestCaseStatus, Tone> = { passed: 'green', failed: 'red', error: 'red', skipped: 'gray', not_implemented: 'gray' };

const Lines = ({ label, items }: { label: string; items: string[] | undefined }) =>
  items && items.length > 0 ? (
    <>
      <p className={styles.codeHeading}>{label}</p>
      <ul className={styles.codeList}>{items.map((item) => <li key={item}>{item}</li>)}</ul>
    </>
  ) : null;

/** Steps, data and expected results of a designed case; nothing for a placeholder. */
function CaseDetails({ testCase: c }: { testCase: CaseRow }) {
  if (!c.expectedResults?.length) return null;
  const data = (c.testData ?? []).map((d) => `${d.validInvalid}: ${d.inputs.map((i) => `${i.name} = ${i.value || '(empty)'}`).join(', ') || 'no input'} → ${d.expectedOutcome}`);
  return (
    <details className={styles.details}>
      <summary>{[c.path, c.level, ...(c.techniques ?? [])].join(' · ')}</summary>
      <Lines label="Preconditions" items={c.preconditions} />
      <Lines label="Steps" items={c.steps} />
      <Lines label="Test data" items={data} />
      <Lines label="Expected results" items={c.expectedResults} />
    </details>
  );
}

/** The test cases of a requirement, with the result of their last execution. */
export function TestCasesTable({ cases, criteria }: TestCasesTableProps) {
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
        <tr><th scope="col">ID</th><th scope="col">Test case</th><th scope="col">Acceptance criterion</th><th scope="col">Last result</th></tr>
      </thead>
      <tbody>
        {cases.map((c) => (
          <tr key={c.id}>
            <td className={styles.id}>{c.id}</td>
            <td>{c.title}<CaseDetails testCase={c} /></td>
            <td>{c.criterion}</td>
            <td title={c.lastResult?.message || undefined}>{c.lastResult ? <Badge tone={TONE[c.lastResult.status]}>{STATUS[c.lastResult.status]}</Badge> : '—'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
