import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { Level, Requirement } from '@/types';
import { requirementsService } from '@/services/requirementsService';
import { Icon } from '@/components/icons/Icon';
import { Avatar, Badge, Button } from '@/components/ui';
import { formatDateTime } from '@/utils/format';
import styles from './Requirements.module.css';

const LEVELS: Level[] = ['High', 'Medium', 'Low'];

function PriorityEditor({ req, projectId, onChanged }: { req: Requirement; projectId: string; onChanged: () => void }) {
  const [priority, setPriority] = useState<Level>(req.priority);
  const [rank, setRank] = useState<string>(String(req.rank));
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  const run = async (adj: Parameters<typeof requirementsService.adjustPriority>[2]) => {
    setBusy(true);
    setError(undefined);
    try {
      await requirementsService.adjustPriority(projectId, req.id, { by: 'ui-user', ...adj });
      setNote('');
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the change.');
    } finally {
      setBusy(false);
    }
  };

  const parsedRank = Number.parseInt(rank, 10);
  const rankOk = Number.isInteger(parsedRank) && parsedRank >= 1;

  return (
    <section className={styles.adjust} aria-label="Adjust priority">
      <h4 className={styles.miniTitle}>
        Priority review{' '}
        {req.overridden && (
          <Badge tone="purple">
            adjusted by a human
          </Badge>
        )}
      </h4>
      <p className={styles.muted}>
        Agent: <strong>{req.agentPriority}</strong> (rank {req.agentRank}) — {req.priorityRationale || 'no rationale recorded'}
      </p>
      <div className={styles.adjustRow}>
        <label>
          Priority
          <select value={priority} onChange={(e) => setPriority(e.target.value as Level)} disabled={busy}>
            {LEVELS.map((l) => (
              <option key={l}>{l}</option>
            ))}
          </select>
        </label>
        <label>
          Position
          <input type="number" min={1} value={rank} onChange={(e) => setRank(e.target.value)} disabled={busy} aria-invalid={!rankOk} />
        </label>
        <label className={styles.noteField}>
          Reason
          <input type="text" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Why are you changing it?" disabled={busy} />
        </label>
        <Button variant="primary" size="sm" disabled={busy || !rankOk} onClick={() => void run({ priority, rank: parsedRank, note })}>
          Save
        </Button>
        {req.overridden && (
          <Button size="sm" disabled={busy} onClick={() => void run({ clear: true, note: note || 'reverted' })}>
            Revert to agent
          </Button>
        )}
      </div>
      {error && (
        <p role="alert" className={styles.error}>
          {error}
        </p>
      )}
      {req.history.length > 0 && (
        <details className={styles.history}>
          <summary>Change history ({req.history.length})</summary>
          <ul>
            {[...req.history].reverse().map((h) => (
              <li key={h.at + h.by}>
                {formatDateTime(h.at)} · {h.by}: {h.priority ?? 'agent'} / {h.rank ?? 'agent'} {h.note && `— ${h.note}`}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

export function RequirementRowDetail({ req, projectId, onChanged }: { req: Requirement; projectId: string; onChanged: () => void }) {
  const w = req.wiegers;
  return (
    <div className={styles.expand}>
      <div className={styles.expandLeft}>
        <h3 className={styles.expandTitle}>
          {req.id} {req.title}
        </h3>
        <p className={styles.expandText}>{req.summary}</p>
        <dl className={styles.kv}>
          <div>
            <dt>IDs</dt>
            <dd>
              {req.id}
              {req.externalId !== req.id && <span className={styles.muted}> · external {req.externalId}</span>}
            </dd>
          </div>
          <div>
            <dt>Module</dt>
            <dd>
              {[req.module, req.subModule].filter(Boolean).join(' / ') || '—'}
            </dd>
          </div>
          <div>
            <dt>Owner</dt>
            <dd className={styles.owner}>
              <Avatar name={req.owner} size="sm" tone="blue" /> {req.owner}
            </dd>
          </div>
          {req.imported ? null : <>
          <div>
            <dt>Effort</dt>
            <dd>
              {req.effortTokens.toLocaleString()} coding tokens ({req.effort})
            </dd>
          </div>
          <div>
            <dt>Impact</dt>
            <dd>
              {req.impact} — {req.impactRationale}
            </dd>
          </div>
          </>}
        </dl>
        <Link to={`/requirements/${encodeURIComponent(req.id)}`} className={styles.specLink}>
          Open requirement <Icon name="arrowRight" size={14} />
        </Link>
        {req.specId && (
          <Link to={`/requirements/${req.specId}`} className={styles.specLink}>
            Open specification {req.specId} <Icon name="arrowRight" size={14} />
          </Link>
        )}
      </div>

      <div className={styles.expandRight}>
        {req.imported ? <p className={styles.muted}>Imported as already implemented: it was not analysed, so it has no priority, scores or tasks.</p> : <>
        <PriorityEditor key={`${req.id}-${req.history.length}`} req={req} projectId={projectId} onChanged={onChanged} />

        <section className={styles.wiegers} aria-label="Wiegers score">
          <div>
            <h4 className={styles.miniTitle}>Wiegers Priority</h4>
            <div className={styles.score}>{w.score}</div>
            <div className={styles.muted}>({w.band} value for cost &amp; risk)</div>
          </div>
          <dl className={styles.factors}>
            {(
              [
                ['Relative Benefit', w.benefit],
                ['Penalty for Failure', w.penalty],
                ['Cost', w.cost],
                ['Risk', w.risk],
              ] as const
            ).map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </section>
        </>}

        <div className={styles.twoCol}>
          <section>
            <h4 className={styles.miniTitle}>Tasks</h4>
            <ul className={styles.subtasks}>
              {req.taskDetails.map((t) => (
                <li key={t.title} title={t.description}>
                  <Icon name="checkCircle" size={16} /> {t.id && <strong>{t.id}</strong>} {t.title} <span className={styles.muted}>~{t.estCodingTokens.toLocaleString()} tokens</span>
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h4 className={styles.miniTitle}>Acceptance Criteria</h4>
            <ol className={styles.criteria}>
              {req.acceptanceCriteria.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ol>
            {(req.testCases?.length ?? 0) > 0 && (
              <>
                <h4 className={styles.miniTitle} style={{ marginTop: 12 }}>Test cases</h4>
                <ul className={styles.criteria} aria-label="Test cases">
                  {req.testCases!.map((c) => <li key={c.id}><strong>{c.id}</strong> {c.title}</li>)}
                </ul>
              </>
            )}
          </section>
        </div>

      </div>
    </div>
  );
}
