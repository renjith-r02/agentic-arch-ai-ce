import { Fragment } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { overviewService } from '@/services/overviewService';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSession } from '@/app/SessionContext';
import { Icon, type IconName } from '@/components/icons/Icon';
import { Badge, Button, Card, DonutChart, ErrorState, PageHeader, Spinner, type Tone } from '@/components/ui';
import type { MoSCoW, Overview, OverviewProject, OverviewRepository, Project } from '@/types';
import { formatDate, formatDateTime } from '@/utils/format';
import styles from './Overview.module.css';

const MOSCOW: MoSCoW[] = ['Must', 'Should', 'Could', "Won't"];
const moscowColors: Record<MoSCoW, string> = { Must: '#1f6fe5', Should: '#4bb3a0', Could: '#b9a8ef', "Won't": '#cdd3dd' };
const statusTone: Record<string, Tone> = { Active: 'green', Maintenance: 'gray', Archived: 'orange' };
const repoTone: Record<OverviewRepository['status'], Tone> = { registered: 'gray', scanning: 'blue', scanned: 'green', failed: 'red' };
const n = (v: number) => v.toLocaleString();

function Kpi({ icon, label, value, sub }: { icon: IconName; label: string; value: string | number; sub?: string }) {
  return (
    <Card className={styles.kpi}>
      <span className={styles.kpiLabel}><Icon name={icon} size={15} /> {label}</span>
      <span className={styles.kpiValue}>{typeof value === 'number' ? n(value) : value}</span>
      {sub && <span className={styles.kpiSub}>{sub}</span>}
    </Card>
  );
}

function Readiness({ value }: { value: number }) {
  const color = value >= 70 ? 'var(--color-success)' : value >= 40 ? '#f2c12e' : 'var(--color-danger)';
  return (
    <span title={`Knowledge readiness ${value}%`}>
      <span className={styles.bar}><span className={styles.barFill} style={{ width: `${value}%`, background: color }} /></span>
      {value}%
    </span>
  );
}

/** Portfolio overview: all projects, the knowledge repositories of each project, and the standards. */
export default function OverviewPage() {
  useDocumentTitle('Overview');
  const navigate = useNavigate();
  const { setCurrentProject, currentProject } = useSession();
  const { data, error, loading, reload } = useAsync(() => overviewService.get(), []);

  if (error) return <ErrorState message={error.message || 'Could not load the overview.'} onRetry={reload} />;
  if (loading || !data) return <Spinner label="Loading overview" />;

  const t: Overview['totals'] = data.totals;
  const open = (p: Project, to: string) => {
    setCurrentProject(p);
    navigate(to);
  };
  const projectName = (id: string) => data.projects.find((p) => p.project.id === id)?.project.name ?? id;
  const statusSummary = Object.entries(t.projectsByStatus).map(([k, v]) => `${v} ${k.toLowerCase()}`).join(' · ');
  const byCategory = data.standards.reduce<Record<string, Overview['standards']>>((acc, s) => ((acc[s.categoryLabel] ??= []).push(s), acc), {});

  return (
    <>
      <PageHeader
        title="Overview"
        description="All projects, their knowledge repositories and the standards that apply, in one place."
        actions={<Button leftIcon="refresh" onClick={reload}>Refresh</Button>}
      />

      <div className={styles.kpis}>
        <Kpi icon="folder" label="Projects" value={t.projects} sub={statusSummary} />
        <Kpi icon="github" label="Knowledge repositories" value={t.repositories} sub={`${t.repositoriesScanned} scanned · ${t.stacks.length} stack${t.stacks.length === 1 ? '' : 's'}`} />
        <Kpi icon="database" label="Code graph nodes" value={t.graphNodes} sub={`${n(t.codeIndexPoints)} chunks in the code index`} />
        <Kpi icon="file" label="Requirements" value={t.requirements} sub={`${t.requirementsAnalyzed} analyzed · ${t.briefs} briefs saved`} />
        <Kpi icon="shield" label="Standards" value={t.standards} sub={`${t.standardsPublished} published · ${t.standardsWithDraft} draft${t.standardsWithDraft === 1 ? '' : 's'}`} />
      </div>

      <div className={styles.top}>
        <Card padded={false}>
          <div className={styles.sectionHead} style={{ padding: '14px 16px 0' }}>
            <h2 className={styles.sectionTitle}><Icon name="folder" size={18} /> Projects ({t.projects})</h2>
            <Link to="/projects/new">Onboard a project</Link>
          </div>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col">Project</th><th scope="col">Status</th><th scope="col">Team</th>
                  <th scope="col" className={styles.num}>Repos</th><th scope="col" className={styles.num}>Requirements</th><th scope="col" className={styles.num}>Analyzed</th>
                  <th scope="col" className={styles.num}>Briefs</th><th scope="col">Updated</th><th scope="col"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {data.projects.map((p: OverviewProject) => (
                  <tr key={p.project.id}>
                    <td>
                      <div className={styles.name}>{p.project.name}{currentProject?.id === p.project.id && <> <Badge tone="blue">current</Badge></>}</div>
                      <div className={styles.muted}>{p.project.description}</div>
                    </td>
                    <td><Badge tone={statusTone[p.project.status] ?? 'gray'}>{p.project.status}</Badge></td>
                    <td>{p.project.team}</td>
                    <td className={styles.num}>{p.repositories.length}</td>
                    <td className={styles.num}>{p.requirements.total}</td>
                    <td className={styles.num}>{p.requirements.analyzed}/{p.requirements.total}</td>
                    <td className={styles.num}>{p.briefs}</td>
                    <td>{formatDate(p.project.updatedAt)}</td>
                    <td><Button size="sm" onClick={() => open(p.project, '/requirements')} aria-label={`Open ${p.project.name}`}>Open</Button></td>
                  </tr>
                ))}
                {data.projects.length === 0 && <tr><td colSpan={9} className={styles.empty}>No projects yet.</td></tr>}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <h2 className={styles.sectionTitle}><Icon name="chart" size={18} /> Requirements by MoSCoW</h2>
          <p className={styles.muted}>Across all projects</p>
          <DonutChart size={120} thickness={24} label="Requirements by MoSCoW" segments={MOSCOW.map((m) => ({ label: m, value: t.byMoscow[m], color: moscowColors[m] }))}>
            <strong>{t.requirements}</strong>
          </DonutChart>
          <ul className={styles.legend}>
            {MOSCOW.map((m) => <li key={m}><span style={{ background: moscowColors[m] }} aria-hidden />{m}<strong>{t.byMoscow[m]}</strong></li>)}
          </ul>
        </Card>
      </div>

      <section className={styles.section} aria-labelledby="ov-repos">
        <div className={styles.sectionHead}>
          <h2 id="ov-repos" className={styles.sectionTitle}><Icon name="github" size={18} /> Knowledge repositories by project</h2>
          <span className={styles.muted}>Graph (FalkorDB) and code index (Qdrant) sizes as of each repository's last scan</span>
        </div>
        {data.projects.map((p) => (
          <Card key={p.project.id} className={styles.projectCard} aria-label={`Repositories of ${p.project.name}`}>
            <div className={styles.projectCardHead}>
              <div>
                <h3 className={styles.name}>{p.project.name}</h3>
                <span className={styles.muted}>{p.repositories.length} repositor{p.repositories.length === 1 ? 'y' : 'ies'} · graph <code>aae_{p.project.id}</code></span>
              </div>
              <Button size="sm" onClick={() => open(p.project, '/repositories')}>Manage repositories</Button>
            </div>
            {p.repositories.length === 0 ? (
              <p className={styles.empty}>No repositories onboarded yet.</p>
            ) : (
              <div className={styles.tableWrap}>
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th scope="col">Repository</th><th scope="col">Stacks</th><th scope="col">Status</th>
                      <th scope="col" className={styles.num}>Graph nodes</th><th scope="col" className={styles.num}>Code chunks</th><th scope="col">Readiness</th><th scope="col">Last scan</th>
                    </tr>
                  </thead>
                  <tbody>
                    {p.repositories.map((r) => (
                      <tr key={r.id}>
                        <td>
                          <div className={styles.name}>{r.name} {r.autoSync && <Badge tone="purple">auto-sync</Badge>}</div>
                          <div className={styles.muted} title={r.path}>{r.branch ? `${r.branch} · ` : ''}{r.visibility}</div>
                        </td>
                        <td><div className={styles.chips}>{r.stacks.length ? r.stacks.map((s) => <span key={s} className={styles.chip}>{s}</span>) : <span className={styles.muted}>—</span>}</div></td>
                        <td><Badge tone={repoTone[r.status]}>{r.status}</Badge></td>
                        <td className={styles.num}>{n(r.graphNodes)}</td>
                        <td className={styles.num}>{n(r.codeIndexPoints)}</td>
                        <td><Readiness value={r.readiness} /></td>
                        <td>{r.lastScanAt ? formatDateTime(r.lastScanAt) : <span className={styles.muted}>never</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        ))}
      </section>

      <section className={styles.section} aria-labelledby="ov-std">
        <div className={styles.sectionHead}>
          <h2 id="ov-std" className={styles.sectionTitle}><Icon name="shield" size={18} /> Standards</h2>
          <Link to="/standards">Manage standards</Link>
        </div>
        <Card padded={false}>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col">Standard</th><th scope="col">Published</th><th scope="col" className={styles.num}>Rules</th><th scope="col">Applies to</th><th scope="col">Updated</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(byCategory).map(([label, items]) => (
                  <Fragment key={label}>
                    <tr><th scope="rowgroup" colSpan={5} style={{ background: 'var(--color-surface-muted)', fontWeight: 600 }}>{label}</th></tr>
                    {items.map((s) => (
                      <tr key={s.id}>
                        <td>
                          <Link to={`/standards?category=${s.category}&std=${encodeURIComponent(s.id)}`} className={styles.name}>{s.title}</Link>
                          {s.techStack && <div className={styles.muted}>{s.techStack}</div>}
                        </td>
                        <td>{s.latestPublished ? <Badge tone="green">v{s.latestPublished}</Badge> : <Badge tone="gray">unpublished</Badge>}{s.hasDraft && <> <Badge tone="blue">draft</Badge></>}</td>
                        <td className={styles.num}>{s.ruleCount}</td>
                        <td>{s.appliesTo.length ? s.appliesTo.map((id) => projectName(id)).join(', ') : <span className={styles.muted}>no project yet</span>}</td>
                        <td>{formatDate(s.updatedAt.slice(0, 10))}</td>
                      </tr>
                    ))}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <p className={styles.muted} style={{ marginTop: 8 }}>
          Coding standards apply to projects with a repository of that stack; security, architecture and testing standards apply to every project.
        </p>
      </section>
    </>
  );
}
