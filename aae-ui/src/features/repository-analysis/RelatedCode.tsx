import { repositoryService } from '@/services/repositoryService';
import { useAsync } from '@/hooks/useAsync';
import { Badge, Card, CardHeader } from '@/components/ui';
import { categoryTone, matchTitle, strength } from './purposeUi';
import styles from './RepositoryAnalysis.module.css';

/** Classes whose purpose matches a requirement, found through the embeddings of the requirement and of every class. */
export function RelatedCode({ projectId, reqRef, label }: { projectId: string; reqRef: string; label: string }) {
  const related = useAsync(() => repositoryService.relatedCode(projectId, reqRef), [projectId, reqRef]);
  const classes = related.data?.classes ?? [];
  return (
    <Card id="sec-related-code">
      <CardHeader title="Related code (by purpose)" icon="layers" subtitle={`Classes whose purpose is closest to ${label}, by embedding similarity. Tests are left out.`} />
      {related.error && <p className={styles.muted}>{related.error.message}</p>}
      {related.loading && <p className={styles.muted}>Looking for matching classes…</p>}
      {related.data && classes.length === 0 && <p className={styles.muted}>No classes yet. Scan a repository: its classes are described by purpose and embedded during the scan.</p>}
      <ul className={styles.list} aria-label="Related classes">
        {classes.map((c) => {
          const s = strength(c);
          return (
            <li key={`${c.repositoryId}-${c.path}-${c.name}`}>
              <div className={styles.row}>
                <strong>{c.name}</strong>
                <Badge tone={categoryTone[c.category]}>{c.category}</Badge>
                <Badge tone={s.tone}>{s.label}</Badge>
                <span className={styles.muted} title={matchTitle(c)}>{c.score.toFixed(2)}{c.relevance !== null && ` · ${c.relevance.toFixed(1)}σ`}</span>
              </div>
              <p className={styles.summary}>{c.summary}</p>
              <p className={styles.muted}>{c.repository}: {c.path}{c.line ? `:${c.line}` : ''}</p>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
