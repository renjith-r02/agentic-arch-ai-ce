import type { ReactNode } from 'react';
import { cx } from '@/utils/format';
import styles from './Badge.module.css';

export type Tone = 'blue' | 'green' | 'gray' | 'orange' | 'red' | 'purple' | 'teal';

interface BadgeProps {
  tone?: Tone;
  children: ReactNode;
  className?: string;
  title?: string;
}

export function Badge({ tone = 'gray', children, className, title }: BadgeProps) {
  return (
    <span className={cx(styles.badge, styles[tone], className)} title={title}>
      {children}
    </span>
  );
}

/** A coloured dot + label, as used for Priority / Impact / Severity columns. */
export function DotLabel({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={styles.dotLabel}>
      <span className={cx(styles.dot, styles[`dot_${tone}`])} aria-hidden />
      {children}
    </span>
  );
}
