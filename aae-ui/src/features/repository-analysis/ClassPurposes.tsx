import { Fragment, useState } from 'react';
import { Link } from 'react-router-dom';
import { repositoryService } from '@/services/repositoryService';
import { useAsync } from '@/hooks/useAsync';
import { useCan } from '@/app/useCan';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Card, CardHeader } from '@/components/ui';
import type { ClassPurpose, RequirementMatch, Repository, Traceability } from '@/types';
import { groupByRepository } from './groupByRepository';
import { categoryTone, matchTitle, strength } from './purposeUi';
import styles from './RepositoryAnalysis.module.css';

const keyOf = (c: ClassPurpose) => `${c.repositoryId}|${c.path}|${c.name}`;

/**
 * The project's classes by repository, below all the repositories: which requirements each class serves and the traceability coverage with its gaps.
 * Collapsed by default (and nothing is loaded until it is opened).
 */
export function ClassPurposes({ projectId, repos }: { projectId: string; repos: Repository[] }) {
  const [open, setOpen] = useState(false);
  const total = repos.reduce((n, r) => n + (r.summary.classPurposes?.classes ?? 0), 0);
  return (
    <Card id="class-purposes">
      <CardHeader
        title={
          <button type="button" className={styles.toggle} aria-expanded={open} aria-controls="class-purposes-body" onClick={() => setOpen((o) => !o)}>
            <Icon name={open ? 'chevronDown' : 'chevronRight'} size={16} /> Classes by repository
            {total > 0 && <span className={styles.muted}> · {total} classes</span>}
          </button>
        }
        icon="layers"
        subtitle="Each class is described by what it is for and embedded when its repository is scanned (local jina model, free). Requirements are matched to classes through those embeddings."
      />
      {open && (
        <div id="class-purposes-body">
          <ClassPurposesBody projectId={projectId} repos={repos} />
        </div>
      )}
    </Card>
  );
}

function ClassPurposesBody({ projectId, repos }: { projectId: string; repos: Repository[] }) {
  const canWrite = useCan('repositories');
  const [category, setCategory] = useState('');
  const [q, setQ] = useState('');
  const classes = useAsync(() => repositoryService.classes(projectId, { category: category || undefined, q: q || undefined }), [projectId, category, q]);
  const [open, setOpen] = useState<string>();
  const [matches, setMatches] = useState<Record<string, RequirementMatch[]>>({});
  const [trace, setTrace] = useState<Traceability>();
  const [busy, setBusy] = useState<string>();
  const [note, setNote] = useState<string>();
  const [error, setError] = useState<string>();

  const run = async (what: string, fn: () => Promise<void>) => {
    setBusy(what);
    setError(undefined);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.');
    } finally {
      setBusy(undefined);
    }
  };
  const showRequirements = (c: ClassPurpose) => {
    setOpen((o) => (o === keyOf(c) ? undefined : keyOf(c)));
    if (!matches[keyOf(c)]) void run('match', async () => { const r = await repositoryService.requirementsForClass(projectId, c.name, c.path); setMatches((m) => ({ ...m, [keyOf(c)]: r.requirements })); });
  };
  const rebuild = () => run('rebuild', async () => {
    const scanned = repos.filter((r) => r.lastScanAt);
    let embedded = 0;
    for (const r of scanned) embedded += (await repositoryService.describe(projectId, r.id)).embedded;
    setNote(`Described the classes of ${scanned.length} repositor${scanned.length === 1 ? 'y' : 'ies'}; ${embedded} embedded (unchanged classes are never re-embedded).`);
    classes.reload();
  });
  const refine = () => {
    if (!window.confirm('Ask the LLM for better one-line purposes of classes without a docstring? This costs tokens (batched, at most 120 classes, names and operations only, never source code).')) return;
    void run('refine', async () => {
      const scanned = repos.filter((r) => r.lastScanAt);
      for (const r of scanned) await repositoryService.refine(projectId, r.id);
      setNote('Refinement started as background jobs; reload the list in a minute.');
    });
  };

  const data = classes.data;
  const groups = groupByRepository(data?.classes ?? []);
  return (
    <>
      <div className={styles.row}>
        <Button size="sm" leftIcon="refresh" loading={busy === 'rebuild'} disabled={!canWrite || repos.every((r) => !r.lastScanAt)} onClick={() => void rebuild()}>Rebuild</Button>
        <Button size="sm" leftIcon="sparkles" loading={busy === 'refine'} disabled={!canWrite || repos.every((r) => !r.lastScanAt)} onClick={refine} title="Optional: costs LLM tokens">Refine with LLM</Button>
      </div>
      {note && <p className={styles.muted} role="status">{note}</p>}
      {error && <p className={styles.error} role="alert">{error}</p>}

      <div className={styles.row}>
        <label className={styles.field}>
          Category
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All ({data ? Object.values(data.categories).reduce((a, b) => a + b, 0) : 0})</option>
            {Object.entries(data?.categories ?? {}).map(([c, n]) => <option key={c} value={c}>{data?.categoryLabels[c as keyof typeof data.categoryLabels] ?? c} ({n})</option>)}
          </select>
        </label>
        <label className={styles.field}>
          Search
          <input type="search" aria-label="Search classes" placeholder="name, path or purpose" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <Button size="sm" leftIcon="target" loading={busy === 'trace'} onClick={() => void run('trace', async () => setTrace(await repositoryService.traceability(projectId)))}>Check traceability</Button>
      </div>

      {trace && (
        <div className={styles.trace} role="status" aria-label="Traceability">
          <strong>{trace.summary.covered} of {trace.summary.requirements} requirements</strong> are served by a class ({Math.round(trace.summary.coverage * 100)}%); {trace.summary.classesMatched} of {trace.summary.classes} classes serve a requirement.
          {trace.summary.uncovered.length > 0 && (
            <details>
              <summary>{trace.summary.uncovered.length} requirement{trace.summary.uncovered.length === 1 ? '' : 's'} with no matching class (gaps)</summary>
              <ul className={styles.gaps}>
                {trace.requirements.filter((r) => !r.covered).map((r) => <li key={r.id}><Link to={`/requirements/${encodeURIComponent(r.id)}`}>{r.externalId ?? r.id}</Link> {r.title}</li>)}
              </ul>
            </details>
          )}
        </div>
      )}

      {classes.error && <p className={styles.muted}>{classes.error.message}</p>}
      {data && data.classes.length === 0 && <p className={styles.muted}>{q || category ? 'No class matches.' : 'No classes yet. Scan a repository to describe its classes.'}</p>}
      {groups.map((g) => (
        <section key={g.repositoryId} className={styles.repoGroup} aria-label={`Classes of ${g.repository}`}>
          <h3 className={styles.repoTitle}>{g.repository} <span className={styles.muted}>{g.items.length} class{g.items.length === 1 ? '' : 'es'}</span></h3>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead><tr><th>Class</th><th>Category</th><th>Purpose</th><th><span className="sr-only">Requirements</span></th></tr></thead>
              <tbody>
                {g.items.map((c) => (
                  <Fragment key={keyOf(c)}>
                    <tr>
                      <td><strong>{c.name}</strong><p className={styles.muted}>{c.path}</p></td>
                      <td><Badge tone={categoryTone[c.category]}>{c.category}</Badge>{c.refined && <Badge tone="purple">LLM</Badge>}</td>
                      <td className={styles.summaryCell}>{c.summary}</td>
                      <td><Button size="sm" aria-expanded={open === keyOf(c)} aria-label={`Requirements served by ${c.name}`} onClick={() => showRequirements(c)}>Requirements</Button></td>
                    </tr>
                    {open === keyOf(c) && (
                      <tr>
                        <td colSpan={4}>
                          {!matches[keyOf(c)] ? <span className={styles.muted}>Matching…</span> : (
                            <ul className={styles.list} aria-label={`Requirements for ${c.name}`}>
                              {matches[keyOf(c)]!.map((r) => {
                                const s = strength(r);
                                return (
                                  <li key={r.id}>
                                    <Link to={`/requirements/${encodeURIComponent(r.id)}`}>{r.externalId ?? r.id}</Link> {r.title} <Badge tone={s.tone}>{s.label}</Badge>{' '}
                                    <span className={styles.muted} title={matchTitle(r)}>{r.score.toFixed(2)}{r.relevance !== null && ` · ${r.relevance.toFixed(1)}σ`}</span>
                                  </li>
                                );
                              })}
                            </ul>
                          )}
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </>
  );
}
