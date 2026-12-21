import { Fragment, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { requirementsService } from '@/services/requirementsService';
import { useAsync } from '@/hooks/useAsync';
import { useCan } from '@/app/useCan';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSession } from '@/app/SessionContext';
import { Icon, type IconName } from '@/components/icons/Icon';
import { Badge, Button, Card, Checkbox, DonutChart, DotLabel, ErrorState, PageHeader, Spinner } from '@/components/ui';
import type { Level, MoSCoW, Requirement, RequirementStatus } from '@/types';
import { formatDateTime } from '@/utils/format';
import { downloadCsv } from '@/utils/csv';
import { groupByModule } from './requirementUtils';
import { STATUSES, levelDot, levelRank, moscowRank, moscowTone, statusTone } from './tones';
import { RequirementRowDetail } from './RequirementRowDetail';
import styles from './Requirements.module.css';

type SortKey = 'rank' | 'priority' | 'moscow';
const MOSCOW: MoSCoW[] = ['Must', 'Should', 'Could', "Won't"];
const LEVELS: Level[] = ['High', 'Medium', 'Low'];
const moscowColors: Record<MoSCoW, string> = { Must: '#1f6fe5', Should: '#4bb3a0', Could: '#b9a8ef', "Won't": '#cdd3dd' };

const GROUP_KEY = 'aae.requirements.groupBy';
const COLLAPSED_KEY = 'aae.requirements.collapsed';
const FILTERS_KEY = 'aae.requirements.showFilters';
type GroupBy = 'none' | 'module';

const toggleIn = <T,>(set: Set<T>, value: T) => {
  const next = new Set(set);
  if (next.has(value)) next.delete(value);
  else next.add(value);
  return next;
};

/** Browser storage can be missing or blocked (private modes, policies): remembering is a nicety, never a requirement. */
const store = {
  get(key: string): string | null {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  },
  set(key: string, value: string): void {
    try {
      localStorage.setItem(key, value);
    } catch {
      /* not remembered */
    }
  },
};

function readCollapsed(key: string): Set<string> {
  try {
    const raw: unknown = JSON.parse(store.get(key) ?? '[]');
    return new Set(Array.isArray(raw) ? raw.filter((x): x is string => typeof x === 'string') : []);
  } catch {
    return new Set();
  }
}

export default function RequirementsPage() {
  useDocumentTitle('Requirements');
  const { currentProject, projectsError, refreshProjects } = useSession();
  const projectId = currentProject?.id;
  const canWrite = useCan('requirements');
  const list = useAsync(() => (projectId ? requirementsService.list(projectId) : Promise.resolve([])), [projectId]);
  const summary = useAsync(() => (projectId ? requirementsService.summary(projectId) : Promise.resolve(undefined)), [projectId]);
  const reloadAll = () => {
    list.reload();
    summary.reload();
  };

  const [search, setSearch] = useState('');
  const [moscowFilter, setMoscowFilter] = useState<Set<MoSCoW>>(new Set(['Must', 'Should', 'Could']));
  const [impactFilter, setImpactFilter] = useState<Set<Level>>(new Set(LEVELS));
  const [statusFilter, setStatusFilter] = useState<Set<RequirementStatus>>(new Set(STATUSES));
  const [sort, setSort] = useState<{ key: SortKey; dir: 'asc' | 'desc' }>({ key: 'rank', dir: 'asc' });
  const [expanded, setExpanded] = useState<string | null>(null);
  const [showFilters, setShowFilters] = useState(() => store.get(FILTERS_KEY) !== 'hidden');  // hiding them gives the table the full width
  const toggleFilters = () => {
    store.set(FILTERS_KEY, showFilters ? 'hidden' : 'shown');
    setShowFilters(!showFilters);
  };
  // Grouping by module: the choice, and which module sections are collapsed, are remembered (per browser; the sections per project).
  const [groupBy, setGroupBy] = useState<GroupBy>(() => (store.get(GROUP_KEY) === 'module' ? 'module' : 'none'));
  const collapsedKey = `${COLLAPSED_KEY}.${projectId ?? ''}`;
  const [collapsedState, setCollapsedState] = useState<{ key: string; modules: Set<string> }>(() => ({ key: collapsedKey, modules: readCollapsed(collapsedKey) }));
  const collapsed = collapsedState.key === collapsedKey ? collapsedState.modules : readCollapsed(collapsedKey);  // another project: its own sections
  const saveCollapsed = (modules: Set<string>) => {
    store.set(collapsedKey, JSON.stringify([...modules]));
    setCollapsedState({ key: collapsedKey, modules });
  };
  const toggleGroup = (module: string) => saveCollapsed(toggleIn(collapsed, module));
  const chooseGroupBy = (value: GroupBy) => {
    store.set(GROUP_KEY, value);
    setGroupBy(value);
  };

  const rows = useMemo(() => {
    const term = search.trim().toLowerCase();
    const rank = (r: Requirement) => (sort.key === 'rank' ? r.rank : sort.key === 'priority' ? levelRank[r.priority] : moscowRank[r.moscow]);
    return (list.data ?? [])
      .filter((r) => (r.imported || (moscowFilter.has(r.moscow) && impactFilter.has(r.impact))) && statusFilter.has(r.status ?? 'In Review'))
      .filter((r) => !term || `${r.id} ${r.externalId} ${r.title}`.toLowerCase().includes(term))
      .sort((a, b) => Number(a.imported ?? false) - Number(b.imported ?? false) || (sort.dir === 'desc' ? rank(b) - rank(a) : rank(a) - rank(b)) || a.id.localeCompare(b.id));
  }, [list.data, search, moscowFilter, impactFilter, statusFilter, sort]);


  const groups = useMemo(() => (groupBy === 'module' ? groupByModule(rows).map((g) => ({ module: g.module as string | null, items: g.items })) : [{ module: null as string | null, items: rows }]), [groupBy, rows]);
  const modules = groups.flatMap((g) => (g.module === null ? [] : [g.module]));

  const sortBy = (key: SortKey) =>
    setSort((s) => (s.key === key ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: key === 'rank' ? 'asc' : 'desc' }));
  const ariaSort = (key: SortKey) => (sort.key === key ? (sort.dir === 'desc' ? 'descending' : 'ascending') : 'none');

  const renderRow = (r: Requirement) => {
          const open = expanded === r.id;
          return (
            <Fragment key={r.id}>
              <tr className={open ? styles.rowOpen : undefined}>
                <td className={styles.rankCell}>{r.rank}</td>
                <td>
                  <button type="button" className={styles.expandBtn} aria-expanded={open} aria-controls={`req-${r.id}`} onClick={() => setExpanded(open ? null : r.id)}>
                    <Icon name={open ? 'chevronUp' : 'chevronRight'} size={14} />
                    <span className={styles.idCell}>
                      <span>{r.id}</span>
                      {r.externalId !== r.id && <span className={styles.extId}>{r.externalId}</span>}
                    </span>
                  </button>
                </td>
                <td>
                  {r.title}
                  {r.overridden && (
                    <span className={styles.humanTag} title={`Agent suggested ${r.agentPriority} (rank ${r.agentRank})`}>
                      <Icon name="edit" size={12} /> adjusted
                    </span>
                  )}
                </td>
                <td>
                  <Badge tone={statusTone[r.status ?? 'In Review']}>{r.status ?? 'In Review'}</Badge>
                  {(r.tasksTotal ?? 0) > 0 && <span className={styles.muted} title="Task tickets done"> {r.tasksDone}/{r.tasksTotal} tasks</span>}
                  {r.suggestedStatus && <span className={styles.muted} title={`The tickets suggest: ${r.suggestedStatus}`}> → {r.suggestedStatus}?</span>}
                </td>
                {r.imported ? <td colSpan={5} className={styles.muted}>Imported as already implemented, not scored</td> : (
                <>
                <td>
                  <Badge tone={moscowTone[r.moscow]}>{r.moscow}</Badge>
                </td>
                <td>
                  {r.priority === 'High' ? (
                    <DotLabel tone="red">High</DotLabel>
                  ) : (
                    <Badge tone="purple">
                      <span className={styles.purpleDot} aria-hidden /> {r.priority}
                    </Badge>
                  )}
                </td>
                <td>
                  <DotLabel tone={levelDot[r.impact]}>{r.impact}</DotLabel>
                </td>
                <td>
                  <DotLabel tone={levelDot[r.effort]}>{r.effort}</DotLabel>
                </td>
                <td>
                  <Badge tone="blue" title={r.quadrantLabel}>{r.quadrant}</Badge>
                </td>
                </>
                )}
              </tr>
              {open && (
                <tr id={`req-${r.id}`} className={styles.detailRow}>
                  <td colSpan={9}>
                    <RequirementRowDetail req={r} projectId={projectId ?? ""} onChanged={reloadAll} />
                  </td>
                </tr>
              )}
            </Fragment>
          );
  };

  const exportCsv = () =>
    downloadCsv(
      `${currentProject?.id ?? 'project'}-requirements.csv`,
      rows.map((r) => ({ Rank: r.rank, ID: r.id, 'External ID': r.externalId, Status: r.status, Tasks: r.tasks.length, Title: r.title, MoSCoW: r.moscow, Priority: r.priority, Impact: r.impact, Effort: r.effort, Quadrant: r.quadrant, 'Effort (tokens)': r.effortTokens, Wiegers: r.wiegers.score, 'Human adjusted': r.overridden ? 'yes' : 'no', Imported: r.imported ? 'yes' : 'no' })),
    );

  if (!currentProject) return <ErrorState message={projectsError ?? 'No project selected. Create or select a project first.'} onRetry={() => void refreshProjects()} />;
  if (list.error) return <ErrorState message={list.error.message || 'Could not load requirements.'} onRetry={list.reload} />;

  const s = summary.data;
  return (
    <>
      <PageHeader
        title="Requirements"
        description="Prioritized backlog of requirements with quality and effort insights."
        actions={
          <>
            {s?.lastUpdated && (
              <span className={styles.updated}>
                <Icon name="refresh" size={16} /> Last updated: {formatDateTime(s.lastUpdated)}
              </span>
            )}
            <Link to="/requirements/new">
              <Button leftIcon="plus" disabled={!canWrite}>Add requirement</Button>
            </Link>
            <Link to="/requirements/import">
              <Button leftIcon="upload" disabled={!canWrite} title="Add requirements that are already implemented">Import existing requirements</Button>
            </Link>
            <Link to="/requirements/analyze">
              <Button variant="primary" leftIcon="sparkles" disabled={!canWrite}>
                Analyze document
              </Button>
            </Link>
          </>
        }
      />

      <div className={`${styles.layout} ${showFilters ? '' : styles.layoutFull}`}>
        <Card padded={false} className={styles.backlog}>
          <div className={styles.backlogHeader}>
            <h2 className={styles.backlogTitle}>
              Prioritized Backlog <Icon name="filter" size={16} />
              <span className={styles.method}>
                <span className={styles.greenDot} aria-hidden /> MoSCoW
              </span>
            </h2>
            <div className={styles.backlogTools}>
              <label className={styles.search}>
                <span className="sr-only">Search requirements</span>
                <input type="search" placeholder="Search requirements..." value={search} onChange={(e) => setSearch(e.target.value)} />
                <Icon name="search" size={16} />
              </label>
              <label className={styles.groupBy}>
                <span>Group by</span>
                <select aria-label="Group by" value={groupBy} onChange={(e) => chooseGroupBy(e.target.value as GroupBy)}>
                  <option value="none">None</option>
                  <option value="module">Module</option>
                </select>
              </label>
              {groupBy === 'module' && modules.length > 1 && (
                <Button onClick={() => saveCollapsed(collapsed.size >= modules.length && modules.every((m) => collapsed.has(m)) ? new Set() : new Set(modules))}>
                  {modules.every((m) => collapsed.has(m)) ? 'Expand all' : 'Collapse all'}
                </Button>
              )}
              <Button leftIcon="filter" onClick={toggleFilters} aria-expanded={showFilters} aria-controls="requirements-filters">
                {showFilters ? 'Hide filters' : 'Show filters'}
              </Button>
              <Button leftIcon="download" onClick={exportCsv} disabled={!rows.length}>
                Export
              </Button>
            </div>
          </div>

          {list.loading && !list.data ? (
            <Spinner label="Loading requirements" />
          ) : (
            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th scope="col" aria-sort={ariaSort('rank')}>
                      <button type="button" className={styles.sortBtn} onClick={() => sortBy('rank')}>
                        # <Icon name={sort.key === 'rank' && sort.dir === 'desc' ? 'arrowDown' : 'arrowUp'} size={14} />
                      </button>
                    </th>
                    <th scope="col">ID</th>
                    <th scope="col">Title</th>
                    <th scope="col">Status</th>
                    <th scope="col" aria-sort={ariaSort('moscow')}>
                      <button type="button" className={styles.sortBtn} onClick={() => sortBy('moscow')}>
                        MoSCoW <Icon name="chevronDown" size={14} />
                      </button>
                    </th>
                    <th scope="col" aria-sort={ariaSort('priority')}>
                      <button type="button" className={styles.sortBtn} onClick={() => sortBy('priority')}>
                        Priority <Icon name={sort.key === 'priority' && sort.dir === 'asc' ? 'arrowUp' : 'arrowDown'} size={14} />
                      </button>
                    </th>
                    <th scope="col">Impact</th>
                    <th scope="col">Effort</th>
                    <th scope="col">Quadrant</th>
                  </tr>
                </thead>
                <tbody>
                  {groups.map((g) => (
                    <Fragment key={g.module ?? 'all'}>
                      {g.module !== null && (
                        <tr className={styles.groupRow}>
                          <th scope="colgroup" colSpan={9}>
                            <button type="button" className={styles.groupBtn} aria-expanded={!collapsed.has(g.module)} onClick={() => toggleGroup(g.module!)}>
                              <Icon name={collapsed.has(g.module) ? 'chevronRight' : 'chevronDown'} size={14} />
                              <span>{g.module}</span>
                              <span className={styles.groupCount}>{g.items.length} requirement{g.items.length === 1 ? '' : 's'}</span>
                            </button>
                          </th>
                        </tr>
                      )}
                      {(g.module === null || !collapsed.has(g.module)) && g.items.map(renderRow)}
                    </Fragment>
                  ))}
                  {rows.length === 0 && (
                    <tr>
                      <td colSpan={9} className={styles.empty}>
                        {(list.data?.length ?? 0) === 0 ? (
                          <>
                            No requirements analysed yet for {currentProject.name}.{' '}
                            <Link to="/requirements/analyze">analyse a requirements document</Link> or <Link to="/requirements/new">add a requirement</Link>, or <Link to="/requirements/import">import the ones that are already implemented</Link>, to get a prioritised backlog.
                          </>
                        ) : (
                          'No requirements match the current filters.'
                        )}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        {showFilters && <div className={styles.side} id="requirements-filters">
          <Card>
            <div className={styles.sideHeader}>
              <h2 className={styles.sideTitle}>
                <Icon name="filter" size={18} /> Filters
              </h2>
              <Button
                variant="link"
                onClick={() => {
                  setMoscowFilter(new Set(MOSCOW));
                  setImpactFilter(new Set(LEVELS));
                  setStatusFilter(new Set(STATUSES));
                  setSearch('');
                }}
              >
                Clear all
              </Button>
            </div>
            <fieldset className={styles.filterGroup}>
              <legend>MoSCoW</legend>
              {MOSCOW.map((m) => (
                <Checkbox key={m} label={m} checked={moscowFilter.has(m)} onChange={() => setMoscowFilter((f) => toggleIn(f, m))} />
              ))}
            </fieldset>
            <fieldset className={styles.filterGroup}>
              <legend>Status</legend>
              {STATUSES.map((st) => (
                <Checkbox key={st} label={`${st}${s?.byStatus ? ` (${s.byStatus[st] ?? 0})` : ''}`} checked={statusFilter.has(st)} onChange={() => setStatusFilter((f) => toggleIn(f, st))} />
              ))}
            </fieldset>
            <fieldset className={styles.filterGroup}>
              <legend>Impact</legend>
              {LEVELS.map((l) => (
                <Checkbox key={l} label={l} checked={impactFilter.has(l)} onChange={() => setImpactFilter((f) => toggleIn(f, l))} />
              ))}
            </fieldset>
            <Button block leftIcon="sliders">
              More Filters
            </Button>
          </Card>

          {s && s.total > 0 && (
            <Card>
              <h2 className={styles.sideTitle}>
                <Icon name="chart" size={18} /> Quality Summary
              </h2>
              {s.runName && <p className={styles.muted}>Run: {s.runName}</p>}
              <p className={styles.muted}>Requirements</p>
              <p className={styles.total}>{s.total}</p>
              <p className={styles.muted}>By MoSCoW</p>
              <div className={styles.donutRow}>
                <DonutChart size={104} thickness={22} label="Requirements by MoSCoW" segments={MOSCOW.map((m) => ({ label: m, value: s.byMoscow[m], color: moscowColors[m] }))} />
                <ul className={styles.legend}>
                  {MOSCOW.map((m) => (
                    <li key={m}>
                      <span style={{ background: moscowColors[m] }} aria-hidden />
                      {m}
                      <strong>
                        {s.byMoscow[m]} ({Math.round((s.byMoscow[m] / s.total) * 100)}%)
                      </strong>
                    </li>
                  ))}
                </ul>
              </div>
              <dl className={styles.stats}>
                {(
                  [
                    ['chart', 'Avg. Wiegers Score', s.avgWiegers],
                    ['chart', 'High Impact Requirements', `${s.highImpact} (${Math.round((s.highImpact / s.total) * 100)}%)`],
                    ['chart', 'Estimated Effort (Total)', `${s.estimatedEffort.toLocaleString()} ${s.estimatedEffortUnit}`],
                    ['edit', 'Adjusted by humans', s.overridden],
                  ] as Array<[IconName, string, string | number]>
                ).map(([icon, k, v]) => (
                  <div key={k}>
                    <dt>
                      <Icon name={icon} size={15} /> {k}
                    </dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
              {s.summary && <p className={styles.muted}>{s.summary}</p>}
              <a className={styles.exportLink} href={requirementsService.exportUrl(currentProject.id, s.runId ?? 'latest', 'md')}>
                Download backlog (Markdown)
              </a>
            </Card>
          )}
        </div>}
      </div>
    </>
  );
}
