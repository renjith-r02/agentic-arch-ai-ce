import { Icon } from '@/components/icons/Icon';
import { Button, Card, CardHeader } from '@/components/ui';
import type { RequirementDetail } from '@/types';
import styles from './RequirementDetail.module.css';

type LegacyArchitectureProps = { data: RequirementDetail };

const DIAGRAM_COLOR: Record<RequirementDetail['diagrams'][number]['kind'], string> = { component: '#1f6fe5', sequence: '#6a4bd6', deployment: '#2fa84f' };

/** The read-only architecture cards of a requirement that has not been analysed (no saved analysis to work from). */
export function LegacyArchitecture({ data }: LegacyArchitectureProps) {
  const { decisions, constraints, rationale } = data.architect;
  const hasInputs = Boolean(decisions || constraints || rationale);
  return (
    <>
      <Card id="sec-architect">
        <CardHeader title="Architect Inputs" icon="edit" />
        {hasInputs ? null : <p className={styles.qNote}>No architect inputs recorded yet.</p>}
        <dl className={styles.inputs} hidden={!hasInputs}>
          {([['Architectural Decisions', decisions], ['Constraints', constraints], ['Notes / Rationale', rationale]] as const).map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      </Card>

      <Card id="sec-diagrams">
        <CardHeader title="Architecture Diagrams" icon="layers" />
        {data.diagrams.length === 0 ? <p className={styles.qNote}>No diagrams linked yet.</p> : null}
        <ul className={styles.diagrams}>
          {data.diagrams.map((d) => (
            <li key={d.id}>
              <span className={styles.thumb} style={{ background: DIAGRAM_COLOR[d.kind] }} aria-hidden><Icon name="layers" size={18} /></span>
              <span className={styles.diagramText}><strong>{d.title}</strong><span>{d.description}</span></span>
              <Button size="sm" className={styles.openBtn}>Open</Button>
              <Button size="sm">Unlink</Button>
            </li>
          ))}
        </ul>
        <div className={styles.diagramActions}>
          <Button size="sm" leftIcon="plus" className={styles.openBtn}>Link Diagram</Button>
          <Button size="sm" leftIcon="plus" className={styles.openBtn}>Add New Diagram</Button>
        </div>
      </Card>
    </>
  );
}
