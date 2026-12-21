import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { requirementsService } from '@/services/requirementsService';
import { Attachments } from '@/features/attachments/Attachments';
import { useAsync } from '@/hooks/useAsync';
import { useSession } from '@/app/SessionContext';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Card, CardHeader, ErrorState, IconButton, Spinner, Tabs, type TabItem } from '@/components/ui';
import { cx, formatDateTime } from '@/utils/format';
import { ArchitectureBundle } from './ArchitectureBundle';
import { LegacyArchitecture } from './LegacyArchitecture';
import { QualityEngineering } from './QualityEngineering';
import { RequirementActions } from './RequirementActions';
import { TasksSection } from './TasksSection';
import { statusTone } from './tones';
import styles from './RequirementDetail.module.css';

type Section = 'statement' | 'architecture' | 'tasks' | 'quality';
const TABS: TabItem<Section>[] = [
  { id: 'statement', label: 'Requirement Statement', icon: 'file' },
  { id: 'architecture', label: 'Architecture', icon: 'layers' },
  { id: 'tasks', label: 'Tasks', icon: 'list' },
  { id: 'quality', label: 'Quality Engineering', icon: 'gauge' },
];

/** A requirement: statement, analysis, then Architecture (inputs → change plan → diagrams → brief), Tasks and Quality Engineering. */
export default function RequirementDetailPage() {
  const { id = '' } = useParams();
  useDocumentTitle(id);
  const { currentProject } = useSession();
  const { data, loading, error, reload } = useAsync(() => requirementsService.get(id, currentProject?.id), [id, currentProject?.id]);
  const [tab, setTab] = useState<Section>('statement');

  // Tabs scroll to the matching section so the full requirement remains readable on one page.
  const handleTabChange = (section: Section) => {
    setTab(section);
    document.getElementById(`sec-${section}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (loading || !data) return <Spinner label="Loading requirement" />;
  const analysis = data.analysis;

  return (
    <>
      <nav aria-label="Breadcrumb" className={styles.crumbs}>
        <Link to="/requirements">Requirements</Link> <span aria-hidden>/</span> <span aria-current="page">{data.id}</span>
      </nav>

      <div className={styles.titleRow}>
        <h1 className={styles.title}>
          <Link to="/requirements" aria-label="Back to requirements" className={styles.back}><Icon name="arrowLeft" size={20} /></Link>
          <Icon name="file" size={24} className={styles.docIcon} />
          {data.id} {data.title}
          {analysis && analysis.externalId !== data.id ? <Badge tone="gray">ext: {analysis.externalId}</Badge> : null}
          <Badge tone={statusTone[data.status] ?? 'gray'}>{data.status}</Badge>
          {analysis?.imported ? <Badge tone="gray">imported</Badge> : null}
        </h1>
        <div className={styles.titleActions}>
          <Button leftIcon="edit">Edit Requirement</Button>
          <Button leftIcon="download">Export</Button>
          <IconButton bordered icon="moreH" label="More actions" />
        </div>
      </div>

      <div className={styles.layout}>
        <div className={styles.main}>
          <Card padded={false}>
            <div className={styles.tabs}>
              <Tabs tabs={TABS} active={tab} onChange={handleTabChange} label="Requirement sections" idPrefix="req" />
            </div>
            <div id="sec-statement" role="tabpanel" aria-labelledby="req-tab-statement" className={styles.statement}>
              <p>{data.statement}</p>
              <dl className={styles.metaGrid}>
                <div><dt>Priority:</dt><dd>{analysis?.imported ? '—' : data.priority}</dd></div>
                <div><dt>Source:</dt><dd>{data.source}</dd></div>
                <div><dt>Owner:</dt><dd>{data.owner}</dd></div>
                <div><dt>Last Updated:</dt><dd>{formatDateTime(data.updatedAt)}</dd></div>
              </dl>
            </div>
          </Card>

          {analysis && !analysis.imported ? (
            <Card id="sec-analysis">
              <CardHeader title="Analysis" icon="sparkles" />
              <dl className={styles.inputs}>
                <div>
                  <dt>Impact ({analysis.impact}) &amp; priority rationale</dt>
                  <dd>{analysis.impactRationale} {analysis.priorityRationale}</dd>
                </div>
                {analysis.qualityIssues.length > 0 ? (
                  <div>
                    <dt>Source quality issues</dt>
                    <dd>{analysis.qualityIssues.join('; ')}</dd>
                  </div>
                ) : null}
              </dl>
            </Card>
          ) : null}

          {analysis && currentProject ? <Attachments projectId={currentProject.id} reqRef={id} /> : null}

          {analysis && currentProject ? <ArchitectureBundle projectId={currentProject.id} reqRef={id} label={analysis.externalId} /> : <LegacyArchitecture data={data} />}

          {analysis && currentProject ? <TasksSection projectId={currentProject.id} requirement={analysis} onTasksChanged={reload} /> : null}

          <QualityEngineering projectId={currentProject?.id ?? ''} requirement={currentProject ? analysis : undefined} quality={data.quality} />
        </div>

        <aside className={styles.side}>
          <Card>
            <CardHeader title="Requirement Checklist" icon="list" />
            <ul className={styles.checklist}>
              {data.checklist.map((c) => (
                <li key={c.label} className={cx(c.state === 'warning' && styles.warn)}>
                  {c.state === 'done' ? <span className={styles.boxOn}><Icon name="check" size={13} strokeWidth={3} /></span> : null}
                  {c.state === 'pending' ? <span className={styles.boxOff} /> : null}
                  {c.state === 'warning' ? <Icon name="alert" size={18} /> : null}
                  <span>
                    {c.label}
                    <span className="sr-only"> — {c.state === 'done' ? 'complete' : c.state === 'pending' ? 'not complete' : 'needs attention'}</span>
                  </span>
                </li>
              ))}
            </ul>
          </Card>

          {analysis && currentProject ? <RequirementActions projectId={currentProject.id} requirement={analysis} onChanged={reload} /> : null}

          <div className={styles.lastEval}>
            <strong>Last Quality Evaluation</strong>
            <span>{formatDateTime(data.lastEvaluatedAt)}</span>
            <a href="#sec-quality">View Report <Icon name="external" size={14} /></a>
          </div>
        </aside>
      </div>
    </>
  );
}
