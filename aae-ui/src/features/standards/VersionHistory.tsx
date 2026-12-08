import { useState } from 'react';
import type { StandardVersion } from '@/types';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Card, IconButton } from '@/components/ui';
import { cx, formatDateTime } from '@/utils/format';
import styles from './Standards.module.css';

interface Props {
  versions: StandardVersion[];
  selectedId: number | undefined;
  onSelect: (v: StandardVersion) => void;
  onRefresh: () => void;
}

const COLLAPSED = 4;

export function VersionHistory({ versions, selectedId, onSelect, onRefresh }: Props) {
  const [all, setAll] = useState(false);
  const shown = all ? versions : versions.slice(0, COLLAPSED);
  return (
    <Card as="aside" className={styles.history} aria-label="Version history">
      <div className={styles.panelHeader}>
        <h2 className={styles.panelTitle}>Version History</h2>
        <IconButton icon="refresh" label="Refresh versions" onClick={onRefresh} />
      </div>
      <ul className={styles.versionList}>
        {shown.map((v) => {
          const draft = v.status === 'draft';
          const active = v.id === selectedId;
          return (
            <li key={v.id}>
              <button type="button" className={cx(styles.versionItem, active && styles.versionActive)} aria-current={active ? 'true' : undefined} onClick={() => onSelect(v)}>
                <span className={styles.versionText}>
                  <span className={styles.versionHead}>
                    <strong>v{v.targetVersion}</strong>
                    <Badge tone={draft ? 'blue' : 'green'}>{draft ? 'Draft' : 'Published'}</Badge>
                  </span>
                  <span className={styles.muted}>
                    {draft ? 'Edited on' : 'Published on'} {formatDateTime(draft ? v.updatedAt : (v.publishedAt ?? v.updatedAt))}
                  </span>
                  <span className={styles.muted}>by {draft ? v.updatedBy : (v.publishedBy ?? v.createdBy)}</span>
                </span>
                <Icon name="chevronRight" size={16} />
              </button>
            </li>
          );
        })}
        {versions.length === 0 && <li className={styles.muted}>No versions yet. Add rules and save a draft.</li>}
      </ul>
      {versions.length > COLLAPSED && (
        <Button variant="link" leftIcon="clock" onClick={() => setAll((x) => !x)}>
          {all ? 'Show fewer versions' : `View all versions (${versions.length})`}
        </Button>
      )}
    </Card>
  );
}
