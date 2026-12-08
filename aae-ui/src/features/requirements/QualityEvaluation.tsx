import { Button, ProgressRing } from '@/components/ui';
import type { RequirementDetail } from '@/types';
import styles from './RequirementDetail.module.css';

type QualityEvaluationProps = { quality: RequirementDetail['quality'] };

const ringColor = (q: { value: number; invert?: boolean }) => {
  const v = q.invert ? 100 - q.value : q.value;
  return v >= 90 ? 'var(--color-success)' : v >= 80 ? '#e0b81c' : 'var(--color-danger)';
};

/** The quality evaluation scores of a requirement. */
export function QualityEvaluation({ quality }: QualityEvaluationProps) {
  return (
    <>
      {quality.length === 0 ? <p className={styles.qNote}>No quality evaluation has been run yet.</p> : null}
      <div className={styles.quality}>
        {quality.map((q) => (
          <div key={q.label} className={styles.qualityItem}>
            <ProgressRing value={q.value} color={ringColor(q)} label={`${q.label} ${q.value}%`} />
            <div>
              <div className={styles.qLabel}>{q.label}</div>
              <div className={styles.qValue}>{q.value}%</div>
              <div className={styles.qNote}>{q.note}</div>
            </div>
          </div>
        ))}
      </div>
      <Button variant="link" rightIcon="chevronRight" className={styles.fullEval}>View Full Evaluation</Button>
    </>
  );
}
