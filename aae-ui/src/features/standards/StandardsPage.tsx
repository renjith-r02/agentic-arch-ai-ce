import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { standardsService } from '@/services/standardsService';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSession } from '@/app/SessionContext';
import { Icon, type IconName } from '@/components/icons/Icon';
import { Badge, Button, Card, ErrorState, PageHeader, Spinner, Tabs, type TabItem } from '@/components/ui';
import type { ChangeType, StandardCategory, StandardContent, StandardVersion } from '@/types';
import { cx, formatDateTime } from '@/utils/format';
import { bumpVersion } from './version';
import { VersionHistory } from './VersionHistory';
import { RulesPanel } from './RulesPanel';
import { PublishControls, type PublishForm } from './PublishControls';
import styles from './Standards.module.css';

const ICON: Record<StandardCategory, IconName> = { security: 'shield', coding: 'file', architecture: 'layers', testing: 'checkCircle' };
const CATEGORY_ORDER: StandardCategory[] = ['security', 'coding', 'architecture', 'testing'];

const formOf = (v: StandardVersion | undefined): PublishForm => ({
  changeType: v?.changeType ?? 'Minor',
  versionNotes: v?.versionNotes ?? '',
  reviewers: v?.reviewers.map((r) => r.id) ?? [],
});

export default function StandardsPage() {
  useDocumentTitle('Standards');
  const { user } = useSession();
  const [params, setParams] = useSearchParams();
  const category = (CATEGORY_ORDER.includes(params.get('category') as StandardCategory) ? params.get('category') : 'security') as StandardCategory;
  const stdParam = params.get('std');

  const meta = useAsync(() => standardsService.meta(), []);
  const list = useAsync(() => standardsService.list(category), [category]);
  const standardId = useMemo(() => {
    const items = list.data ?? [];
    return items.find((s) => s.id === stdParam)?.id ?? items[0]?.id;
  }, [list.data, stdParam]);
  const detail = useAsync(() => (standardId ? standardsService.get(standardId) : Promise.resolve(undefined)), [standardId]);

  const [versionId, setVersionId] = useState<number>();
  // Local edits, tagged with the version they belong to; anything else falls back to the server copy
  // (derived during render, so there is no empty flash while an effect would sync state).
  const [edits, setEdits] = useState<{ key: string; content?: StandardContent; form?: PublishForm }>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: 'ok' | 'error'; text: string }>();
  const [adding, setAdding] = useState(false);
  const [newTech, setNewTech] = useState('');

  const d = detail.data;
  const viewed = d?.versions.find((v) => v.id === versionId) ?? d?.current ?? undefined;
  const isDraft = viewed?.status === 'draft';

  // A different (or re-saved) version invalidates local edits.
  const viewedKey = viewed ? `${viewed.id}@${viewed.updatedAt}` : '';
  const mine = edits?.key === viewedKey ? edits : undefined;
  const content = mine?.content ?? viewed?.content;
  const form = mine?.form ?? formOf(viewed);
  const setContent = (c: StandardContent) => setEdits({ key: viewedKey, form: mine?.form, content: c });
  const setForm = (f: PublishForm) => setEdits({ key: viewedKey, content: mine?.content, form: f });
  useEffect(() => setVersionId(undefined), [standardId]);

  const dirty = Boolean(isDraft && viewed && content && (JSON.stringify(content) !== JSON.stringify(viewed.content) || JSON.stringify(form) !== JSON.stringify(formOf(viewed))));

  const targets = useMemo(() => {
    const latest = d?.standard.latestPublished ?? null;
    return { Major: bumpVersion(latest, 'Major'), Minor: bumpVersion(latest, 'Minor'), Patch: bumpVersion(latest, 'Patch') } as Record<ChangeType, string>;
  }, [d?.standard.latestPublished]);

  const selectCategory = (c: StandardCategory) => {
    if (dirty && !window.confirm('You have unsaved changes. Discard them?')) return;
    setParams({ category: c });
    setMessage(undefined);
  };
  const selectStandard = (id: string) => {
    if (dirty && !window.confirm('You have unsaved changes. Discard them?')) return;
    setParams({ category, std: id });
    setMessage(undefined);
  };

  const run = useCallback(
    async (action: () => Promise<unknown>, okText: string) => {
      setBusy(true);
      setMessage(undefined);
      try {
        await action();
        setMessage({ kind: 'ok', text: okText });
        list.reload();
        detail.reload();
        return true;
      } catch (e) {
        setMessage({ kind: 'error', text: e instanceof Error ? e.message : 'Something went wrong.' });
        return false;
      } finally {
        setBusy(false);
      }
    },
    [list, detail],
  );

  const save = () => run(() => standardsService.saveDraft(standardId!, { content: content!, ...form, by: user.name }), 'Draft saved.');
  const publish = async () => {
    const ok = await run(async () => {
      if (dirty) await standardsService.saveDraft(standardId!, { content: content!, ...form, by: user.name });
      await standardsService.publish(standardId!, { by: user.name, ...form });
    }, `Published v${targets[form.changeType]}.`);
    if (ok) setVersionId(undefined);
  };
  const discard = () => {
    if (window.confirm('Discard this draft? All unsaved and saved draft changes are lost.')) {
      void run(() => standardsService.discardDraft(standardId!), 'Draft discarded.').then(() => setVersionId(undefined));
    }
  };
  const startDraft = () => {
    const latestPub = d?.versions.find((v) => v.status === 'published');
    const from = viewed && viewed.status === 'published' && viewed.id !== latestPub?.id ? viewed.id : undefined;
    void run(() => standardsService.startDraft(standardId!, user.name, from), 'Draft created.').then(() => setVersionId(undefined));
  };

  const createStandard = async (techStack?: string) => {
    setBusy(true);
    setMessage(undefined);
    try {
      const created = await standardsService.create({ category, techStack, by: user.name });
      setAdding(false);
      setNewTech('');
      list.reload();
      setParams({ category, std: created.standard.id });
    } catch (e) {
      setMessage({ kind: 'error', text: e instanceof Error ? e.message : 'Could not create the standard.' });
    } finally {
      setBusy(false);
    }
  };

  if (meta.error || list.error) return <ErrorState message={(meta.error ?? list.error)?.message ?? 'Could not load standards.'} onRetry={() => { meta.reload(); list.reload(); }} />;
  if (!meta.data || !list.data) return <Spinner label="Loading standards" />;

  const tabs: TabItem<StandardCategory>[] = CATEGORY_ORDER.map((id) => ({ id, label: meta.data!.categories.find((c) => c.id === id)?.label ?? id, icon: ICON[id] }));
  const categoryInfo = meta.data.categories.find((c) => c.id === category);
  const std = d?.standard;
  const existingTechs = new Set((list.data ?? []).map((s) => s.techStack?.toLowerCase()));
  const suggestions = meta.data.techStackSuggestions.filter((t) => !existingTechs.has(t.toLowerCase()));

  return (
    <>
      <PageHeader title="Standards" description="Define and maintain organizational standards: coding, security, architecture and testing. Each category can have a general standard and one per technology (Python, Spring Boot, Go ...): the ones for a technology also apply to projects whose repositories use it." />

      <div className={styles.categoryTabs}>
        <Tabs tabs={tabs} active={category} onChange={selectCategory} label="Standards categories" idPrefix="cat" />
      </div>

      <div id={`cat-panel-${category}`} role="tabpanel" aria-labelledby={`cat-tab-${category}`}>
        {(category === 'coding' || adding || (list.data ?? []).length > 0) && (
          <div className={styles.techBar} aria-label="Technology">
            {list.data.map((s) => (
              <button key={s.id} type="button" className={cx(styles.chip, s.id === standardId && styles.chipActive)} aria-pressed={s.id === standardId} onClick={() => selectStandard(s.id)}>
                {s.techStack ?? 'General'}
                {s.hasDraft && <span className={styles.draftDot} title="Has a draft" />}
              </button>
            ))}
            {adding ? (
              <form
                className={styles.addTech}
                onSubmit={(e) => {
                  e.preventDefault();
                  if (newTech.trim()) void createStandard(newTech.trim());
                }}
              >
                <input list="tech-suggestions" value={newTech} onChange={(e) => setNewTech(e.target.value)} placeholder="Technology, e.g. Go" aria-label="New technology" />
                <datalist id="tech-suggestions">
                  {suggestions.map((t) => (
                    <option key={t} value={t} />
                  ))}
                </datalist>
                <Button variant="primary" size="sm" type="submit" disabled={busy || !newTech.trim()}>
                  Add
                </Button>
                <Button size="sm" onClick={() => setAdding(false)}>
                  Cancel
                </Button>
              </form>
            ) : (
              <>
                <Button variant="link" leftIcon="plus" onClick={() => setAdding(true)}>
                  Add technology
                </Button>
                {category !== 'coding' && !(list.data ?? []).some((s) => !s.techStack) && (
                  <Button variant="link" leftIcon="plus" onClick={() => void createStandard()} disabled={busy}>
                    Add general {categoryInfo?.label?.toLowerCase()}
                  </Button>
                )}
              </>
            )}
          </div>
        )}

        {!standardId && (
          <Card className={styles.emptyState}>
            <p>
              {category === 'coding' ? 'No coding standards yet. Add a technology to get started.' : `No ${categoryInfo?.label ?? 'standards'} defined yet.`}
            </p>
            {category !== 'coding' && (
              <div className={styles.ruleActions}>
                <Button variant="primary" leftIcon="plus" onClick={() => void createStandard()} disabled={busy}>
                  Create {categoryInfo?.label}
                </Button>
                <Button leftIcon="plus" onClick={() => setAdding(true)}>Add for a technology</Button>
              </div>
            )}
          </Card>
        )}

        {standardId && detail.error && <ErrorState message={detail.error.message} onRetry={detail.reload} />}
        {standardId && !detail.error && (!d || !std) && <Spinner label="Loading standard" />}

        {d && std && (
          <>
            <nav aria-label="Breadcrumb" className={styles.crumbs}>
              Standards <Icon name="chevronRight" size={12} /> {std.categoryLabel}
              {std.techStack && (
                <>
                  {' '}
                  <Icon name="chevronRight" size={12} /> {std.techStack}
                </>
              )}
            </nav>
            <h2 className={styles.pageTitle}>
              {std.title}{' '}
              <Badge tone={std.hasDraft ? 'blue' : 'green'}>{std.hasDraft ? 'Draft' : std.latestPublished ? `Published v${std.latestPublished}` : 'Empty'}</Badge>
            </h2>
            <p className={styles.muted}>{std.description}</p>

            {message && (
              <p role={message.kind === 'error' ? 'alert' : 'status'} className={message.kind === 'error' ? styles.msgError : styles.msgOk}>
                {message.text}
              </p>
            )}

            <div className={styles.layout}>
              <VersionHistory versions={d.versions} selectedId={viewed?.id} onSelect={(v) => setVersionId(v.id)} onRefresh={() => { detail.reload(); list.reload(); }} />

              <Card className={styles.editor} padded={false}>
                <div className={styles.editorHeader}>
                  <h3 className={styles.panelTitle}>
                    Current Content {viewed && <span className={styles.muted}>(v{viewed.targetVersion}{isDraft ? ' Draft' : ''})</span>}
                    {isDraft && viewed?.changes && viewed.changes.total > 0 && <Badge tone="green">{viewed.changes.total} Changes</Badge>}
                    {dirty && <Badge tone="orange">Unsaved</Badge>}
                  </h3>
                </div>
                {!viewed || !content ? (
                  <div className={styles.emptyState}>
                    <p>This standard has no content yet.</p>
                    <Button variant="primary" leftIcon="plus" onClick={startDraft} disabled={busy}>
                      Start draft
                    </Button>
                  </div>
                ) : (
                  <>
                    {!isDraft && <p className={styles.readOnlyBanner}>Viewing published v{viewed.version} (read-only). Create a draft to edit.</p>}
                    <RulesPanel content={content} readOnly={!isDraft} onChange={setContent} noun="Rule" standardId={std.id} category={std.category} techStack={std.techStack} by={user.name} onGrouped={list.reload} />
                  </>
                )}
              </Card>

              <PublishControls
                version={viewed}
                targets={targets}
                form={form}
                onForm={setForm}
                people={meta.data.users}
                rulesCount={content?.rules.length ?? 0}
                changes={viewed?.changes?.total ?? 0}
                dirty={dirty}
                busy={busy}
                canEdit
                onSave={() => void save()}
                onPublish={() => void publish()}
                onDiscard={discard}
                onStartDraft={startDraft}
              />
            </div>

            <footer className={styles.footer}>
              <span>
                Last saved: {formatDateTime(viewed?.updatedAt ?? std.updatedAt)} by {viewed?.updatedBy ?? '—'}
              </span>
              <span className={dirty ? styles.unsaved : styles.saved} role="status">
                {dirty ? 'Unsaved changes' : 'All changes saved'} {!dirty && <Icon name="checkCircle" size={16} />}
              </span>
            </footer>
          </>
        )}
      </div>
    </>
  );
}
