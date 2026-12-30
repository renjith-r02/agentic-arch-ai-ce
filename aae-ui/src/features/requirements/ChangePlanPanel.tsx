import type { ChangePlan, PlannedChange } from '@/types';
import { Icon } from '@/components/icons/Icon';
import { Badge, type Tone } from '@/components/ui';
import { formatDateTime } from '@/utils/format';
import styles from './Impact.module.css';

const riskTone: Record<ChangePlan['risk'], Tone> = { High: 'red', Medium: 'orange', Low: 'green' };
const kindTone: Record<PlannedChange['kind'], Tone> = { modify: 'blue', create: 'green', delete: 'red', verify: 'gray' };
const relationTone: Record<string, Tone> = { duplicate: 'red', conflicts: 'red', overlaps: 'orange', depends_on: 'purple', related: 'gray' };

const List = ({ title, items }: { title: string; items: string[] }) =>
  items.length > 0 ? (
    <section>
      <h4 className={styles.h}>{title}</h4>
      <ul className={styles.list}>{items.map((x) => <li key={x}>{x}</li>)}</ul>
    </section>
  ) : null;

/** The detailed change plan of a candidate requirement. */
export function ChangePlanPanel({ plan }: { plan: ChangePlan }) {
  const ctx = plan.context;
  return (
    <div className={styles.panel}>
      <div className={styles.head}>
        <Badge tone={riskTone[plan.risk]}>{plan.risk} risk</Badge>
        <Badge tone="blue">≈ {plan.estimatedEffortTokens.toLocaleString()} coding tokens</Badge>
        <span className={styles.meta}>
          {ctx.qdrantHits ?? 0} code matches (Qdrant) · {ctx.graphExpansions ?? 0} graph expansions (FalkorDB) · {plan.similarRequirements.length} similar requirements (Qdrant) · {plan.source === 'llm' ? 'written by LLM' : 'structural estimate'} · {formatDateTime(plan.generatedAt)}
        </span>
      </div>

      {plan.warnings.length > 0 && (
        <ul className={styles.warnings} role="status">
          {plan.warnings.map((w) => (
            <li key={w}><Icon name="alert" size={15} /> {w}</li>
          ))}
        </ul>
      )}

      {plan.implementation === 'complete' || plan.implementation === 'partial' ? (
        <p className={styles.summary} role="status">
          <strong>{plan.implementation === 'complete' ? 'Already implemented in the current code.' : 'Partly implemented in the current code.'}</strong>{' '}
          {plan.implementation === 'complete' ? 'The changes below only verify it.' : 'The changes below are what is still missing.'}
        </p>
      ) : null}
      <h4 className={styles.h}>Overview</h4>
      {plan.overview.split(/\n{2,}/).map((p) => <p key={p} className={styles.summary}>{p}</p>)}
      {plan.alreadyCovered && (
        <>
          <h4 className={styles.h}>Already covered by the existing system</h4>
          <p className={styles.summary}>{plan.alreadyCovered}</p>
        </>
      )}

      {plan.relations.length > 0 && (
        <>
          <h4 className={styles.h}>Related existing requirements</h4>
          <ul className={styles.list}>
            {plan.relations.map((r) => (
              <li key={r.requirementId}>
                <Badge tone={relationTone[r.relation] ?? 'gray'}>{r.relation.replace('_', ' ')}</Badge> <strong>{r.requirementId}</strong>
                {r.externalId && r.externalId !== r.requirementId ? ` (${r.externalId})` : ''} {r.title}
                {r.note && <span className={styles.why}> — {r.note}</span>}
              </li>
            ))}
          </ul>
        </>
      )}

      {plan.changes.length > 0 && (
        <>
          <h4 className={styles.h}>Required changes ({plan.changes.length})</h4>
          <ol className={styles.changes}>
            {plan.changes.map((c) => (
              <li key={`${c.kind}:${c.component}`} className={styles.change}>
                <div className={styles.changeHead}>
                  <Badge tone={kindTone[c.kind]}>{c.kind}</Badge>
                  <code>{c.component}</code>
                  <span className={styles.meta}>{c.layer}{c.repository ? ` · ${c.repository}` : ''}{c.effortTokens ? ` · ~${c.effortTokens.toLocaleString()} tokens` : ''}</span>
                </div>
                <p className={styles.summary}>{c.description}</p>
                {c.details.length > 0 && <ul className={styles.list}>{c.details.map((d) => <li key={d}>{d}</li>)}</ul>}
                {c.evidence.map((e) => <p key={e} className={styles.why}><Icon name="trace" size={13} /> {e}</p>)}
              </li>
            ))}
          </ol>
        </>
      )}

      <div className={styles.cols}>
        <List title="Data model changes" items={plan.dataModelChanges} />
        <List title="API changes" items={plan.apiChanges} />
        <List title="Configuration changes" items={plan.configChanges} />
        <List title="Tests to add or update" items={plan.testChanges} />
      </div>

      {plan.steps.length > 0 && (
        <>
          <h4 className={styles.h}>Implementation steps</h4>
          <ol className={styles.list}>
            {plan.steps.map((s) => (
              <li key={s.title}><strong>{s.title}</strong>{s.description && <span className={styles.why}> — {s.description}</span>}</li>
            ))}
          </ol>
        </>
      )}

      <div className={styles.cols}>
        <List title="Risks" items={plan.risks} />
        <List title="Assumptions" items={plan.assumptions} />
        <List title="Open questions" items={plan.openQuestions} />
      </div>
      {plan.standardsUsed.length > 0 && <p className={styles.files}>Standards considered: {plan.standardsUsed.join(', ')}</p>}
    </div>
  );
}
