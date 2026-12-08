import type { ReactNode } from 'react';
import { cx } from '@/utils/format';
import styles from './RadioCard.module.css';

interface RadioCardProps {
  name: string;
  value: string;
  checked: boolean;
  onChange: (value: string) => void;
  title: ReactNode;
  description?: ReactNode;
  aside?: ReactNode;
  footer?: ReactNode;
}

/** A large, card-shaped radio option. Uses a native radio input for keyboard + screen reader support. */
export function RadioCard({ name, value, checked, onChange, title, description, aside, footer }: RadioCardProps) {
  return (
    <label className={cx(styles.card, checked && styles.checked)}>
      <input type="radio" name={name} value={value} checked={checked} onChange={() => onChange(value)} className={styles.radio} />
      <span className={styles.body}>
        <span className={styles.titleRow}>
          <span className={styles.title}>{title}</span>
          {aside}
        </span>
        {description && <span className={styles.description}>{description}</span>}
        {footer && <span className={styles.footer}>{footer}</span>}
      </span>
    </label>
  );
}
