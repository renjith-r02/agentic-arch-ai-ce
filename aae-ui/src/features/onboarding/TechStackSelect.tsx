import { useId } from 'react';
import { Icon } from '@/components/icons/Icon';
import { cx } from '@/utils/format';
import styles from './Onboarding.module.css';

interface TechStackSelectProps {
  options: string[];
  value: string[];
  onChange: (value: string[]) => void;
  error?: string;
}

export function TechStackSelect({ options, value, onChange, error }: TechStackSelectProps) {
  const id = useId();
  const toggle = (tech: string) => onChange(value.includes(tech) ? value.filter((t) => t !== tech) : [...value, tech]);

  return (
    <fieldset className={styles.fieldset} aria-describedby={`${id}-hint`}>
      <legend className={styles.legend}>Tech Stack</legend>
      <p id={`${id}-hint`} className={styles.hint}>
        Select all that apply (multi-select)
      </p>
      <div className={cx(styles.chipBox, error && styles.chipBoxInvalid)}>
        {value.length === 0 && <span className={styles.placeholder}>No technologies selected</span>}
        {value.map((tech) => (
          <span key={tech} className={styles.chip}>
            {tech}
            <button type="button" onClick={() => toggle(tech)} aria-label={`Remove ${tech}`}>
              <Icon name="x" size={14} />
            </button>
          </span>
        ))}
      </div>
      <div className={styles.suggestions}>
        {options.map((tech) => (
          <button key={tech} type="button" aria-pressed={value.includes(tech)} className={cx(styles.suggestion, value.includes(tech) && styles.suggestionOn)} onClick={() => toggle(tech)}>
            {tech}
          </button>
        ))}
      </div>
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
    </fieldset>
  );
}
