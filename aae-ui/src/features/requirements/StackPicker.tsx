import { useState } from 'react';
import { Button } from '@/components/ui';
import styles from './Diagrams.module.css';

type StackPickerProps = {
  stacks: string[];
  available: string[];
  /** Stacks that also apply because the project's defaults name them. */
  inherited?: string[];
  onChange: (stacks: string[]) => void;
};

const sameStack = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();

/** The coding-standard stacks of a requirement: toggle the known ones or add your own. */
export function StackPicker({ stacks, available, inherited = [], onChange }: StackPickerProps) {
  const [draft, setDraft] = useState('');
  const toggle = (name: string) => onChange(stacks.some((x) => sameStack(x, name)) ? stacks.filter((x) => !sameStack(x, name)) : [...stacks, name]);
  const handleAdd = () => {
    const name = draft.trim();
    if (name && !stacks.some((x) => sameStack(x, name))) onChange([...stacks, name]);
    setDraft('');
  };

  return (
    <fieldset className={styles.stacks}>
      <legend>Coding standard stacks</legend>
      <p className={styles.muted}>The coding standards of these stacks are applied automatically in the implementation brief (in addition to those of the repositories&apos; stacks).</p>
      {inherited.length > 0 ? <p className={styles.muted}>Also applied from the project defaults: {inherited.join(', ')}.</p> : null}
      <div className={styles.toolbar}>
        {[...new Set([...available, ...stacks])].map((name) => {
          const isOn = stacks.some((x) => sameStack(x, name));
          return <Button key={name} size="sm" variant={isOn ? 'primary' : 'secondary'} aria-pressed={isOn} onClick={() => toggle(name)}>{name}</Button>;
        })}
      </div>
      <div className={styles.formActions}>
        <input aria-label="Add a stack" placeholder="e.g. React Native" value={draft} maxLength={60} onChange={(e) => setDraft(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAdd(); } }} />
        <Button size="sm" onClick={handleAdd} disabled={!draft.trim()}>Add stack</Button>
      </div>
    </fieldset>
  );
}
