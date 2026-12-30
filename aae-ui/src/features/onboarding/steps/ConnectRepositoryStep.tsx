import { useEffect, useState } from 'react';
import type { OnboardingData, RepositoryDraft, ScanMode, StackInfo } from '@/types';
import { Icon } from '@/components/icons/Icon';
import { Badge, Button, Checkbox, DonutChart, RadioCard, SelectInput, TextInput } from '@/components/ui';
import { BrowseFolderButton } from '../BrowseFolderButton';
import { newRepositoryDraft, type Errors } from '../onboardingReducer';
import styles from '../Onboarding.module.css';

interface Props {
  data: OnboardingData;
  errors: Errors;
  branches: string[];
  stacks: StackInfo[];
  confidence: number;
  inspecting: Set<string>;
  onChange: (patch: Partial<OnboardingData>) => void;
  /** Validate one repository, or all of them when no key is given. */
  onInspect: (key?: string) => void;
}

const confidenceBand = (v: number) =>
  v >= 70
    ? { color: 'var(--color-success)', title: 'Good starting point', text: 'We expect solid coverage for core functionality. You can improve this by including more documentation and tests.' }
    : v >= 40
      ? { color: '#f2c12e', title: 'Moderate coverage expected', text: 'Validate the connection and add documentation to raise confidence.' }
      : { color: 'var(--color-danger)', title: 'Limited coverage expected', text: 'Check the repository location and your access.' };

export function ConnectRepositoryStep({ data, errors, branches, stacks, confidence, inspecting, onChange, onInspect }: Props) {
  const band = confidenceBand(confidence);
  const [primary = newRepositoryDraft(), ...extra] = data.repositories;
  const all = data.repositories;

  const setRepo = (key: string, patch: Partial<RepositoryDraft>) => onChange({ repositories: all.map((r) => (r.key === key ? { ...r, ...patch } : r)) });
  const toggleStack = (r: RepositoryDraft, id: string) => {
    const current = r.stacks ?? r.inspect?.stacks?.map((s) => s.id) ?? [];
    setRepo(r.key, { stacks: current.includes(id) ? current.filter((s) => s !== id) : [...current, id] });
  };
  const result = primary.inspect;
  const branchOptions = Array.from(new Set([...(result?.branch ? [result.branch] : []), ...branches]));
  const anyInspecting = inspecting.size > 0;
  // A chosen folder waits here until it is in the form, then it is validated.
  const [chosen, setChosen] = useState<{ key: string; path: string }>();
  useEffect(() => {
    if (chosen && all.find((r) => r.key === chosen.key)?.location === chosen.path) {
      onInspect(chosen.key);
      setChosen(undefined);
    }
  }, [chosen, all, onInspect]);
  const handlePicked = (key: string, path: string) => {
    onChange({ repositories: (all.length ? all : [primary]).map((r) => (r.key === key ? { ...r, location: path, inspect: undefined, stacks: undefined } : r)) });
    setChosen({ key, path });
  };
  const browseButton = (r: RepositoryDraft, label: string) => (
    <BrowseFolderButton current={r.location} label={label} onPick={(path) => handlePicked(r.key, path)} />
  );

  const stackPicker = (r: RepositoryDraft) =>
    r.inspect?.ok && (
      <fieldset className={styles.stackBox}>
        <legend>Technology stacks to scan</legend>
        {r.inspect.kind === 'remote' && <p className={styles.hint}>Stacks are detected after the repository is cloned.</p>}
        <div className={styles.stackGrid}>
          {stacks.map((s) => {
            const detected = r.inspect?.stacks?.find((d) => d.id === s.id);
            const checked = (r.stacks ?? r.inspect?.stacks?.map((d) => d.id) ?? []).includes(s.id);
            return (
              <Checkbox
                key={s.id}
                label={<>{s.label} {detected && <Badge tone="green">detected</Badge>}</>}
                description={s.extraScanner || (s.cgcParsed ? 'Code parsed by CodeGraphContext' : '')}
                checked={checked}
                onChange={() => toggleStack(r, s.id)}
                title={detected?.evidence.join(', ')}
              />
            );
          })}
        </div>
      </fieldset>
    );

  return (
    <div className={styles.repoLayout}>
      <div className={styles.formStack}>
        <div>
          <h2 className={styles.sectionTitle}>Connect Repository</h2>
          <p className={styles.sectionSub}>Connect your code repository to scan and build your knowledge base.</p>
        </div>
        <TextInput
          label="Repository URL"
          info="A local folder path or an HTTPS / SSH git URL"
          leading={<Icon name="github" size={20} />}
          value={primary.location}
          error={errors.repositories}
          hint="Enter the full HTTPS or SSH URL of your repository, or a local folder path."
          onChange={(e) => onChange({ repositories: [{ ...primary, location: e.target.value, inspect: undefined, stacks: undefined }, ...extra] })}
        />
        <div className={styles.browseRow}>
          {browseButton(primary, 'Browse for the repository folder')}
          <span className={styles.hint}>or choose a local folder instead of typing its path</span>
        </div>
        <SelectInput
          label="Branch (optional)"
          info="Defaults to the repository's default branch"
          hint="Leave blank to use the default branch."
          value={primary.branch ?? ''}
          onChange={(e) => onChange({ repositories: [{ ...primary, branch: e.target.value }, ...extra] })}
        >
          <option value="">Default branch</option>
          {branchOptions.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
        </SelectInput>
        <Checkbox label="Validate repository access" description="AAE will verify access and fetch repository metadata." checked={data.validateAccess} onChange={(e) => onChange({ validateAccess: e.target.checked })} />
        <Button block leftIcon="refresh" onClick={() => onInspect()} loading={anyInspecting} disabled={!data.validateAccess || !all.some((r) => r.location.trim())}>
          Validate Connection
        </Button>
        {result && (
          <p className={result.ok && !result.projectId ? styles.success : styles.error} role="status">
            <Icon name={result.ok && !result.projectId ? 'checkCircle' : 'alert'} size={16} />{' '}
            {result.projectId ? `Already bound to project “${result.projectId}”.` : result.message}
            {result.ok && result.kind === 'local' && result.name && (
              <span className={styles.hint}> · {result.name}{result.branch ? ` @ ${result.branch}` : ''}</span>
            )}
          </p>
        )}
        {stackPicker(primary)}

        <details className={styles.moreRepos} open={extra.length > 0}>
          <summary>Additional repositories {extra.length > 0 && `(${extra.length})`}</summary>
          <ul className={styles.repoList}>
            {extra.map((r, i) => (
              <li key={r.key} className={styles.repoRow}>
                <div className={styles.repoInputs}>
                  <label className={styles.repoField}>
                    <span>Repository {i + 2}: local path or git URL</span>
                    <input
                      value={r.location}
                      onChange={(e) => setRepo(r.key, { location: e.target.value, inspect: undefined, stacks: undefined })}
                      onBlur={() => r.location.trim() && !r.inspect && onInspect(r.key)}
                      aria-invalid={r.inspect ? !r.inspect.ok : undefined}
                    />
                  </label>
                  {browseButton(r, `Browse for the folder of repository ${i + 2}`)}
                  <label className={styles.repoFieldSm}>
                    <span>Branch</span>
                    <input value={r.branch ?? ''} placeholder={r.inspect?.branch || 'default'} onChange={(e) => setRepo(r.key, { branch: e.target.value })} />
                  </label>
                  <Button size="sm" onClick={() => onChange({ repositories: all.filter((x) => x.key !== r.key) })} aria-label={`Remove repository ${i + 2}`}>
                    Remove
                  </Button>
                </div>
                {r.inspect && (
                  <p className={r.inspect.ok && !r.inspect.projectId ? styles.success : styles.error} role="status">
                    <Icon name={r.inspect.ok && !r.inspect.projectId ? 'checkCircle' : 'alert'} size={16} /> {r.inspect.projectId ? `Already bound to project “${r.inspect.projectId}”.` : r.inspect.message}
                  </p>
                )}
                {stackPicker(r)}
              </li>
            ))}
          </ul>
          <Button size="sm" leftIcon="plus" onClick={() => onChange({ repositories: [...all, newRepositoryDraft()] })}>
            Add another repository
          </Button>
        </details>
      </div>

      <aside className={styles.confidence} aria-labelledby="confidence-title">
        <h3 id="confidence-title" className={styles.sectionTitleSm}>
          Knowledge Confidence Preview <Icon name="info" size={16} title="An estimate before the first scan" />
        </h3>
        <p className={styles.sectionSub}>Estimated quality of the knowledge base after scan.</p>
        <div className={styles.donutWrap}>
          <DonutChart
            size={150}
            thickness={20}
            label={`${confidence}% confidence`}
            segments={[
              { label: 'Confidence', value: confidence, color: band.color },
              { label: 'Remaining', value: 100 - confidence, color: 'var(--color-border)' },
            ]}
          >
            <div>
              <div className={styles.donutValue}>{confidence}%</div>
              <div className={styles.donutLabel}>Confidence</div>
            </div>
          </DonutChart>
        </div>
        <ul className={styles.legendList}>
          <li><span style={{ background: 'var(--color-success)' }} /> High (70–100%)</li>
          <li><span style={{ background: '#f2c12e' }} /> Medium (40–69%)</li>
          <li><span style={{ background: 'var(--color-danger)' }} /> Low (0–39%)</li>
        </ul>
        <div className={styles.tip}>
          <Icon name="sparkles" size={22} />
          <div>
            <strong>{band.title}</strong>
            <p>{band.text}</p>
          </div>
        </div>
      </aside>

      <fieldset className={styles.scanBox}>
        <legend className={styles.scanLegend}>
          <Icon name="calendar" size={20} /> Scan Repository
        </legend>
        <p className={styles.sectionSub}>Choose when to scan the repository and build your knowledge base.</p>
        <div className={styles.scanOptions}>
          <RadioCard
            name="scanMode"
            value="now"
            checked={data.scanMode === 'now'}
            onChange={(v) => onChange({ scanMode: v as ScanMode })}
            title="Scan now"
            aside={<Badge tone="green">Recommended</Badge>}
            description="Start scanning immediately after setup. Takes 2–5 minutes."
          />
          <RadioCard
            name="scanMode"
            value="later"
            checked={data.scanMode === 'later'}
            onChange={(v) => onChange({ scanMode: v as ScanMode })}
            title="Scan later"
            description="Save configuration now and scan manually later from the project dashboard."
          />
        </div>
        <p className={styles.note}>
          <Icon name="info" size={16} /> You can always trigger a scan anytime from the project settings.
        </p>
      </fieldset>
    </div>
  );
}
