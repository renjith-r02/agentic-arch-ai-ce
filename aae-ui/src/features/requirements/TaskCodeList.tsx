import { Badge } from '@/components/ui';
import { categoryTone, strength } from '@/features/repository-analysis/purposeUi';
import type { TaskCode } from './taskMatching';
import styles from './TasksSection.module.css';

type TaskCodeListProps = { code: TaskCode };

const RELATION_LABEL = { similar: 'related code', caller: 'caller', subclass: 'subclass', endpoint: 'endpoint' } as const;

/** Impacted components and related classes (by purpose) of one task. */
export function TaskCodeList({ code }: TaskCodeListProps) {
  return (
    <div className={styles.code}>
      {code.components.length > 0 ? (
        <section aria-label="Impact on existing code">
          <h4 className={styles.codeHeading}>Impact on existing code</h4>
          <ul className={styles.codeList}>
            {code.components.map((c) => (
              <li key={`${c.repository}:${c.path}:${c.symbol}:${c.relation}`}>
                <code>{c.path}{c.line ? `:${c.line}` : ''}</code> {c.symbol} <Badge tone={c.relation === 'similar' ? 'blue' : 'purple'}>{RELATION_LABEL[c.relation]}</Badge>
                {c.changeNeeded ? <div><strong>{c.changeNeeded}</strong></div> : null}
                {c.why ? <div className={styles.desc}>{c.why}</div> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {code.classes.length > 0 ? (
        <section aria-label="Related code (by purpose)">
          <h4 className={styles.codeHeading}>Related code (by purpose)</h4>
          <ul className={styles.codeList}>
            {code.classes.map((c) => (
              <li key={`${c.repositoryId}-${c.path}-${c.name}`}>
                <strong>{c.name}</strong> <Badge tone={categoryTone[c.category]}>{c.category}</Badge> <Badge tone={strength(c).tone}>{strength(c).label}</Badge>
                <div className={styles.desc}>{c.summary}</div>
                <div className={styles.desc}>{c.repository}: {c.path}{c.line ? `:${c.line}` : ''}</div>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
