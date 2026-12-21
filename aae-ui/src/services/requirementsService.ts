import { requirementDetails } from '@/data/mockData';
import type { RequirementStatus, AddRequirementRequest, ArchitectureView, CombineDiagramsRequest, AnalysisJob, ArchitectInputs, ProjectArchitectInputs, BriefMeta, ImplementationBrief, ChangePlan, DiagramSet, RequirementDiagrams, ImpactAnalysis, ImportFormat, AnalysisRequest, AnalysisRunInfo, PriorityAdjustment, Requirement, RequirementDetail, RequirementSummary, TestCaseOverview, Ticket} from '@/types';
import { ApiError, api, clone, delay } from './http';

const base = (projectId: string) => `/projects/${encodeURIComponent(projectId)}`;

function toDetail(r: Requirement): RequirementDetail {
  const last = r.history[r.history.length - 1];
  return {
    id: r.id,
    title: r.title,
    status: r.status ?? 'In Review',
    statement: r.statement,
    priority: r.priority,
    source: `Requirements analysis — ${r.externalId}`,
    owner: r.owner,
    updatedAt: last?.at ?? new Date().toISOString(),
    architect: { decisions: '', constraints: '', rationale: '' },
    diagrams: [],
    checklist: [
      { label: 'Statement is atomic and verifiable', state: r.qualityIssues.length ? 'warning' : 'done' },
      { label: 'Acceptance criteria are defined', state: r.acceptanceCriteria.length ? 'done' : 'pending' },
      { label: 'Broken into coding-ready tasks', state: r.taskDetails.length ? 'done' : 'pending' },
      { label: 'Priority reviewed by a human', state: r.overridden ? 'done' : 'pending' },
    ],
    quality: [],
    lastEvaluatedAt: last?.at ?? new Date().toISOString(),
    analysis: r,
  };
}

export const requirementsService = {
  list(projectId: string, runId?: string): Promise<Requirement[]> {
    return api<Requirement[]>(`${base(projectId)}/requirements`, { query: { runId } });
  },
  summary(projectId: string, runId?: string): Promise<RequirementSummary> {
    return api<RequirementSummary>(`${base(projectId)}/requirements/summary`, { query: { runId } });
  },
  /** Analysis requirements come from the API (ids like M1, REQ-AAE-09). Only the few demo architecture specs (REQ-0012 ...) are fixtures. */
  async get(id: string, projectId?: string): Promise<RequirementDetail> {
    const fixture = requirementDetails[id];
    if (fixture) {
      await delay();
      return clone(fixture);
    }
    if (!projectId) throw new ApiError('Select a project first.', 400);
    return toDetail(await api<Requirement>(`${base(projectId)}/requirements/${encodeURIComponent(id)}`));
  },
  /** Move a requirement to a lifecycle status (In Review, Approved, In Progress, Implemented, Deferred); the change is kept in its history. */
  setStatus(projectId: string, id: string, status: RequirementStatus, note = '', by?: string): Promise<Requirement> {
    return api<Requirement>(`${base(projectId)}/requirements/${encodeURIComponent(id)}/status`, { method: 'PATCH', body: { status, note, by } });
  },
  adjustPriority(projectId: string, id: string, adj: PriorityAdjustment): Promise<Requirement> {
    return api<Requirement>(`${base(projectId)}/requirements/${encodeURIComponent(id)}/priority`, { method: 'PATCH', body: adj });
  },

  // --- analysis ---------------------------------------------------------------------
  startAnalysis(projectId: string, req: AnalysisRequest): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/analyses`, { method: 'POST', body: req });
  },
  /** Import requirements that are already implemented: they join the backlog as Implemented, without being analysed. Job. */
  importRequirements(projectId: string, req: { text: string; format: ImportFormat; by?: string }): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/requirements/import`, { method: 'POST', body: req });
  },
  /** Add ONE requirement: it is analysed and merged into the project's backlog. */
  addRequirement(projectId: string, req: AddRequirementRequest): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/requirements`, { method: 'POST', body: req });
  },
  /** Impact of a requirement (internal or external id) on the project's existing code; null if never analysed. */
  getImpact(projectId: string, ref: string): Promise<ImpactAnalysis | null> {
    return api<ImpactAnalysis | null>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/impact`);
  },
  runImpact(projectId: string, ref: string): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/impact`, { method: 'POST' });
  },
  /** Assign a requirement to a person or a coding agent (`null` clears it). */
  assign(projectId: string, ref: string, assignee: string | null, assigneeType: 'user' | 'agent' | null, by: string): Promise<{ id: string; assignee: string | null; assigneeType: 'user' | 'agent' | null }> {
    return api(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/assignee`, { method: 'PUT', body: { assignee, assigneeType, by } });
  },
  /** The saved implementation brief of a requirement (latest or a version); null if none. */
  getBrief(projectId: string, ref: string, version?: number): Promise<ImplementationBrief | null> {
    return api<ImplementationBrief | null>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/brief`, { query: { version: version === undefined ? undefined : String(version) } });
  },
  /** Save the current generated items as a new brief version (no-op when nothing changed). */
  saveBrief(projectId: string, ref: string, by = 'ui-user'): Promise<ImplementationBrief> {
    return api<ImplementationBrief>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/brief`, { method: 'POST', query: { by } });
  },
  briefVersions(projectId: string, ref: string): Promise<BriefMeta[]> {
    return api<BriefMeta[]>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/brief/versions`);
  },
  /** The project's default architect inputs (all empty, revision 0, when none were saved). */
  getProjectArchitectInputs(projectId: string): Promise<ProjectArchitectInputs> {
    return api<ProjectArchitectInputs>(`${base(projectId)}/architect-inputs`);
  },
  /** Save the architect inputs once for the whole project; requirements use them for the fields they leave empty. */
  saveProjectArchitectInputs(projectId: string, input: { decisions: string; constraints: string; rationale: string; stacks?: string[]; by?: string }): Promise<ProjectArchitectInputs> {
    return api<ProjectArchitectInputs>(`${base(projectId)}/architect-inputs`, { method: 'PUT', body: input });
  },
  getArchitectInputs(projectId: string, ref: string): Promise<ArchitectInputs> {
    return api<ArchitectInputs>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/architect-inputs`);
  },
  /** Saving marks the requirement's diagrams as stale until they are regenerated. */
  saveArchitectInputs(projectId: string, ref: string, input: { decisions: string; constraints: string; rationale: string; stacks?: string[]; by?: string }): Promise<ArchitectInputs> {
    return api<ArchitectInputs>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/architect-inputs`, { method: 'PUT', body: input });
  },
  getDiagrams(projectId: string, ref: string): Promise<DiagramSet> {
    return api<DiagramSet>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/diagrams`);
  },
  /** Regenerate the Mermaid diagrams from the saved change plan and the current architect inputs (job). */
  regenerateDiagrams(projectId: string, ref: string): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/diagrams`, { method: 'POST' });
  },
  projectDiagrams(projectId: string): Promise<RequirementDiagrams[]> {
    return api<RequirementDiagrams[]>(`${base(projectId)}/diagrams`);
  },
  /** Combine the diagrams of the whole project (or of `requirementIds`) into one saved architecture view (job; the result is the view). */
  combineDiagrams(projectId: string, body: CombineDiagramsRequest): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/architecture/combine`, { method: 'POST', body });
  },
  architectureViews(projectId: string): Promise<ArchitectureView[]> {
    return api<ArchitectureView[]>(`${base(projectId)}/architecture/views`);
  },
  deleteArchitectureView(projectId: string, viewId: number): Promise<void> {
    return api<void>(`${base(projectId)}/architecture/views/${viewId}`, { method: 'DELETE' });
  },
  /** The change plan saved against the project for a requirement (internal or external id); null if none. */
  getPlan(projectId: string, ref: string): Promise<{ plan: ChangePlan; markdown: string; stale?: boolean; staleReasons?: string[] } | null> {
    return api(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/plan`);
  },
  /** Analyze an existing requirement and save the plan against the project (job; re-running replaces it). */
  runPlan(projectId: string, ref: string): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/plan`, { method: 'POST' });
  },
  deletePlan(projectId: string, ref: string): Promise<void> {
    return api<void>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/plan`, { method: 'DELETE' });
  },
  /** 'Just analyze': detailed change plan for a candidate requirement; nothing is added to the backlog. Poll the job; `result` has the plan. */
  analyzeOnly(projectId: string, req: Omit<AddRequirementRequest, 'analyzeImpact'>): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/requirements/analyze`, { method: 'POST', body: req });
  },
  /** Write the implementation tasks from the architecture (inputs, change plan, diagrams), replacing the draft tasks and their tickets. Job. */
  generateTasks(projectId: string, ref: string): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/tasks/generate`, { method: 'POST' });
  },
  /** The quality-engineering tickets of a requirement: one per test level, created with the test cases. */
  qualityTasks(projectId: string, ref: string): Promise<Ticket[]> {
    return api<Ticket[]>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/quality-tasks`);
  },
  /** The test cases in full, with their last results and how the test analysis agent designed them. */
  testCases(projectId: string, ref: string): Promise<TestCaseOverview> {
    return api<TestCaseOverview>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/test-cases`);
  },
  /** Create the test cases from the requirement and its architecture, and the tickets that automate them. Existing cases are updated, kept or retired. Job. */
  designTestCases(projectId: string, ref: string): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/test-cases/design`, { method: 'POST' });
  },
  /** Run the automated tests that carry the test-case ids in the project's repositories. Job; the server must allow it. */
  runTestCases(projectId: string, ref: string): Promise<AnalysisJob> {
    return api<AnalysisJob>(`${base(projectId)}/requirements/${encodeURIComponent(ref)}/test-cases/run`, { method: 'POST' });
  },
  getJob(jobId: string): Promise<AnalysisJob> {
    return api<AnalysisJob>(`/jobs/${encodeURIComponent(jobId)}`);
  },
  listRuns(projectId: string): Promise<AnalysisRunInfo[]> {
    return api<AnalysisRunInfo[]>(`${base(projectId)}/analyses`);
  },
  exportUrl(projectId: string, runId = 'latest', format: 'json' | 'md' | 'csv' = 'md'): string {
    return `/api${base(projectId)}/analyses/${encodeURIComponent(runId)}/export?format=${format}`;
  },
};
