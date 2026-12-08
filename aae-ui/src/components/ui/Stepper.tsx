import { cx } from '@/utils/format';
import { Icon } from '@/components/icons/Icon';
import styles from './Stepper.module.css';

export interface Step {
  title: string;
  subtitle?: string;
}

interface StepperProps {
  steps: Step[];
  /** Zero-based index of the current step. */
  current: number;
  onStepClick?: (index: number) => void;
}

export function Stepper({ steps, current, onStepClick }: StepperProps) {
  return (
    <nav aria-label="Progress">
      <ol className={styles.stepper}>
        {steps.map((step, i) => {
          const state = i < current ? 'complete' : i === current ? 'current' : 'upcoming';
          const clickable = Boolean(onStepClick) && i < current;
          const content = (
            <>
              <span className={styles.circle}>{state === 'complete' ? <Icon name="check" size={16} /> : i + 1}</span>
              <span className={styles.text}>
                <span className={styles.title}>{step.title}</span>
                <span className={styles.subtitle}>{step.subtitle ?? `Step ${i + 1} of ${steps.length}`}</span>
              </span>
            </>
          );
          return (
            <li key={step.title} className={cx(styles.step, styles[state])} aria-current={state === 'current' ? 'step' : undefined}>
              {clickable ? (
                <button type="button" className={styles.stepButton} onClick={() => onStepClick?.(i)}>
                  {content}
                </button>
              ) : (
                <div className={styles.stepButton}>{content}</div>
              )}
              {i < steps.length - 1 && <span className={styles.connector} aria-hidden />}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
