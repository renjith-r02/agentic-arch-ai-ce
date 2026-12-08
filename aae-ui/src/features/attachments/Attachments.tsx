import { useEffect, useRef, useState, type DragEvent } from 'react';
import { attachmentService } from '@/services/attachmentService';
import { useAsync } from '@/hooks/useAsync';
import { useCan } from '@/app/useCan';
import { Badge, Button, Card, CardHeader } from '@/components/ui';
import type { RequirementAttachment } from '@/types';
import styles from './Attachments.module.css';

/** An image fetched with the user's header (an <img src> cannot send it) and shown from a blob URL. */
function AuthImage({ projectId, id, alt, maxDimension, className }: { projectId: string; id: string; alt: string; maxDimension?: number; className?: string }) {
  const [src, setSrc] = useState<string>();
  useEffect(() => {
    let url: string | undefined;
    let cancelled = false;
    attachmentService.image(projectId, id, maxDimension).then((b) => {
      if (cancelled) return;
      url = URL.createObjectURL(b);
      setSrc(url);
    }).catch(() => undefined);
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [projectId, id, maxDimension]);
  return src ? <img src={src} alt={alt} className={className} /> : <div className={className} role="img" aria-label={`${alt} (loading)`} />;
}

const kb = (n: number) => (n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
const IMAGE = /^image\/(png|jpe?g|gif|webp)$/;

/** Screenshots and images attached to a requirement: upload, paste, drag and drop, caption, view, delete. A coding agent gets them through the MCP server. */
export function Attachments({ projectId, reqRef }: { projectId: string; reqRef: string }) {
  const canWrite = useCan('requirements');
  const list = useAsync(() => attachmentService.list(projectId, reqRef), [projectId, reqRef]);
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const [error, setError] = useState<string>();
  const [viewing, setViewing] = useState<RequirementAttachment>();
  const input = useRef<HTMLInputElement>(null);

  const add = async (files: File[]) => {
    if (!files.length) return;
    setError(undefined);
    const images = files.filter((f) => IMAGE.test(f.type) || /\.(png|jpe?g|gif|webp)$/i.test(f.name));
    const skipped = files.length - images.length;
    if (!images.length) return setError('Only PNG, JPEG, GIF and WebP images can be attached.');
    setBusy(true);
    try {
      const r = await attachmentService.upload(projectId, reqRef, images);
      const problems = [...r.rejected.map((x) => `${x.filename}: ${x.error}`), ...(skipped ? [`${skipped} file(s) skipped: not an image`] : [])];
      if (problems.length) setError(problems.join(' · '));
      list.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The upload failed.');
    } finally {
      setBusy(false);
    }
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    if (canWrite) void add(Array.from(e.dataTransfer.files));
  };
  // A screenshot pasted anywhere on the page is attached (text pastes are left alone: only clipboards holding image files are handled).
  const pasted = useRef<(files: File[]) => void>(() => undefined);
  pasted.current = (files) => void add(files.map((f, i) => (f.name && f.name !== 'image.png' ? f : new File([f], `screenshot-${Date.now()}-${i + 1}.${(f.type.split('/')[1] ?? 'png').replace('jpeg', 'jpg')}`, { type: f.type }))));
  useEffect(() => {
    if (!canWrite) return;
    const onPaste = (e: ClipboardEvent) => {
      const files = Array.from(e.clipboardData?.files ?? []).filter((f) => IMAGE.test(f.type));
      if (files.length) {
        e.preventDefault();
        pasted.current(files);
      }
    };
    document.addEventListener('paste', onPaste);
    return () => document.removeEventListener('paste', onPaste);
  }, [canWrite]);
  const caption = async (a: RequirementAttachment, value: string) => {
    if (value.trim() === a.caption) return;
    try {
      await attachmentService.setCaption(projectId, a.id, value);
      list.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the caption.');
    }
  };
  const remove = async (a: RequirementAttachment) => {
    if (!window.confirm(`Delete ${a.filename}?`)) return;
    try {
      await attachmentService.remove(projectId, a.id);
      list.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not delete the image.');
    }
  };

  const items = list.data ?? [];
  return (
    <Card id="sec-attachments">
      <CardHeader title="Screenshots & images" icon="file" subtitle="Mock-ups, designs and screenshots that explain the requirement. Coding agents receive them with the full requirement context (MCP)." />
      {canWrite && (
        <div
          className={`${styles.drop} ${over ? styles.dropActive : ''}`}
          role="group"
          aria-label="Attach images: drop files here, or paste a screenshot"
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={onDrop}
        >
          <span>Drop images here, paste a screenshot (Ctrl/Cmd+V), or</span>
          <Button size="sm" leftIcon="upload" loading={busy} onClick={() => input.current?.click()}>Choose images</Button>
          <input ref={input} type="file" accept="image/png,image/jpeg,image/gif,image/webp" multiple hidden aria-label="Choose images" onChange={(e) => { void add(Array.from(e.target.files ?? [])); e.target.value = ''; }} />
          <span className={styles.muted}>PNG, JPEG, GIF or WebP · up to 10 MB each</span>
        </div>
      )}
      {error && <p className={styles.error} role="alert">{error}</p>}
      {list.error && <p className={styles.muted}>{list.error.message}</p>}
      {list.data && items.length === 0 && <p className={styles.muted} style={{ marginTop: 10 }}>No images attached yet.</p>}
      <ul className={styles.grid} aria-label="Attached images">
        {items.map((a) => (
          <li key={a.id} className={styles.item}>
            <button type="button" className={styles.thumbBtn} aria-label={`View ${a.filename}`} onClick={() => setViewing(a)}>
              <AuthImage projectId={projectId} id={a.id} alt={a.caption || a.filename} maxDimension={360} className={styles.thumb} />
            </button>
            <div className={styles.meta}>
              <span className={styles.name}>{a.filename}</span>
              <span className={styles.muted}>{a.width}×{a.height} · {kb(a.size)}</span>
              {a.scope !== 'own' && <Badge tone="gray">{a.scope === 'parent' ? 'from the parent requirement' : `from ${a.requirementTitle}`}</Badge>}
              {canWrite && a.scope === 'own' ? (
                <input className={styles.caption} aria-label={`Caption of ${a.filename}`} defaultValue={a.caption} placeholder="Add a caption" maxLength={500} onBlur={(e) => void caption(a, e.target.value)} />
              ) : (
                a.caption && <span>{a.caption}</span>
              )}
              {canWrite && a.scope === 'own' && <div className={styles.row}><Button size="sm" variant="ghost" aria-label={`Delete ${a.filename}`} onClick={() => void remove(a)}>Delete</Button></div>}
            </div>
          </li>
        ))}
      </ul>
      {viewing && (
        <div role="presentation" className={styles.backdrop} onClick={(e) => e.target === e.currentTarget && setViewing(undefined)} onKeyDown={(e) => e.key === 'Escape' && setViewing(undefined)}>
          <div className={styles.viewer} role="dialog" aria-modal="true" aria-label={viewing.filename}>
            <div className={styles.row}>
              <strong>{viewing.filename}</strong>
              <span className={styles.muted}>{viewing.width}×{viewing.height}{viewing.caption ? ` · ${viewing.caption}` : ''}</span>
              <Button size="sm" onClick={() => setViewing(undefined)}>Close</Button>
            </div>
            <AuthImage projectId={projectId} id={viewing.id} alt={viewing.caption || viewing.filename} />
          </div>
        </div>
      )}
    </Card>
  );
}
