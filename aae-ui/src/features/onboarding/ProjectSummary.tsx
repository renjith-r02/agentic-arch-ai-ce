import type { ReactNode } from 'react';
import type { OnboardingData, StandardOption, User } from '@/types';
import { Icon } from '@/components/icons/Icon';
import { Card, CardHeader } from '@/components/ui';
import styles from './Onboarding.module.css';

interface Props {
  data: OnboardingData;
  users: User[];
  standards: StandardOption[];
}

const dash = (v: string) => v.trim() || '—';

export function ProjectSummary({ data, users, standards }: Props) {
  const owner = users.find((u) => u.id === data.ownerId);
  const standard = standards.find((s) => s.id === data.standardId);
  const rows: Array<[string, ReactNode]> = [
    ['Project Name', dash(data.name)],
    ['Description', dash(data.description)],
    ['Owner', owner?.name ?? '—'],
    [
      'Tech Stack',
      data.techStack.length ? (
        <ul className={styles.bullets}>
          {data.techStack.map((t) => (
            <li key={t}>{t}</li>
          ))}
        </ul>
      ) : (
        '—'
      ),
    ],
    [
      'Repositories',
      data.repositories.some((r) => r.location.trim()) ? (
        <ul className={styles.bullets}>
          {data.repositories
            .filter((r) => r.location.trim())
            .map((r) => (
              <li key={r.key} className={styles.breakAll}>
                {r.location}
                {(r.stacks ?? r.inspect?.stacks?.map((x) => x.id))?.length ? <span className={styles.hint}> · {(r.stacks ?? r.inspect?.stacks?.map((x) => x.id))?.join(', ')}</span> : null}
              </li>
            ))}
        </ul>
      ) : (
        '—'
      ),
    ],
    ['Scan', data.scanMode === 'now' ? 'Immediately after setup' : 'Manual, later'],
  ];

  return (
    <Card as="aside" aria-label="Project summary">
      <CardHeader title="Project Summary" icon="file" />
      <dl className={styles.summary}>
        {rows.map(([k, v]) => (
          <div key={k} className={styles.summaryRow}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
      <hr className={styles.divider} />
      <h3 className={styles.sectionTitleSm}>Standards to Apply</h3>
      {standard ? (
        <div className={styles.standardSummary}>
          <span className={styles.standardIcon}>
            <Icon name={standard.kind === 'security' ? 'shield' : standard.kind === 'coding' ? 'file' : standard.kind === 'architecture' ? 'layers' : 'checkCircle'} size={16} />
          </span>
          <div>
            <strong>{standard.name}</strong>
            <div className={styles.hint}>Version {standard.version}</div>
          </div>
        </div>
      ) : (
        <p className={styles.hint}>None selected</p>
      )}
    </Card>
  );
}
