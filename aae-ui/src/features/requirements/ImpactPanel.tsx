import type { ImpactAnalysis, ImpactComponent } from '@/types';
import { Icon } from '@/components/icons/Icon';
import { Badge, type Tone } from '@/components/ui';
import { formatDateTime } from '@/utils/format';
import styles from './Impact.module.css';

const riskTone: Record<ImpactAnalysis['risk'], Tone> = { High: 'red', Medium: 'orange', Low: 'green', Unknown: 'gray' };
const relationLabel: Record<ImpactComponent['relation'], string> = { similar: 'related code', caller: 'caller', subclass: 'subclass', endpoint: 'endpoint' };

/** Impact of a requirement on the project's existing code. */
export function ImpactPanel({ impact }: { impact: ImpactAnalysis }) {
  const ctx = impact.context;
  return (
    <div className={styles.panel}>
      <div className={styles.head}>
        <Badge tone={riskTone[impact.risk]}>{impact.risk} impact</Badge>
        <span className={styles.meta}>
          {ctx.qdrant_hits ?? 0} code matches (Qdrant) · {ctx.graph_expansions ?? 0} graph expansions (FalkorDB) · {impact.source === 'llm' ? 'assessed by LLM' : 'structural estimate'} · {formatDateTime(impact.generatedAt)}
        </span>
      </div>
      <p className={styles.summary}>{impact.summary || 'No summary.'}</p>

      {impact.warnings.length > 0 && (
        <ul className={styles.warnings} role="status">
          {impact.warnings.map((w) => (
            <li key={w}>
              <Icon name="alert" size={15} /> {w}
            </li>
          ))}
        </ul>
      )}

      {impact.components.length > 0 && (
        <>
          <h4 className={styles.h}>Impacted components</h4>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col">Where</th>
                  <th scope="col">Relation</th>
                  <th scope="col">Why / what changes</th>
                </tr>
              </thead>
              <tbody>
                {impact.components.map((c) => (
                  <tr key={`${c.repository}:${c.path}:${c.symbol}:${c.relation}`}>
                    <td>
                      <code>{c.path}{c.line ? `:${c.line}` : ''}</code>
                      <div className={styles.sym}>{c.symbol} <span>({c.kind}{c.repository ? ` · ${c.repository}` : ''})</span></div>
                    </td>
                    <td><Badge tone={c.relation === 'similar' ? 'blue' : 'purple'}>{relationLabel[c.relation]}</Badge></td>
                    <td>
                      {c.changeNeeded && <strong>{c.changeNeeded}</strong>}
                      <div className={styles.why}>{c.why}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <div className={styles.cols}>
        {impact.endpoints.length > 0 && (
          <section>
            <h4 className={styles.h}>Endpoints involved</h4>
            <ul className={styles.list}>{impact.endpoints.map((e) => <li key={e}><code>{e}</code></li>)}</ul>
          </section>
        )}
        {impact.newComponents.length > 0 && (
          <section>
            <h4 className={styles.h}>New components to build</h4>
            <ul className={styles.list}>{impact.newComponents.map((e) => <li key={e}>{e}</li>)}</ul>
          </section>
        )}
        {impact.testsToUpdate.length > 0 && (
          <section>
            <h4 className={styles.h}>Tests to update</h4>
            <ul className={styles.list}>{impact.testsToUpdate.map((e) => <li key={e}>{e}</li>)}</ul>
          </section>
        )}
        {impact.risks.length > 0 && (
          <section>
            <h4 className={styles.h}>Risks</h4>
            <ul className={styles.list}>{impact.risks.map((e) => <li key={e}>{e}</li>)}</ul>
          </section>
        )}
      </div>
      {impact.files.length > 0 && <p className={styles.files}>{impact.files.length} file(s) involved: {impact.files.slice(0, 12).join(', ')}{impact.files.length > 12 ? '…' : ''}</p>}
    </div>
  );
}
