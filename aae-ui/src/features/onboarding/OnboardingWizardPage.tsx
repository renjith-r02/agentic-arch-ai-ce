import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { projectService } from '@/services/projectService';
import { repositoryService } from '@/services/repositoryService';
import { useSession } from '@/app/SessionContext';
import { useAsync } from '@/hooks/useAsync';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Button, Card, ErrorState, PageHeader, Spinner, Stepper, type Step } from '@/components/ui';
import type { OnboardingData } from '@/types';
import { estimateConfidence, initialState, newRepositoryDraft, onboardingReducer, validateStep, type OnboardingState, type StepIndex } from './onboardingReducer';
import { ProjectDetailsStep } from './steps/ProjectDetailsStep';
import { ConnectRepositoryStep } from './steps/ConnectRepositoryStep';
import { ApplyStandardsStep } from './steps/ApplyStandardsStep';
import { ProjectSummary } from './ProjectSummary';
import styles from './Onboarding.module.css';

const STEPS: Step[] = [
  { title: 'Project Details', subtitle: 'Project basics' },
  { title: 'Connect Repository', subtitle: 'Build knowledge base' },
  { title: 'Configure & Review', subtitle: 'Apply standards' },
];
const DRAFT_KEY = 'aae.onboarding.draft';

function loadDraft(): OnboardingState {
  try {
    const raw = sessionStorage.getItem(DRAFT_KEY);
    if (raw) return { ...initialState, data: { ...initialState.data, ...(JSON.parse(raw) as Partial<OnboardingData>) } };
  } catch {
    /* storage unavailable — start fresh */
  }
  return initialState;
}

export default function OnboardingWizardPage() {
  useDocumentTitle('Onboard New Project');
  const navigate = useNavigate();
  const { refreshProjects } = useSession();
  const [state, dispatch] = useReducer(onboardingReducer, undefined, loadDraft);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string>();
  const { data: options, loading, error, reload } = useAsync(() => projectService.getOnboardingOptions(), []);
  const stackCatalog = useAsync(() => repositoryService.stacks(), []);
  const [inspecting, setInspecting] = useState<Set<string>>(new Set());
  const stateRef = useRef(state);

  stateRef.current = state;
  const { step, data, errors } = state;
  // Start with one empty repository row so the form is never blank.
  useEffect(() => {
    if (stateRef.current.data.repositories.length === 0) dispatch({ type: 'update', patch: { repositories: [newRepositoryDraft()] } });
  }, []);
  const update = useCallback((patch: Partial<OnboardingData>) => dispatch({ type: 'update', patch }), []);
  const confidence = useMemo(() => estimateConfidence(data), [data]);

  // Preselect the first published standard so the step is valid by default.
  const firstStandard = options?.standardOptions[0]?.id;
  useEffect(() => {
    if (firstStandard && !state.data.standardId) update({ standardId: firstStandard });
  }, [firstStandard, state.data.standardId, update]);

  const goNext = () => {
    const stepErrors = validateStep(step, data);
    if (Object.keys(stepErrors).length) {
      dispatch({ type: 'setErrors', errors: stepErrors });
      // Move focus to the first invalid control for keyboard / screen reader users.
      requestAnimationFrame(() => document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
      return;
    }
    dispatch({ type: 'goTo', step: (step + 1) as StepIndex });
  };

  const inspect = async (key?: string): Promise<void> => {
    if (!key) {
      await Promise.all(stateRef.current.data.repositories.filter((r) => r.location.trim()).map((r) => inspect(r.key)));
      return;
    }
    const repo = stateRef.current.data.repositories.find((r) => r.key === key);
    if (!repo?.location.trim()) return;
    setInspecting((s) => new Set(s).add(key));
    try {
      const result = await projectService.inspectRepository(repo.location);
      dispatch({ type: 'update', patch: { repositories: stateRef.current.data.repositories.map((r) => (r.key === key ? { ...r, inspect: result, name: r.name || undefined } : r)) } });
    } catch (e) {
      const message = e instanceof Error ? e.message : 'Could not check the repository.';
      dispatch({ type: 'update', patch: { repositories: stateRef.current.data.repositories.map((r) => (r.key === key ? { ...r, inspect: { ok: false, message } } : r)) } });
    } finally {
      setInspecting((s) => {
        const n = new Set(s);
        n.delete(key);
        return n;
      });
    }
  };

  const saveAndExit = () => {
    try {
      sessionStorage.setItem(DRAFT_KEY, JSON.stringify(data));
    } catch {
      /* ignore */
    }
    navigate('/projects');
  };

  const cancel = () => {
    try {
      sessionStorage.removeItem(DRAFT_KEY);
    } catch {
      /* ignore */
    }
    navigate('/projects');
  };

  const submit = async () => {
    const allErrors = { ...validateStep(0, data), ...validateStep(2, data) };
    if (Object.keys(allErrors).length) {
      dispatch({ type: 'goTo', step: allErrors.standardId ? 2 : 0 });
      dispatch({ type: 'setErrors', errors: allErrors });
      return;
    }
    setSubmitting(true);
    setSubmitError(undefined);
    try {
      const created = await projectService.create(data);
      await refreshProjects();
      sessionStorage.removeItem(DRAFT_KEY);
      navigate('/projects', { state: { created: data.name, repositories: created.repositories.length, scanning: created.scanJobs.length, warnings: created.warnings } });
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Could not create project.');
    } finally {
      setSubmitting(false);
    }
  };

  if (error) return <ErrorState message="Could not load onboarding options." onRetry={reload} />;
  if (loading || !options) return <Spinner label="Loading onboarding" />;

  const isLast = step === STEPS.length - 1;

  return (
    <>
      <PageHeader
        title="Onboard New Project"
        description={`Step ${step + 1} of ${STEPS.length}: ${STEPS[step]?.title}`}
        actions={
          <Button leftIcon="save" onClick={saveAndExit}>
            Save &amp; Exit
          </Button>
        }
      />

      <Card className={styles.stepperCard}>
        <Stepper steps={STEPS} current={step} onStepClick={(i) => dispatch({ type: 'goTo', step: i as StepIndex })} />
      </Card>

      <div className={isLast ? styles.withSummary : undefined}>
        <Card as="section" aria-label={STEPS[step]?.title}>
          <form
            noValidate
            onSubmit={(e) => {
              e.preventDefault();
              if (isLast) void submit();
              else goNext();
            }}
          >
            {step === 0 && <ProjectDetailsStep data={data} errors={errors} users={options.users} techOptions={options.techStackOptions} onChange={update} />}
            {step === 1 && (
              <ConnectRepositoryStep data={data} errors={errors} branches={options.branches} stacks={stackCatalog.data ?? []} confidence={confidence} inspecting={inspecting} onChange={update} onInspect={(k) => void inspect(k)} />
            )}
            {step === 2 && <ApplyStandardsStep data={data} errors={errors} options={options.standardOptions} onChange={update} />}

            {submitError && (
              <p className={styles.error} role="alert">
                {submitError}
              </p>
            )}

            <div className={styles.actions}>
              {step > 0 ? (
                <Button leftIcon="arrowLeft" onClick={() => dispatch({ type: 'goTo', step: (step - 1) as StepIndex })}>
                  Back
                </Button>
              ) : (
                <span />
              )}
              <div className={styles.actionsRight}>
                <Button variant="ghost" onClick={cancel}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" rightIcon={isLast ? undefined : 'arrowRight'} leftIcon={isLast ? 'rocket' : undefined} loading={submitting}>
                  {isLast ? 'Create Project' : 'Continue'}
                </Button>
              </div>
            </div>
          </form>
        </Card>

        {isLast && <ProjectSummary data={data} users={options.users} standards={options.standardOptions} />}
      </div>
    </>
  );
}
