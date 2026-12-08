import { useState } from 'react';
import { standardsService } from '@/services/standardsService';
import { useAsync } from '@/hooks/useAsync';
import { Badge, Button } from '@/components/ui';
import type { StandardTag } from '@/types';
import styles from './Tickets.module.css';

interface Props {
  value: StandardTag[];
  onChange: (next: StandardTag[]) => void;
  disabled?: boolean;
}

/** Tag standards, each at a published version, on a ticket: pick the standard, then the version (the latest by default). */
export function StandardsTagger({ value, onChange, disabled }: Props) {
  const list = useAsync(() => standardsService.list(), []);
  const [id, setId] = useState('');
  const [version, setVersion] = useState('');
  const detail = useAsync(() => (id ? standardsService.get(id) : Promise.resolve(undefined)), [id]);
  const titles = new Map((list.data ?? []).map((s) => [s.id, s.title]));
  const options = (list.data ?? []).filter((s) => s.latestPublished && !value.some((v) => v.id === s.id));
  const versions = (detail.data?.versions ?? []).filter((v) => v.status === 'published' && v.version).map((v) => v.version as string);
  const chosen = version || versions[0] || '';

  const add = () => {
    if (!id || !chosen) return;
    onChange([...value, { id, version: chosen }]);
    setId('');
    setVersion('');
  };

  return (
    <div>
      {value.length > 0 && (
        <ul className={styles.tagList} aria-label="Tagged standards">
          {value.map((s) => (
            <li key={s.id}>
              <Badge tone="blue">{titles.get(s.id) ?? s.id} v{s.version}</Badge>
              {!disabled && <button type="button" className={styles.tagRemove} aria-label={`Remove ${titles.get(s.id) ?? s.id}`} onClick={() => onChange(value.filter((x) => x.id !== s.id))}>×</button>}
            </li>
          ))}
        </ul>
      )}
      {!disabled && (
        <div className={styles.row}>
          <label className={styles.field} style={{ flex: 1, minWidth: 200 }}>
            Standard
            <select value={id} onChange={(e) => { setId(e.target.value); setVersion(''); }}>
              <option value="">{options.length ? 'Select a standard…' : 'No more standards to tag'}</option>
              {options.map((s) => <option key={s.id} value={s.id}>{s.title}</option>)}
            </select>
          </label>
          <label className={styles.field}>
            Version
            <select value={chosen} onChange={(e) => setVersion(e.target.value)} disabled={!versions.length}>
              {versions.length === 0 ? <option value="">–</option> : versions.map((v, n) => <option key={v} value={v}>{v}{n === 0 ? ' (latest)' : ''}</option>)}
            </select>
          </label>
          <div className={styles.field}>
            <span>&nbsp;</span>
            <Button leftIcon="plus" onClick={add} disabled={!id || !chosen}>Tag standard</Button>
          </div>
        </div>
      )}
      {value.length === 0 && disabled && <p className={styles.muted}>No standards tagged.</p>}
    </div>
  );
}
