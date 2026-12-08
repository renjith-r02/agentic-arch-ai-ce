import { Badge } from '@/components/ui';
import type { SubTaskDetail } from '@/types';
import { TaskCodeList } from './TaskCodeList';
import type { TaskCode } from './taskMatching';
import styles from './TasksSection.module.css';

type TaskRowProps = { task: SubTaskDetail; code: TaskCode };

/** One task: id, title, layer tags, effort and description, with the existing code it touches folded underneath. */
export function TaskRow({ task, code }: TaskRowProps) {
  const codeCount = code.components.length + code.classes.length;
  return (
    <tr>
      <td className={styles.id}>{task.id || '—'}</td>
      <td>
        <strong>{task.title}</strong>
        {(task.tags ?? []).map((tag) => <Badge key={tag} tone={tag === 'layer:ui' ? 'purple' : 'teal'} className={styles.tag}>{tag}</Badge>)}
        {task.description ? <div className={styles.desc}>{task.description}</div> : null}
        {codeCount > 0 ? (
          <details className={styles.details}>
            <summary>Existing code ({codeCount})</summary>
            <TaskCodeList code={code} />
          </details>
        ) : null}
      </td>
      <td className={styles.num}>{task.estCodingTokens.toLocaleString()}</td>
    </tr>
  );
}
