import { Link } from 'react-router-dom';
import { requirementsService } from '@/services/requirementsService';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSession } from '@/app/SessionContext';
import { Icon } from '@/components/icons/Icon';
import { Badge, Card, ErrorState, PageHeader, Spinner } from '@/components/ui';
import { formatDateTime } from '@/utils/format';
import { MermaidDiagram } from '@/features/requirements/MermaidDiagram';
import { CombinedArchitecture } from './CombinedArchitecture';
import styles from '@/features/requirements/Diagrams.module.css';

/** Architecture diagrams of every analyzed requirement of the current project. */
export default function ArchitecturePage() {
  useDocumentTitle('Architecture');
  const { currentProject, projectsError, refreshProjects } = useSession();
  const projectId = currentProject?.id;
  const list = useAsync(() => (projectId ? requirementsService.projectDiagrams(projectId) : Promise.resolve([])), [projectId]);

  if (!currentProject) return <ErrorState message={projectsError ?? 'Select a project first.'} onRetry={() => void refreshProjects()} />;
  if (list.error) return <ErrorState message={list.error.message} onRetry={list.reload} />;
  if (!list.data) return <Spinner label="Loading architecture diagrams" />;

  return (
    <>
      <PageHeader
        title="Architecture"
        description={`Architecture diagrams of ${currentProject.name}: one set per analyzed requirement, generated from its change plan and the architect's inputs.`}
      />
      {list.data.length === 0 && (
        <Card>
          <p className={styles.muted}>
            No diagrams yet. Open a requirement and run <strong>Analyze</strong> in its Change plan: the diagrams are generated right after the analysis.{' '}
            <Link to="/requirements">Go to requirements</Link>
          </p>
        </Card>
      )}
      {list.data.length > 0 && <CombinedArchitecture projectId={currentProject.id} requirements={list.data} />}
      {list.data.map((r) => (
        <Card key={r.requirement.id} className={styles.reqGroup}>
          <h2 className={styles.reqHead}>
            <Link to={`/requirements/${encodeURIComponent(r.requirement.id)}`}>{r.requirement.externalId ?? r.requirement.id}</Link> {r.requirement.title}
            {r.stale && <Badge tone="orange">out of date</Badge>}
            {r.generatedAt && <span className={styles.muted}>generated {formatDateTime(r.generatedAt)}</span>}
          </h2>
          {r.stale && (
            <p className={styles.stale} role="status">
              <Icon name="alert" size={16} /> {r.staleReasons.join(' ')} <Link to={`/requirements/${encodeURIComponent(r.requirement.id)}`}>Open the requirement to regenerate.</Link>
            </p>
          )}
          {r.items.map((d) => (
            <section key={d.id} className={styles.item} aria-label={d.title}>
              <div className={styles.itemHead}>
                <h3 className={styles.itemTitle}>{d.title}</h3>
                <Badge tone="blue">{d.kind}</Badge>
              </div>
              {d.description && <p className={styles.muted}>{d.description}</p>}
              <MermaidDiagram source={d.mermaid} title={d.title} />
            </section>
          ))}
        </Card>
      ))}
    </>
  );
}
