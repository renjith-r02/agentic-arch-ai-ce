import { useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react';
import { cx } from '@/utils/format';
import { Icon } from '@/components/icons/Icon';
import styles from './FormField.module.css';

interface FieldShellProps {
  label: string;
  required?: boolean;
  hint?: ReactNode;
  error?: string;
  info?: string;
  children: (ids: { id: string; describedBy?: string }) => ReactNode;
}

/** Renders label / hint / error and wires up the a11y ids for the control rendered inside. */
export function Field({ label, required, hint, error, info, children }: FieldShellProps) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [errorId, hintId].filter(Boolean).join(' ') || undefined;
  return (
    <div className={styles.field}>
      <label htmlFor={id} className={styles.label}>
        {label}
        {required && <span className={styles.required} aria-hidden> *</span>}
        {info && (
          <span className={styles.info} title={info}>
            <Icon name="info" size={15} title={info} />
          </span>
        )}
      </label>
      {children({ id, describedBy })}
      {error ? (
        <p id={errorId} className={styles.error} role="alert">
          {error}
        </p>
      ) : (
        hint && (
          <p id={hintId} className={styles.hint}>
            {hint}
          </p>
        )
      )}
    </div>
  );
}

type Base = { label: string; hint?: ReactNode; error?: string; info?: string; required?: boolean };

export function TextInput({ label, hint, error, info, required, className, leading, ...rest }: Base & InputHTMLAttributes<HTMLInputElement> & { leading?: ReactNode }) {
  return (
    <Field label={label} hint={hint} error={error} info={info} required={required}>
      {({ id, describedBy }) => (
        <div className={cx(styles.control, error && styles.invalid, className)}>
          {leading && <span className={styles.leading}>{leading}</span>}
          <input id={id} aria-invalid={Boolean(error)} aria-describedby={describedBy} aria-required={required} className={styles.input} {...rest} />
        </div>
      )}
    </Field>
  );
}

export function TextArea({ label, hint, error, info, required, maxLength, value, ...rest }: Base & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const length = typeof value === 'string' ? value.length : 0;
  return (
    <Field label={label} hint={hint} error={error} info={info} required={required}>
      {({ id, describedBy }) => (
        <div className={cx(styles.control, styles.textareaWrap, error && styles.invalid)}>
          <textarea id={id} aria-invalid={Boolean(error)} aria-describedby={describedBy} aria-required={required} maxLength={maxLength} value={value} className={styles.textarea} {...rest} />
          {maxLength && (
            <span className={styles.counter} aria-live="polite">
              {length}/{maxLength}
            </span>
          )}
        </div>
      )}
    </Field>
  );
}

export function SelectInput({ label, hint, error, info, required, children, leading, ...rest }: Base & SelectHTMLAttributes<HTMLSelectElement> & { leading?: ReactNode }) {
  return (
    <Field label={label} hint={hint} error={error} info={info} required={required}>
      {({ id, describedBy }) => (
        <div className={cx(styles.control, error && styles.invalid)}>
          {leading && <span className={styles.leading}>{leading}</span>}
          <select id={id} aria-invalid={Boolean(error)} aria-describedby={describedBy} aria-required={required} className={styles.select} {...rest}>
            {children}
          </select>
          <Icon name="chevronDown" size={16} className={styles.chevron} />
        </div>
      )}
    </Field>
  );
}

interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: ReactNode;
  description?: ReactNode;
}

export function Checkbox({ label, description, className, ...rest }: CheckboxProps) {
  return (
    <label className={cx(styles.checkbox, className)}>
      <input type="checkbox" {...rest} />
      <span>
        <span className={styles.checkboxLabel}>{label}</span>
        {description && <span className={styles.hint}>{description}</span>}
      </span>
    </label>
  );
}
