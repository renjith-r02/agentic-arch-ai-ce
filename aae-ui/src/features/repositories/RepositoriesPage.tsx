import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react';
import { repositoryService } from '@/services/repositoryService';
import { projectService } from '@/services/projectService';
import { requirementsService } from '@/services/requirementsService';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSession } from '@/app/SessionContext';
import { ClassPurposes } from '@/features/repository-analysis/ClassPurposes';
import { useCan } from '@/app/useCan';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Card, Checkbox, ErrorState, PageHeader, Spinner, type Tone } from '@/components/ui';
import type { AnalysisJob, Repository, RepositoryInspect, StackInfo } from '@/types';
import { formatDateTime } from '@/utils/format';
import styles from './Repositories.module.css';

const statusTone: Record<Repository['status'], Tone> = { registered: 'gray', scanning: 'blue', scanned: 'green', failed: 'red' };
const TOP_LABELS = ['Function', 'Class', 'File', 'AaeEndpoint', 'AaeDependency', 'AaeDockerfile', 'AaeScript', 'AaeSpringConfig'];
const VISIBILITY: Array<[Repository['visibility'], string]> = [['internal', 'Internal (Team Only)'], ['private', 'Private'], ['public', 'Public']];

/** One labelled row of the onboarding form: label (+ info) on the left, control on the right. */
function Row({ label, info, htmlFor, children }: { label: string; info?: string; htmlFor?: string; children: ReactNode }) {
  return (
    <div className={styles.formRow}>
      <label className={styles.rowLabel} htmlFor={htmlFor}>
        {label} {info && <Icon name="info" size={15} title={info} />}
      </label>
      <div className={styles.rowControl}>{children}</div>
    </div>
  );
}

function OnboardRepository({ projectId, stacks, onAdded, onInspect, onClose }: { projectId: string; stacks: StackInfo[]; onAdded: (job: AnalysisJob | null, repoId: string) => void; onInspect: (i: RepositoryInspect | undefined) => void; onClose: () => void }) {
  const [name, setName] = useState('');
  const [location, setLocation] = useState('');
  const [description, setDescription] = useState('');
  const [visibility, setVisibility] = useState<Repository['visibility']>('internal');
  const [branch, setBranch] = useState('');
  const [indexMarkdown, setIndexMarkdown] = useState(true);
  const [subdirs, setSubdirs] = useState(true);
  const [autoSync, setAutoSync] = useState(true);
  const [picked, setPicked] = useState<string[] | undefined>();
  const [inspect, setInspectState] = useState<RepositoryInspect>();
  const [busy, setBusy] = useState(false);
  const [guide, setGuide] = useState(false);
  const [error, setError] = useState<string>();

  const setInspect = (i: RepositoryInspect | undefined) => {
    setInspectState(i);
    onInspect(i);
  };

  const check = async () => {
    if (!location.trim()) return;
    setError(undefined);
    try {
      const i = await projectService.inspectRepository(location);
      setInspect(i);
      setPicked(undefined);
      if (i.ok && !name.trim() && i.name) setName(i.name);
      if (i.ok && !branch && i.branch) setBranch(i.branch);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not check the repository.');
    }
  };

  const detected = inspect?.stacks?.map((s) => s.id) ?? [];
  const selected = new Set(picked ?? detected);
  const valid = inspect?.ok && !inspect.projectId;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      const { job, repository } = await repositoryService.add(projectId, {
        location: location.trim(), name: name.trim() || undefined, branch: branch.trim() || undefined, stacks: picked,
        description: description.trim(), visibility, indexMarkdown, includeSubdirectories: subdirs, autoSync, scan: true,
      });
      setName(''); setLocation(''); setDescription(''); setBranch(''); setPicked(undefined); setInspect(undefined);
      onAdded(job, repository.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add the repository.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <form className={styles.onboard} aria-labelledby="onboard-title" onSubmit={(e) => void submit(e)}>
        <header className={styles.onboardHead}>
          <div>
            <h2 id="onboard-title" className={styles.onboardTitle}>
              <Icon name="folder" size={26} className={styles.folderIcon} /> Onboard Repository
            </h2>
            <p className={styles.muted}>Connect a repository to start ingesting and structuring knowledge.</p>
          </div>
          <Button type="button" rightIcon="external" onClick={() => setGuide((g) => !g)} aria-expanded={guide}>
            View Repository Guide
          </Button>
        </header>
        {guide && (
          <div className={styles.guide} role="note">
            <strong>How onboarding works</strong>
            <ol>
              <li>Enter a local folder or a git URL. AAE checks it and detects the technology stacks.</li>
              <li>A <code>.aae-repo.config</code> with this project's id is written into the repository.</li>
              <li>The scan reads code (CodeGraphContext) and stack assets (Docker, shell, Spring Boot, dependencies) into the project's FalkorDB graph.</li>
              <li>Generate Markdown docs or rescan any time; with auto-sync on, changes to the git state trigger a rescan.</li>
            </ol>
          </div>
        )}

        <Row label="Repository Name" info="Display name; defaults to the folder name" htmlFor="repo-name">
          <input id="repo-name" value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
          <span className={styles.counter}>{name.length}/100</span>
        </Row>
        <Row label="Repository URL" info="A local folder path or an HTTPS / SSH git URL" htmlFor="repo-url">
          <input id="repo-url" value={location} placeholder="/Users/me/code/my-service or https://github.com/acme/my-service" onChange={(e) => { setLocation(e.target.value); setInspect(undefined); }} onBlur={() => void check()} />
          {inspect && (
            <span className={valid ? styles.validTag : styles.invalidTag} role="status">
              <Icon name={valid ? 'checkCircle' : 'alert'} size={16} /> {valid ? 'Valid repository' : inspect.projectId ? `Already bound to project “${inspect.projectId}”` : inspect.message}
            </span>
          )}
        </Row>
        <Row label="Description" info="What this repository contains" htmlFor="repo-desc">
          <textarea id="repo-desc" rows={2} value={description} maxLength={500} onChange={(e) => setDescription(e.target.value)} />
          <span className={styles.counter}>{description.length}/500</span>
        </Row>
        <Row label="Visibility" info="Who can see this repository's knowledge" htmlFor="repo-vis">
          <select id="repo-vis" value={visibility} onChange={(e) => setVisibility(e.target.value as Repository['visibility'])}>
            {VISIBILITY.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </Row>
        <Row label="Default Branch" info="Branch to record (and to clone for git URLs)" htmlFor="repo-branch">
          <select id="repo-branch" value={branch} onChange={(e) => setBranch(e.target.value)}>
            <option value="">{inspect?.branch ? `${inspect.branch} (detected)` : 'Default branch'}</option>
            {Array.from(new Set(['main', 'develop', 'release', inspect?.branch].filter(Boolean) as string[])).map((b) => <option key={b} value={b}>{b}</option>)}
          </select>
        </Row>
        <Row label="Ingestion Settings" info="Applied on the next scan">
          <div className={styles.checks}>
            <Checkbox label="Index Markdown files (.md)" checked={indexMarkdown} onChange={(e) => setIndexMarkdown(e.target.checked)} />
            <Checkbox label="Include subdirectories" checked={subdirs} onChange={(e) => setSubdirs(e.target.checked)} />
            <Checkbox label="Auto-sync on push (recommended)" checked={autoSync} onChange={(e) => setAutoSync(e.target.checked)} />
          </div>
        </Row>
        {valid && (
          <Row label="Stacks to scan" info="Detected from marker files; untick to skip a stack">
            <fieldset className={styles.stacks}>
              <legend className="sr-only">Stacks to scan</legend>
              {stacks.map((s) => (
                <Checkbox key={s.id} label={<>{s.label} {detected.includes(s.id) && <Badge tone="green">detected</Badge>}</>} description={s.extraScanner}
                  checked={selected.has(s.id)} onChange={() => setPicked((cur) => { const base = cur ?? detected; return base.includes(s.id) ? base.filter((x) => x !== s.id) : [...base, s.id]; })} />
              ))}
            </fieldset>
          </Row>
        )}
        <div className={styles.submitRow}>
          <p className={styles.hint}>Writes a <code>.aae-repo.config</code> with this project's id into the repository and starts a scan.</p>
          <div className={styles.actions}>
            <Button onClick={onClose} disabled={busy}>Cancel</Button>
            <Button type="submit" variant="primary" leftIcon="plus" disabled={!location.trim() || busy} loading={busy}>Add repository</Button>
          </div>
        </div>
        {error && <p role="alert" className={styles.err}><Icon name="alert" size={16} /> {error}</p>}
      </form>
    </Card>
  );
}

function Readiness({ repos, selectedId, onSelect, estimate, busy, onKnowledgeGraph, onMarkdown }: {
  repos: Repository[]; selectedId: string | undefined; onSelect: (id: string) => void; estimate: RepositoryInspect | undefined; busy: boolean;
  onKnowledgeGraph: (r: Repository) => void; onMarkdown: (r: Repository) => void;
}) {
  const repo = repos.find((r) => r.id === selectedId) ?? repos[0];
  const preview = !repo && estimate?.ok ? { score: 20 + ((estimate.stacks?.length ?? 0) > 0 ? 20 : 0), notes: ['Estimate before scanning.'], scanned: false, label: 'Not scanned yet' } : undefined;
  const r = repo?.readiness ?? preview;
  const score = r?.score ?? 0;
  const tone = score >= 70 ? 'var(--color-success)' : score >= 40 ? '#f2c12e' : 'var(--color-danger)';
  const scanning = repo?.status === 'scanning';
  return (
    <Card>
      <div className={styles.readiness}>
        <div className={styles.readinessLeft}>
          <h2 className={styles.cardTitle}>Knowledge Readiness <Icon name="info" size={15} title="Confidence reflects coverage, structure and content quality" /></h2>
          {repos.length > 1 && (
            <label className={styles.pick}>
              <span className="sr-only">Repository</span>
              <select value={repo?.id} onChange={(e) => onSelect(e.target.value)}>{repos.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select>
            </label>
          )}
          <p className={styles.muted}>
            {!r ? 'Add a repository to see how ready its knowledge is.' : r.scanned ? (score >= 70 ? 'The repository is ready to generate outputs.' : 'The repository is scanned; some areas have limited coverage.') : 'Scan the repository to build its knowledge graph.'}
          </p>
          <div className={styles.barRow} role="progressbar" aria-valuenow={score} aria-valuemin={0} aria-valuemax={100} aria-label="Knowledge readiness">
            <div className={styles.bar}><div className={styles.barFill} style={{ width: `${score}%`, background: tone }} /></div>
            <strong>{score}%</strong>
          </div>
          <p className={styles.muted}>Confidence score reflects coverage, structure, and content quality.</p>
          {r && r.notes.length > 0 && <ul className={styles.notes}>{r.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
        </div>
        <div className={styles.readinessRight}>
          <h3 className={styles.outputTitle}>Choose an output to generate</h3>
          <div className={styles.outputs}>
            <button type="button" className={styles.outputMd} disabled={!repo || !repo.lastScanAt || busy} onClick={() => repo && onMarkdown(repo)}>
              <Icon name="file" size={26} />
              <span><strong>Generate Markdown</strong><small>Structured Markdown files for docs and publishing</small></span>
            </button>
            <button type="button" className={styles.outputKg} disabled={!repo || busy || scanning} onClick={() => repo && onKnowledgeGraph(repo)}>
              <Icon name="trace" size={26} />
              <span><strong>Generate Knowledge Graph</strong><small>Entities and relationships for deeper insights</small></span>
            </button>
          </div>
          {repo && !repo.lastScanAt && <p className={styles.hint}>Generate the knowledge graph first; Markdown is built from it.</p>}
        </div>
      </div>
    </Card>
  );
}

function RepoCard({ repo, stacks, job, busy, onScan, onRemove, onSave }: {
  repo: Repository; stacks: StackInfo[]; job?: AnalysisJob; busy: boolean; onScan: () => void; onRemove: () => void;
  onSave: (s: Parameters<typeof repositoryService.update>[2]) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [sel, setSel] = useState(repo.stacks.map((s) => s.id));
  const [desc, setDesc] = useState(repo.description);
  const [vis, setVis] = useState(repo.visibility);
  const [md, setMd] = useState(repo.indexMarkdown);
  const [sub, setSub] = useState(repo.includeSubdirectories);
  const [sync, setSync] = useState(repo.autoSync);
  const nodes = repo.summary.nodes ?? {};
  const scanning = repo.status === 'scanning' || job?.status === 'running' || job?.status === 'queued';
  const labels = TOP_LABELS.filter((l) => nodes[l]);
  return (
    <Card as="article" className={styles.repo}>
      <header className={styles.repoHead}>
        <div>
          <h3 className={styles.repoName}>
            <Icon name="github" size={18} /> {repo.name} <Badge tone={statusTone[scanning ? 'scanning' : repo.status]}>{scanning ? 'scanning' : repo.status}</Badge>
            <Badge tone="gray">{repo.visibility}</Badge>{repo.autoSync && <Badge tone="purple">auto-sync</Badge>}
          </h3>
          {repo.description && <p className={styles.muted}>{repo.description}</p>}
          <p className={styles.path} title={repo.path}>{repo.path}</p>
          <p className={styles.muted}>{repo.branch ? `branch ${repo.branch} · ` : ''}{repo.remoteUrl ? `${repo.remoteUrl} · ` : ''}id <code>{repo.id}</code></p>
        </div>
        <div className={styles.actions}>
          <Button size="sm" leftIcon="refresh" onClick={onScan} disabled={busy || scanning}>{repo.lastScanAt ? 'Rescan' : 'Scan'}</Button>
          <Button size="sm" onClick={() => setEditing((e) => !e)} aria-expanded={editing}>Settings</Button>
          <Button size="sm" onClick={onRemove} disabled={busy || scanning}>Remove</Button>
        </div>
      </header>
      <div className={styles.chips}>
        {repo.stacks.length === 0 && <span className={styles.muted}>No stacks detected</span>}
        {repo.stacks.map((s) => <span key={s.id} className={styles.chip} title={s.extraScanner || s.description}>{s.label}</span>)}
      </div>
      {editing && (
        <div className={styles.settings}>
          <label>Description<input value={desc} maxLength={500} onChange={(e) => setDesc(e.target.value)} /></label>
          <label>Visibility<select value={vis} onChange={(e) => setVis(e.target.value as Repository['visibility'])}>{VISIBILITY.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          <div className={styles.checks}>
            <Checkbox label="Index Markdown files (.md)" checked={md} onChange={(e) => setMd(e.target.checked)} />
            <Checkbox label="Include subdirectories" checked={sub} onChange={(e) => setSub(e.target.checked)} />
            <Checkbox label="Auto-sync on push" checked={sync} onChange={(e) => setSync(e.target.checked)} />
          </div>
          <fieldset className={styles.stacks}>
            <legend>Stacks to scan</legend>
            {stacks.map((s) => <Checkbox key={s.id} label={s.label} description={s.extraScanner} checked={sel.includes(s.id)} onChange={() => setSel((c) => (c.includes(s.id) ? c.filter((x) => x !== s.id) : [...c, s.id]))} />)}
          </fieldset>
          <Button size="sm" variant="primary" onClick={() => { onSave({ description: desc, visibility: vis, indexMarkdown: md, includeSubdirectories: sub, autoSync: sync, stacks: sel }); setEditing(false); }}>Save settings</Button>
        </div>
      )}
      {repo.lastScanAt ? (
        <dl className={styles.stats}>
          <div><dt>Graph nodes</dt><dd>{(repo.summary.totalNodes ?? 0).toLocaleString()}</dd></div>
          <div><dt>Relationships</dt><dd>{(repo.summary.totalRelationships ?? 0).toLocaleString()}</dd></div>
          {labels.map((l) => <div key={l}><dt>{l.replace('Aae', '')}</dt><dd>{nodes[l]}</dd></div>)}
          {repo.summary.codeIndex && <div title="Chunks of code, docs and assets in the Qdrant semantic index"><dt>Qdrant code index</dt><dd>{repo.summary.codeIndex.points.toLocaleString()}</dd></div>}
          <div><dt>Last scan</dt><dd>{formatDateTime(repo.lastScanAt)}{repo.lastScanSeconds != null ? ` · ${repo.lastScanSeconds}s` : ''}</dd></div>
        </dl>
      ) : (!scanning && <p className={styles.muted}>Not scanned yet.</p>)}
      {repo.lastScanError && repo.status === 'failed' && <pre className={styles.errBox} role="alert">{repo.lastScanError}</pre>}
      {job && (job.status === 'running' || job.status === 'queued' || job.status === 'failed') && (
        <ol className={styles.log} aria-label="Scan progress">
          {job.progress.slice(-8).map((l, i) => <li key={i}>{l}</li>)}
          {job.progress.length === 0 && <li>Starting…</li>}
        </ol>
      )}
    </Card>
  );
}

export default function RepositoriesPage() {
  useDocumentTitle('Repositories');
  const { currentProject, projectsError, refreshProjects } = useSession();
  const canWrite = useCan('repositories');
  const projectId = currentProject?.id;
  const repos = useAsync(() => (projectId ? repositoryService.list(projectId) : Promise.resolve([] as Repository[])), [projectId]);
  const graph = useAsync(() => (projectId ? repositoryService.graph(projectId).catch(() => undefined) : Promise.resolve(undefined)), [projectId]);
  const stacks = useAsync(() => repositoryService.stacks(), []);
  const [jobs, setJobs] = useState<Record<string, AnalysisJob>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: 'ok' | 'error'; text: string }>();
  const [selectedId, setSelectedId] = useState<string>();
  const [estimate, setEstimate] = useState<RepositoryInspect>();
  const [markdown, setMarkdown] = useState<{ text: string; filename: string; path: string }>();
  const [showOnboard, setShowOnboard] = useState(false);

  const reloadAll = useCallback(() => { repos.reload(); graph.reload(); }, [repos, graph]);
  const closeOnboard = () => {
    setShowOnboard(false);
    setEstimate(undefined);
  };
  const track = (job: AnalysisJob | null, repoId?: string) => {
    closeOnboard();
    if (job?.repositoryId) setJobs((j) => ({ ...j, [job.repositoryId!]: job }));
    if (repoId) setSelectedId(repoId);
    reloadAll();
  };

  const active = Object.values(jobs).filter((j) => j.status === 'queued' || j.status === 'running');
  const activeKey = active.map((j) => j.id + j.status).join('|');
  useEffect(() => {
    if (!active.length) return;
    const t = window.setInterval(async () => {
      const updated = await Promise.all(active.map((j) => requirementsService.getJob(j.id).catch(() => j)));
      setJobs((cur) => ({ ...cur, ...Object.fromEntries(updated.map((j) => [j.repositoryId!, j])) }));
      if (updated.some((j) => j.status === 'succeeded' || j.status === 'failed')) reloadAll();
    }, 1500);
    return () => window.clearInterval(t);
  }, [activeKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const anyScanning = useMemo(() => (repos.data ?? []).some((r) => r.status === 'scanning'), [repos.data]);
  useEffect(() => {
    if (!anyScanning || active.length) return;
    const t = window.setInterval(reloadAll, 2500);
    return () => window.clearInterval(t);
  }, [anyScanning, active.length]); // eslint-disable-line react-hooks/exhaustive-deps

  const act = async (fn: () => Promise<unknown>, ok?: string) => {
    setBusy(true);
    setMessage(undefined);
    try {
      await fn();
      if (ok) setMessage({ kind: 'ok', text: ok });
    } catch (e) {
      setMessage({ kind: 'error', text: e instanceof Error ? e.message : 'Something went wrong.' });
    } finally {
      setBusy(false);
      reloadAll();
    }
  };

  if (!currentProject) return <ErrorState message={projectsError ?? 'Select a project first.'} onRetry={() => void refreshProjects()} />;
  if (repos.error) return <ErrorState message={repos.error.message} onRetry={repos.reload} />;
  if (!repos.data || !stacks.data) return <Spinner label="Loading repositories" />;
  const g = graph.data;
  const pid = currentProject.id;

  return (
    <>
      <PageHeader
        title="Repositories"
        description="Onboard and manage repositories to build your knowledge base."
        actions={g && <span className={styles.graphInfo} title="FalkorDB graph of this project"><Icon name="database" size={16} /> {g.graph} · {g.totalNodes.toLocaleString()} nodes</span>}
      />
      {message && <p role={message.kind === 'error' ? 'alert' : 'status'} className={message.kind === 'error' ? styles.err : styles.ok}>{message.text}</p>}

      <div className={styles.stack}>
        <Readiness
          repos={repos.data}
          selectedId={selectedId}
          onSelect={setSelectedId}
          estimate={estimate}
          busy={busy}
          onKnowledgeGraph={(r) => void act(async () => track(await repositoryService.scan(pid, r.id), r.id))}
          onMarkdown={(r) => void act(async () => { const o = await repositoryService.generateMarkdown(pid, r.id); setMarkdown({ text: o.markdown, filename: o.filename, path: o.path }); })}
        />
        {showOnboard ? (
          <OnboardRepository projectId={pid} stacks={stacks.data} onAdded={track} onInspect={setEstimate} onClose={closeOnboard} />
        ) : (
          <Card>
            <div className={styles.onboardBar}>
              <div>
                <h2 className={styles.cardTitle}><Icon name="folder" size={20} className={styles.folderIcon} /> Onboard a repository</h2>
                <p className={styles.muted}>Connect another local folder or git repository to this project's knowledge base.</p>
              </div>
              <Button variant="primary" leftIcon="plus" disabled={!canWrite} onClick={() => setShowOnboard(true)} aria-expanded={false}>Onboard Repository</Button>
            </div>
          </Card>
        )}
        {markdown && (
          <Card>
            <div className={styles.mdHead}>
              <h2 className={styles.cardTitle}>{markdown.filename}</h2>
              <div className={styles.actions}>
                <Button size="sm" leftIcon="download" onClick={() => { const url = URL.createObjectURL(new Blob([markdown.text], { type: 'text/markdown' })); const a = document.createElement('a'); a.href = url; a.download = markdown.filename; a.click(); URL.revokeObjectURL(url); }}>Download</Button>
                <Button size="sm" onClick={() => setMarkdown(undefined)}>Close</Button>
              </div>
            </div>
            <p className={styles.muted}>Saved to {markdown.path}</p>
            <pre className={styles.md}>{markdown.text}</pre>
          </Card>
        )}
        {repos.data.length === 0 && <Card><p className={styles.muted}>No repositories yet. Onboard one above to build the project's code graph.</p></Card>}
        {repos.data.map((r) => (
          <RepoCard
            key={r.id}
            repo={r}
            stacks={stacks.data!}
            job={jobs[r.id]}
            busy={busy}
            onScan={() => void act(async () => track(await repositoryService.scan(pid, r.id), r.id))}
            onRemove={() => { if (window.confirm(`Remove ${r.name}? Its graph data and .aae-repo.config are deleted (the code itself is untouched).`)) void act(() => repositoryService.remove(pid, r.id), `${r.name} removed.`); }}
            onSave={(s) => void act(() => repositoryService.update(pid, r.id, s), 'Settings saved. Ingestion changes apply on the next scan.')}
          />
        ))}
        {repos.data.length > 0 && <ClassPurposes projectId={pid} repos={repos.data} />}
      </div>
    </>
  );
}
