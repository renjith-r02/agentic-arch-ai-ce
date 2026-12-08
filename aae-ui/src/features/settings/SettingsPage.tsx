import { useState } from 'react';
import { settingsService } from '@/services/settingsService';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useSession } from '@/app/SessionContext';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Card, CardHeader, ErrorState, PageHeader, Spinner, Tabs } from '@/components/ui';
import { CodingAgentsTab } from './CodingAgentsTab';
import { AccessTab } from './AccessTab';
import type { AgentModelMapping, ModelSettings, ProviderId, ProviderSettings } from '@/types';
import { formatDateTime } from '@/utils/format';
import styles from './Settings.module.css';

type OnView = (v: ModelSettings) => void;
const message = (e: unknown, fallback: string) => (e instanceof Error ? e.message : fallback);

function ProviderCard({ p, userId, onView }: { p: ProviderSettings; userId: string; onView: OnView }) {
  const [key, setKey] = useState('');
  const [model, setModel] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [test, setTest] = useState<{ ok: boolean; message: string }>();
  const shownModel = model ?? p.inferenceModel;
  const dirty = key.trim() !== '' || (model !== undefined && model !== p.inferenceModel);

  const run = async (fn: () => Promise<ModelSettings>, after?: () => void) => {
    setBusy(true);
    setError(undefined);
    try {
      onView(await fn());
      after?.();
    } catch (e) {
      setError(message(e, 'Could not save.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={styles.provider} role="group" aria-label={p.label}>
      <div className={styles.providerHead}>
        <h3 className={styles.providerName}>{p.label}</h3>
        {p.configured ? <Badge tone="green">{p.source === 'environment' ? 'Key from environment' : 'Key saved'}</Badge> : <Badge tone="gray">No key</Badge>}
      </div>
      <label className={styles.field}>
        API key
        <input type="password" autoComplete="off" value={key} placeholder={p.configured ? `Saved ${p.keyHint ?? ''}: type to replace` : 'Paste the API key'} onChange={(e) => setKey(e.target.value)} />
      </label>
      <label className={styles.field}>
        Inference model
        <input list={`models-${p.id}`} value={shownModel} onChange={(e) => setModel(e.target.value)} />
        <datalist id={`models-${p.id}`}>{p.models.map((m) => <option key={m} value={m} />)}</datalist>
      </label>
      <div className={styles.row}>
        <Button size="sm" variant="primary" leftIcon="check" disabled={!dirty} loading={busy} onClick={() => void run(() => settingsService.saveProvider(userId, p.id, { apiKey: key.trim() || undefined, inferenceModel: shownModel }), () => { setKey(''); setModel(undefined); })}>Save</Button>
        <Button size="sm" disabled={!p.configured || busy} onClick={async () => { setTest(undefined); try { setTest(await settingsService.testProvider(userId, p.id)); } catch (e) { setTest({ ok: false, message: message(e, 'Test failed.') }); } }}>Test key</Button>
        {p.source === 'database' && <Button size="sm" variant="ghost" disabled={busy} onClick={() => void run(() => settingsService.saveProvider(userId, p.id, { clearKey: true }))}>Remove key</Button>}
      </div>
      {test && <p className={test.ok ? styles.ok : styles.bad} role="status">{test.message}</p>}
      {error && <p className={styles.error} role="alert">{error}</p>}
      {p.updatedAt && <p className={styles.muted}>Updated {formatDateTime(p.updatedAt)} by {p.updatedBy}</p>}
    </div>
  );
}

/** Provider + model chooser shared by the default model and the per-agent rows. */
function ModelPicker({ providers, provider, model, emptyLabel, onProvider, onModel, ariaLabel }: {
  providers: ProviderSettings[];
  provider: ProviderId | null;
  model: string;
  emptyLabel: string;
  onProvider: (p: ProviderId | null) => void;
  onModel: (m: string) => void;
  ariaLabel: string;
}) {
  const current = providers.find((x) => x.id === provider);
  return (
    <div className={styles.row}>
      <select aria-label={`${ariaLabel} provider`} value={provider ?? ''} onChange={(e) => onProvider((e.target.value || null) as ProviderId | null)} style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid var(--color-border-strong)' }}>
        <option value="">{emptyLabel}</option>
        {providers.map((x) => <option key={x.id} value={x.id} disabled={!x.configured}>{x.label}{x.configured ? '' : ' (no key)'}</option>)}
      </select>
      <input aria-label={`${ariaLabel} model`} list={`pick-${ariaLabel}`} disabled={!provider} value={model} placeholder={current?.defaultModel ?? 'Provider default'} onChange={(e) => onModel(e.target.value)}
        style={{ padding: '8px 10px', borderRadius: 8, border: '1px solid var(--color-border-strong)', minWidth: 200 }} />
      <datalist id={`pick-${ariaLabel}`}>{(current?.models ?? []).map((m) => <option key={m} value={m} />)}</datalist>
    </div>
  );
}

function DefaultCard({ view, userId, onView }: { view: ModelSettings; userId: string; onView: OnView }) {
  const [draft, setDraft] = useState<{ provider: ProviderId | null; model: string }>();
  const [error, setError] = useState<string>();
  const cur = draft ?? { provider: view.default.provider, model: view.default.model ?? '' };
  const dirty = cur.provider !== view.default.provider || cur.model !== (view.default.model ?? '');
  return (
    <Card>
      <CardHeader title="Default model" icon="sparkles" subtitle="Used by every agent that has no model of its own. Automatic picks the first provider with a key (Claude, Gemini, OpenAI)." />
      <div className={styles.row}>
        <ModelPicker providers={view.providers} provider={cur.provider} model={cur.model} emptyLabel="Automatic" ariaLabel="Default" onProvider={(provider) => setDraft({ provider, model: '' })} onModel={(model) => setDraft({ ...cur, model })} />
        <Button size="sm" variant="primary" disabled={!dirty} onClick={async () => { setError(undefined); try { onView(await settingsService.saveDefault(userId, cur.provider, cur.model || undefined)); setDraft(undefined); } catch (e) { setError(message(e, 'Could not save.')); } }}>Save default</Button>
      </div>
      {error && <p className={styles.error} role="alert">{error}</p>}
    </Card>
  );
}

function AgentRow({ a, view, userId, onView }: { a: AgentModelMapping; view: ModelSettings; userId: string; onView: OnView }) {
  const [draft, setDraft] = useState<{ provider: ProviderId | null; model: string }>();
  const [error, setError] = useState<string>();
  const cur = draft ?? { provider: a.provider, model: a.model ?? '' };
  const dirty = cur.provider !== a.provider || (cur.provider !== null && cur.model !== (a.model ?? ''));
  return (
    <tr>
      <td><strong>{a.label}</strong><p className={styles.muted}>{a.description}</p></td>
      <td>
        <ModelPicker providers={view.providers} provider={cur.provider} model={cur.model} emptyLabel="Use the default" ariaLabel={a.label} onProvider={(provider) => setDraft({ provider, model: '' })} onModel={(model) => setDraft({ ...cur, model })} />
        {error && <p className={styles.bad} role="alert">{error}</p>}
      </td>
      <td>
        <Button size="sm" variant="primary" disabled={!dirty} aria-label={`Save ${a.label}`} onClick={async () => { setError(undefined); try { onView(await settingsService.saveAgentModel(userId, a.role, cur.provider, cur.model || undefined)); setDraft(undefined); } catch (e) { setError(message(e, 'Could not save.')); } }}>Save</Button>
      </td>
    </tr>
  );
}

function EmbeddingCard({ view, userId, onView }: { view: ModelSettings; userId: string; onView: OnView }) {
  const e = view.embedding;
  const [draft, setDraft] = useState<{ provider: string; model: string; dim: number }>();
  const [error, setError] = useState<string>();
  const cur = draft ?? { provider: e.provider, model: e.model, dim: e.dim };
  const dirty = cur.provider !== e.provider || cur.model !== e.model || cur.dim !== e.dim;
  const apiProvider = view.providers.find((p) => p.id === cur.provider);
  const pick = (provider: string) => {
    if (provider === 'local') setDraft({ provider, model: e.localModels[0]!.model, dim: e.localModels[0]!.dim });
    else setDraft({ provider, model: view.providers.find((p) => p.id === provider)?.embeddingModels[0] ?? '', dim: 512 });
  };
  const choose = <T,>(label: string, value: string | number, set: (v: string) => void, options: T[], text: (o: T) => string, val: (o: T) => string | number) => (
    <label className={styles.field}>
      {label}
      <select value={value} onChange={(ev) => set(ev.target.value)}>{options.map((o) => <option key={val(o)} value={val(o)}>{text(o)}</option>)}</select>
    </label>
  );
  return (
    <Card>
      <CardHeader title="Embedding model" icon="database" subtitle="Turns requirements, standards and code into vectors for Qdrant. Local models run offline and cost nothing." />
      <p className={styles.muted}>In use now: <strong>{e.active.model}</strong> ({e.active.provider}, {e.active.dim} dimensions).</p>
      <div className={styles.row} style={{ marginTop: 10 }}>
        {choose('Provider', cur.provider, pick, [{ id: 'local', label: 'Local (fastembed)' }, ...view.providers.filter((p) => p.embeddingModels.length).map((p) => ({ id: p.id, label: p.label }))], (o) => o.label, (o) => o.id)}
        {cur.provider === 'local'
          ? choose('Model', cur.model, (m) => setDraft({ ...cur, model: m, dim: e.localModels.find((x) => x.model === m)!.dim }), e.localModels, (o) => `${o.model} (${o.dim})`, (o) => o.model)
          : (
            <>
              {choose('Model', cur.model, (m) => setDraft({ ...cur, model: m }), apiProvider?.embeddingModels ?? [], (o) => o, (o) => o)}
              {choose('Dimensions', cur.dim, (d) => setDraft({ ...cur, dim: Number(d) }), e.apiDims, (o) => String(o), (o) => o)}
            </>
          )}
        <Button size="sm" variant="primary" disabled={!dirty} onClick={async () => { setError(undefined); try { onView(await settingsService.saveEmbedding(userId, cur)); setDraft(undefined); } catch (err) { setError(message(err, 'Could not save.')); } }}>Save embedding model</Button>
      </div>
      {(e.restartRequired || dirty) && (
        <p className={styles.warn} role="status" style={{ marginTop: 10 }}>
          <Icon name="alert" size={16} /> Changing the embedding model takes effect after the API restarts. Vectors of different models are not comparable, so indexes built with the previous model (requirements, standards, code) must be rebuilt: Qdrant collections that hold a different vector size are refused until you re-index.
        </p>
      )}
      {error && <p className={styles.error} role="alert">{error}</p>}
    </Card>
  );
}

function ModelsTab({ userId }: { userId: string }) {
  const load = useAsync(() => settingsService.get(userId), [userId]);
  const [override, setOverride] = useState<ModelSettings>();
  const view = override ?? load.data;
  if (load.error && !view) return <ErrorState message={load.error.message} onRetry={load.reload} />;
  if (!view) return <Spinner label="Loading settings" />;
  return (
    <div className={styles.stack}>
      <Card>
        <CardHeader title="LLM providers" icon="settings" subtitle="API keys are stored encrypted on the server and never shown again. A key saved here takes precedence over the .env file." />
        <div className={styles.grid3}>
          {view.providers.map((p) => <ProviderCard key={p.id} p={p} userId={userId} onView={setOverride} />)}
        </div>
      </Card>
      <DefaultCard view={view} userId={userId} onView={setOverride} />
      <Card>
        <CardHeader title="Agent models" icon="sparkles" subtitle="Choose the model each agent works with, e.g. Gemini for requirements analysis and Claude for repository analysis." />
        <table className={styles.table}>
          <thead><tr><th>Agent</th><th>Provider and model</th><th><span className="sr-only">Save</span></th></tr></thead>
          <tbody>{view.assignments.map((a) => <AgentRow key={`${a.role}-${a.provider}-${a.model}`} a={a} view={view} userId={userId} onView={setOverride} />)}</tbody>
        </table>
      </Card>
      <EmbeddingCard key={`${view.embedding.provider}-${view.embedding.model}-${view.embedding.dim}`} view={view} userId={userId} onView={setOverride} />
    </div>
  );
}

type SettingsTab = 'models' | 'agents' | 'access';

export default function SettingsPage() {
  useDocumentTitle('Settings');
  const { user, me } = useSession();
  const platformAdmin = me?.platformAdmin ?? /admin/i.test(user.role);
  const projectAdmin = (me?.adminProjects.length ?? 0) > 0;
  const [tab, setTab] = useState<SettingsTab>('models');

  if (!platformAdmin && !projectAdmin) {
    return (
      <>
        <PageHeader title="Settings" description="Model providers, keys, users and project access." />
        <Card><p role="alert"><Icon name="shield" size={16} /> Only an <strong>Admin</strong> can view or change the settings. You are signed in as {user.name} ({user.role}).</p></Card>
      </>
    );
  }
  const active: SettingsTab = platformAdmin ? tab : 'access';
  return (
    <>
      <PageHeader
        title="Settings"
        description={platformAdmin ? 'Admin: LLM provider keys and models, users, groups and project access.' : 'Project admin: manage who can access your projects.'}
        badge={<Badge tone="purple">{platformAdmin ? 'Admin' : 'Project admin'}</Badge>}
      />
      {platformAdmin && (
        <div style={{ marginBottom: 16 }}>
          <Tabs<SettingsTab> label="Settings sections" idPrefix="settings" active={active} onChange={setTab} tabs={[{ id: 'models', label: 'Models & keys', icon: 'sparkles' }, { id: 'agents', label: 'Coding agents', icon: 'rocket' }, { id: 'access', label: 'Users & access', icon: 'users' }]} />
        </div>
      )}
      <div role="tabpanel" id={`settings-panel-${active}`} aria-labelledby={`settings-tab-${active}`}>
        {active === 'models' ? <ModelsTab userId={user.id} /> : active === 'agents' ? <CodingAgentsTab /> : <AccessTab />}
      </div>
    </>
  );
}
