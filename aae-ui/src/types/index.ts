export type ProjectStatus = 'Active' | 'Maintenance' | 'Archived';

export interface Project {
  id: string;
  name: string;
  description: string;
  status: ProjectStatus;
  team: string;
  updatedAt: string; // ISO date
  updatedBy: string;
  icon: 'phone' | 'hanger' | 'card' | 'folder';
  accent: 'blue' | 'purple' | 'green';
  /** Prefix of the project's internal ids, e.g. AAE -> REQ-AAE-01. */
  acronym?: string;
}

/** What deleting a project removes (shown in the confirmation). */
export interface ProjectDeletionPreview {
  project: { id: string; name: string; acronym: string };
  counts: {
    requirements: number;
    analysisRuns: number;
    tickets: number;
    implementationBriefs: number;
    architectureViews: number;
    repositories: number;
    /** null when Qdrant could not be reached. */
    codeChunks: number | null;
    graphNodes: number;
    accessGrants: number;
  };
  repositories: Array<{ name: string; path: string; source: string }>;
  runningJobs: string[];
  clonedFiles: string | null;
}

export interface User {
  id: string;
  name: string;
  email: string;
  role: string;
}

export interface StackInfo {
  id: string;
  label: string;
  description: string;
  cgcParsed: boolean;
  extraScanner: string;
}

export interface RepositoryInspect {
  ok: boolean;
  message: string;
  kind?: 'local' | 'remote';
  path?: string;
  name?: string;
  branch?: string;
  remoteUrl?: string;
  stacks?: Array<{ id: string; label: string; evidence: string[] }>;
  projectId?: string | null;
}

/** A repository being added in the onboarding wizard (not yet saved). */
export interface RepositoryDraft {
  key: string;
  location: string;
  name?: string;
  branch?: string;
  /** Stack ids to scan; undefined = auto-detect. */
  stacks?: string[];
  inspect?: RepositoryInspect;
}

export type RepositoryStatus = 'registered' | 'scanning' | 'scanned' | 'failed';

export interface Repository {
  id: string;
  projectId: string;
  name: string;
  path: string;
  remoteUrl: string;
  branch: string;
  source: 'local' | 'clone';
  stacks: StackInfo[];
  status: RepositoryStatus;
  configPath: string;
  createdAt: string;
  lastScanAt: string | null;
  lastScanSeconds: number | null;
  lastScanError: string | null;
  graph: string;
  description: string;
  visibility: 'internal' | 'private' | 'public';
  indexMarkdown: boolean;
  includeSubdirectories: boolean;
  autoSync: boolean;
  readiness: { score: number; scanned: boolean; label: string; notes: string[] };
  summary: {
    nodes?: Record<string, number>;
    relationships?: Record<string, number>;
    totalNodes?: number;
    totalRelationships?: number;
    assets?: Record<string, number>;
    codeIndex?: { points: number; error?: string };
    /** Classes described by purpose during the scan. */
    classPurposes?: { classes: number; embedded?: number; error?: string };
  };
}

export interface GraphSummary {
  graph: string;
  up: boolean;
  nodes: Record<string, number>;
  totalNodes: number;
  repositories: Array<{ repositoryId: string; name: string; totalNodes: number; totalRelationships: number }>;
}

export interface ProjectCreated extends Project {
  repositories: Repository[];
  scanJobs: AnalysisJob[];
  warnings: string[];
}

export type ScanMode = 'now' | 'later';

export interface OnboardingData {
  name: string;
  description: string;
  ownerId: string;
  techStack: string[];
  /** Repositories to onboard with the project (local paths or git URLs). */
  repositories: RepositoryDraft[];
  validateAccess: boolean;
  scanMode: ScanMode;
  standardId: string;
  /** Prefix of the internal ids (REQ-<acronym>-01, TSK-<acronym>-01 ...); derived from the name when empty. */
  acronym: string;
}

export type StandardCategory = 'security' | 'coding' | 'architecture' | 'testing';

/** A published standard a project can adopt (onboarding step 3). */
export interface StandardOption {
  id: string;
  name: string;
  description: string;
  tag: string;
  version: string;
  kind: StandardCategory;
  category: StandardCategory;
  techStack: string | null;
}

export type RuleLevel = 'Required' | 'Recommended' | 'Optional';
export type ChangeType = 'Major' | 'Minor' | 'Patch';

export interface StandardRule {
  id: string;
  title: string;
  description: string;
  level: RuleLevel;
  tags: string[];
}

export interface StandardMetadata {
  owner: string;
  appliesTo: string;
  tags: string[];
}

/** A rule read from pasted text, before it is added to the draft. */
export interface ImportedRule {
  title: string;
  description: string;
  level: RuleLevel;
  /** The kind of standard the rule was recognised as belonging to. */
  category: StandardCategory;
  /** A rule with this title is already in the standard. */
  exists: boolean;
}

export interface GroupedImportResult {
  method: string;
  warnings: string[];
  /** Coding rules that could not be filed because no technology was given. */
  unplaced: string[];
  groups: { category: StandardCategory; standardId: string; created: boolean; added: number; skippedDuplicates: number; total: number }[];
}

export interface ImportPreview {
  rules: ImportedRule[];
  warnings: string[];
  method: 'parser' | 'llm';
}

export interface StandardContent {
  rules: StandardRule[];
  metadata: StandardMetadata;
  notes: string;
}

export interface Person {
  id: string;
  name: string;
  role: string;
}

export interface StandardVersion {
  id: number;
  standardId: string;
  /** null while the version is a draft */
  version: string | null;
  /** The number the draft will get when published (equals `version` once published). */
  targetVersion: string;
  status: 'draft' | 'published';
  changeType: ChangeType;
  versionNotes: string;
  reviewers: Person[];
  content: StandardContent;
  baseVersion: string | null;
  changes: { added: number; updated: number; removed: number; other: number; total: number } | null;
  createdAt: string;
  createdBy: string;
  updatedAt: string;
  updatedBy: string;
  publishedAt: string | null;
  publishedBy: string | null;
}

export interface StandardSummary {
  id: string;
  category: StandardCategory;
  categoryLabel: string;
  techStack: string | null;
  title: string;
  description: string;
  latestPublished: string | null;
  hasDraft: boolean;
  ruleCount: number;
  updatedAt: string;
}

export interface StandardDetail {
  standard: StandardSummary;
  versions: StandardVersion[];
  current: StandardVersion | null;
}

export interface StandardsMeta {
  categories: Array<{ id: StandardCategory; label: string; description: string }>;
  techStackSuggestions: string[];
  levels: RuleLevel[];
  changeTypes: ChangeType[];
  users: User[];
}

export interface DraftInput {
  content: StandardContent;
  changeType: ChangeType;
  versionNotes: string;
  reviewers: string[];
  by: string;
}

export type MoSCoW = 'Must' | 'Should' | 'Could' | "Won't";
export type Level = 'High' | 'Medium' | 'Low';

export interface SubTaskDetail {
  /** TSK-<acronym>-01; empty on older runs. */
  id?: string;
  title: string;
  description: string;
  estCodingTokens: number;
  /** Auto tags from the layers the task changes: layer:ui, layer:service. */
  tags?: string[];
}

export interface PriorityChange {
  at: string;
  by: string;
  priority: Level | null;
  rank: number | null;
  note: string;
}

/** A prioritised requirement produced by the requirements-analysis agent. */
export type RequirementStatus = 'In Review' | 'Approved' | 'In Progress' | 'Implemented' | 'Deferred';

export interface StatusChange {
  at: string;
  by: string;
  previous: RequirementStatus;
  status: RequirementStatus;
  note: string;
}

export interface Requirement {
  /** Internal id (REQ-AAE-07): stable and unique within the project. */
  id: string;
  /** Traceable id from the source (M1, JIRA-42); equals `id` when none was given. */
  externalId: string;
  title: string;
  moscow: MoSCoW;
  /** Effective priority: the human override when set, otherwise the agent's judgement. */
  priority: Level;
  impact: Level;
  effort: Level;
  quadrant: 'Q1' | 'Q2' | 'Q3' | 'Q4';
  summary: string;
  module: string;
  owner: string;
  wiegers: { score: number; band: Level; benefit: number; penalty: number; cost: number; risk: number };
  /** Titles of the requirement's tasks (one to many). */
  tasks: string[];
  acceptanceCriteria: string[];
  /** Linked architecture-assurance specification, if one exists. */
  specId?: string | null;
  runId: string;
  /** Lifecycle status (managed by people); `suggestedStatus` is what the progress of its Task tickets points to, never applied automatically. */
  status: RequirementStatus;
  statusUpdatedAt?: string | null;
  statusUpdatedBy?: string | null;
  statusHistory?: StatusChange[];
  /** Who the requirement is assigned to: a coding agent assigned a requirement works all its tasks and test cases. */
  assignee?: string | null;
  assigneeType?: 'user' | 'agent' | null;
  tasksDone?: number;
  tasksTotal?: number;
  suggestedStatus?: RequirementStatus | null;
  /** Already implemented when it was imported: never analysed, so priority, scores and effort are only defaults. */
  imported?: boolean;
  rank: number;
  statement: string;
  subModule: string;
  effortTokens: number;
  quadrantLabel: string;
  taskDetails: SubTaskDetail[];
  /** TC-<acronym>-01: at least one per acceptance criterion. `requirementsService.testCases` returns them in full. */
  testCases?: Array<{ id: string; title: string; criterion: string; path?: TestCaseDetail['path']; level?: string }>;
  impactRationale: string;
  priorityRationale: string;
  agentPriority: Level;
  agentRank: number;
  humanPriority: Level | null;
  humanRank: number | null;
  overridden: boolean;
  qualityIssues: string[];
  history: PriorityChange[];
}

export type TestCaseStatus = 'passed' | 'failed' | 'error' | 'skipped' | 'not_implemented';

/** A test case designed by the test analysis agent. Placeholders (one per criterion) have no steps, data or expected results. */
export interface TestCaseDetail {
  id: string;
  title: string;
  criterion: string;
  path: 'positive' | 'negative' | 'edge';
  level: string;
  priority: Level;
  tracesTo: string[];
  preconditions: string[];
  steps: string[];
  expectedResults: string[];
  postconditions: string;
  techniques: string[];
  coverageItems: string[];
  testData: Array<{ coverageItem: string; technique: string; validInvalid: 'valid' | 'invalid'; inputs: Array<{ name: string; value: string }>; expectedOutcome: string; source: string; notes: string }>;
  lastResult: { status: TestCaseStatus; at: string; tests: string[]; durationSeconds: number; message: string } | null;
}

export interface TestCaseOverview {
  testCases: TestCaseDetail[];
  analysis: {
    summary: string;
    openQuestions: string[];
    warnings: string[];
    impacts: Array<{ id: string; title: string; action: 'new' | 'updated' | 'unchanged' | 'retired'; reason: string }>;
  } | null;
  stale: boolean;
  staleReasons: string[];
  executionEnabled: boolean;
}

export interface RequirementSummary {
  runId: string | null;
  runName: string | null;
  total: number;
  byMoscow: Record<MoSCoW, number>;
  byStatus?: Record<RequirementStatus, number>;
  avgWiegers: number;
  highImpact: number;
  estimatedEffort: number;
  estimatedEffortUnit: string;
  overridden: number;
  lastUpdated: string | null;
  summary: string;
  documentSummary: string;
  assumptions: Record<string, string[]>;
  sourceIssues: Record<string, string[]>;
}

export interface PriorityAdjustment {
  priority?: Level;
  rank?: number;
  note?: string;
  by?: string;
  clear?: boolean;
}

export type JobStatus = 'queued' | 'running' | 'succeeded' | 'failed';
export interface AnalysisJob {
  id: string;
  projectId: string;
  status: JobStatus;
  createdAt: string;
  finishedAt: string | null;
  progress: string[];
  runId: string | null;
  error: string | null;
  kind?: 'analysis' | 'scan' | 'impact' | 'change-plan' | 'diagram' | 'architecture' | 'tasks' | 'test-cases' | 'test-run' | 'import';
  result?: ({ plan: ChangePlan; markdown: string } & ArchitectureView) | null;
  repositoryId?: string | null;
  requirementRef?: string | null;
}

export interface AnalysisRunInfo {
  runId: string;
  name: string;
  createdAt: string;
  model: string;
  requirements: number;
  summary: string;
}

export interface ImpactComponent {
  repository: string;
  path: string;
  symbol: string;
  kind: string;
  relation: 'similar' | 'caller' | 'subclass' | 'endpoint';
  why: string;
  changeNeeded: string;
  score: number;
  line: number | null;
}

/** Impact of a requirement on existing code: Qdrant semantic search + FalkorDB graph + LLM. */
export interface ImpactAnalysis {
  requirementId: string;
  requirementExternalId: string | null;
  generatedAt: string;
  risk: 'Low' | 'Medium' | 'High' | 'Unknown';
  summary: string;
  components: ImpactComponent[];
  endpoints: string[];
  files: string[];
  testsToUpdate: string[];
  newComponents: string[];
  risks: string[];
  warnings: string[];
  context: { qdrant_hits?: number; graph_expansions?: number; repositories?: string[] };
  source: 'llm' | 'heuristic';
}

/** The architect inputs saved once for a project: every requirement uses them for the fields it leaves empty. */
export interface ProjectArchitectInputs {
  decisions: string;
  constraints: string;
  rationale: string;
  stacks: string[];
  updatedAt: string | null;
  updatedBy: string | null;
  /** 0 when none were saved yet. */
  revision: number;
}

export interface ArchitectInputs extends ProjectArchitectInputs {
  /** The project's defaults (null when none were saved): what this requirement inherits where its own fields are empty. */
  project?: ProjectArchitectInputs | null;
}

export interface ArchitectureDiagram {
  id: string;
  title: string;
  kind: 'component' | 'sequence' | 'data' | 'deployment' | 'flow';
  description: string;
  /** Mermaid source */
  mermaid: string;
  generatedAt: string;
}

export interface DiagramSet {
  items: ArchitectureDiagram[];
  generatedAt: string | null;
  source: 'llm' | 'heuristic' | null;
  warnings: string[];
  /** The plan or the architect inputs changed after these diagrams were generated. */
  stale: boolean;
  staleReasons: string[];
  planAvailable: boolean;
}

export interface RequirementDiagrams extends DiagramSet {
  requirement: { id: string; externalId: string | null; title: string };
}

/** Diagrams of several requirements merged into one architecture view, saved against the project. */
export interface ArchitectureView {
  id: number;
  projectId: string;
  name: string;
  /** all = the whole project (every requirement that has diagrams) */
  scope: { all: boolean };
  requirementIds: string[];
  items: ArchitectureDiagram[];
  source: 'merge' | 'llm';
  warnings: string[];
  createdAt: string;
  updatedAt: string;
  createdBy: string;
  /** A source requirement's diagrams changed after the view was combined. */
  stale: boolean;
  staleReasons: string[];
}

export interface CombineDiagramsRequest {
  /** Omit for the whole project. */
  requirementIds?: string[];
  name?: string;
  useLlm?: boolean;
}

export interface BriefMeta {
  version: number;
  requirementId: string;
  externalId: string | null;
  createdAt: string;
  createdBy: string;
  contentHash: string;
}

/** Everything generated for a requirement, packaged for LLM code generation (saved per project + requirement, versioned). */
export interface ImplementationBrief extends BriefMeta {
  projectId: string;
  markdown: string;
  /** Instructions for a coding LLM followed by the brief. */
  prompt: string;
  content: Record<string, unknown>;
  stale: boolean;
  staleReasons: string[];
  latestVersion: number | null;
  /** Only on save: false when nothing changed since the latest version. */
  created?: boolean | null;
}

export interface PlannedChange {
  kind: 'modify' | 'create' | 'delete' | 'verify';
  layer: string;
  repository: string;
  component: string;
  description: string;
  details: string[];
  effortTokens: number;
  evidence: string[];
}

export interface RequirementRelation {
  requirementId: string;
  relation: 'duplicate' | 'overlaps' | 'depends_on' | 'conflicts' | 'related';
  note: string;
  externalId: string | null;
  title: string;
  score: number;
}

/** 'Just analyze': the detailed changes needed to implement a candidate requirement (nothing is added to the backlog). */
export interface ChangePlan {
  title: string;
  externalId: string | null;
  description: string;
  generatedAt: string;
  source: 'llm' | 'heuristic';
  risk: 'Low' | 'Medium' | 'High';
  estimatedEffortTokens: number;
  overview: string;
  /** How much of it the current code already implements (absent on plans written before it was assessed). */
  implementation?: 'not_started' | 'partial' | 'complete';
  alreadyCovered: string;
  relations: RequirementRelation[];
  changes: PlannedChange[];
  dataModelChanges: string[];
  apiChanges: string[];
  configChanges: string[];
  testChanges: string[];
  steps: Array<{ title: string; description: string }>;
  risks: string[];
  assumptions: string[];
  openQuestions: string[];
  warnings: string[];
  similarRequirements: Array<{ id: string; title: string; score: number }>;
  impacted: ImpactComponent[];
  endpoints: string[];
  files: string[];
  standardsUsed: string[];
  context: { qdrantHits?: number; graphExpansions?: number; repositories?: string[] };
}

export interface AddRequirementRequest {
  analyzeImpact?: boolean;
  externalId?: string;
  title: string;
  description?: string;
  stakeholder?: string;
}

/** document = free text split by the AI model; the others are read without AI. */
export type ImportFormat = 'document' | 'lines' | 'json' | 'csv';

/** Folders on the API machine, for choosing a repository (only under the allowed roots). */
export interface FolderListing {
  path: string;
  parent: string | null;
  roots: string[];
  folders: Array<{ name: string; path: string; isGit: boolean; hasAaeConfig: boolean }>;
  truncated: boolean;
}

export interface AnalysisRequest {
  text?: string;
  requirements?: Array<{ id: string; title: string; description?: string; stakeholder?: string }>;
  mode?: 'document' | 'list';
  name?: string;
  provider?: 'anthropic' | 'gemini' | 'auto';
}

export interface RequirementDetail {
  id: string;
  title: string;
  status: RequirementStatus;
  statement: string;
  priority: Level;
  source: string;
  owner: string;
  updatedAt: string;
  architect: { decisions: string; constraints: string; rationale: string };
  diagrams: { id: string; title: string; description: string; kind: 'component' | 'sequence' | 'deployment' }[];
  checklist: { label: string; state: 'done' | 'pending' | 'warning' }[];
  quality: { label: string; value: number; note: string; invert?: boolean }[];
  lastEvaluatedAt: string;
  /** Present when the requirement comes from an analysis run. */
  analysis?: Requirement;
}


// ---- portfolio overview -----------------------------------------------------------------
export interface OverviewRepository {
  id: string;
  name: string;
  path: string;
  branch: string;
  source: 'local' | 'clone';
  stacks: string[];
  status: RepositoryStatus;
  visibility: 'internal' | 'private' | 'public';
  autoSync: boolean;
  lastScanAt: string | null;
  lastScanError: string | null;
  graphNodes: number;
  graphRelationships: number;
  codeIndexPoints: number;
  readiness: number;
}

export interface OverviewStandardRef {
  id: string;
  title: string;
  category: StandardCategory;
  techStack: string | null;
  version: string;
}

export interface OverviewProject {
  project: Project;
  repositories: OverviewRepository[];
  requirements: {
    total: number;
    byMoscow: Record<MoSCoW, number>;
    highImpact: number;
    estimatedEffortTokens: number;
    analyzed: number;
    withDiagrams: number;
    withImpact: number;
    overridden: number;
    runName: string | null;
    lastUpdated: string | null;
  };
  briefs: number;
  standards: OverviewStandardRef[];
}

export interface OverviewStandard {
  id: string;
  category: StandardCategory;
  categoryLabel: string;
  techStack: string | null;
  title: string;
  latestPublished: string | null;
  hasDraft: boolean;
  ruleCount: number;
  updatedAt: string;
  appliesTo: string[];
}

export interface Overview {
  totals: {
    projects: number;
    projectsByStatus: Record<string, number>;
    repositories: number;
    repositoriesScanned: number;
    graphNodes: number;
    codeIndexPoints: number;
    requirements: number;
    requirementsAnalyzed: number;
    byMoscow: Record<MoSCoW, number>;
    briefs: number;
    standards: number;
    standardsPublished: number;
    standardsWithDraft: number;
    stacks: string[];
  };
  projects: OverviewProject[];
  standards: OverviewStandard[];
}

// ---- Tickets (AAE ticketing) ----
export type TicketType = 'architecture-change-request' | 'impact-analysis-task' | 'governance-review' | 'task' | 'bug';
export type TicketStatus = 'incoming' | 'triaged' | 'in-progress' | 'awaiting-input' | 'done';
export type TicketPriority = 'Highest' | 'High' | 'Medium' | 'Low' | 'Lowest';
export type TicketLinkType = 'blocks' | 'is blocked by' | 'relates to';

export interface TicketArtifact {
  kind: string;
  title: string;
  subtitle?: string;
  ref: string;
}

/** What implementing a Task or Bug would change, saved on the ticket by "Analyze" (also given to coding agents through MCP). */
export interface TicketAnalysisData {
  plan: ChangePlan;
  markdown: string;
  generatedAt: string;
  model: string;
  source: 'llm' | 'heuristic';
}

export interface Ticket {
  projectId: string;
  key: string;
  number: number;
  type: TicketType;
  title: string;
  description: string;
  status: TicketStatus;
  priority: TicketPriority;
  assignee: string | null;
  /** Whether the assignee is a person or an AI agent (null when unassigned). */
  assigneeType: 'user' | 'agent' | null;
  reporter: string;
  parentKey: string | null;
  labels: string[];
  architecture: Record<string, unknown>;
  artifacts: TicketArtifact[];
  /** Standards tagged on the ticket: a published version each, pulled in when it is implemented. */
  standards: StandardTag[];
  /** Set for tickets generated from an implementation brief. */
  source: { kind?: string; requirementId?: string; briefVersion?: number };
  /** The saved result of "Analyze" (an empty object until the ticket was analyzed). Only in a single ticket, not in lists. */
  analysis?: Partial<TicketAnalysisData>;
  /** In ticket lists: whether the ticket has a saved analysis (read it with the ticket). */
  hasAnalysis?: boolean;
  createdAt: string;
  updatedAt: string;
  resolvedAt: string | null;
}

/** A standard tagged on a ticket. `version` is a published version; no version on input = the latest. */
export interface StandardTag {
  id: string;
  version: string;
}

/** A tagged standard resolved at its tagged version, with the rules to follow. `outdated`: a newer version is published. */
export interface TaggedStandard extends StandardTag {
  title: string;
  category: StandardCategory | null;
  techStack: string | null;
  available: boolean;
  latestVersion: string | null;
  outdated: boolean;
  rules: Array<{ level: RuleLevel; title: string; description: string }>;
}

export interface TicketDetail extends Omit<Ticket, 'standards'> {
  standards: TaggedStandard[];
  standardsMarkdown: string;
  parent: { key: string; title: string; type: TicketType } | null;
  children: Array<{ key: string; title: string; type: TicketType; status: TicketStatus; priority: TicketPriority; assignee: string | null; assigneeType: 'user' | 'agent' | null }>;
  links: Array<{ type: TicketLinkType; key: string; title: string; status: TicketStatus; ticketType: TicketType }>;
  comments: Array<{ id: number; author: string; body: string; createdAt: string }>;
  activity: Array<{ actor: string; action: string; detail: string; at: string }>;
  transitions: TicketStatus[];
}

export interface TicketMeta {
  types: Array<{ id: TicketType; label: string; description: string; parents: TicketType[] }>;
  statuses: Array<{ id: TicketStatus; label: string; transitions: TicketStatus[] }>;
  priorities: TicketPriority[];
  linkTypes: TicketLinkType[];
  counts: Record<TicketStatus, number>;
}

export interface TicketSuggestion {
  title: string;
  impactedSystems: Array<{ name: string; detail: string; repository: string }>;
  impact: 'High' | 'Medium' | 'Low' | null;
  technology: string[];
  standards: Array<{ id: string; title: string; version: string }>;
  artifacts: TicketArtifact[];
  totalArtifacts: number;
  allArtifacts: TicketArtifact[];
}

export interface CreateTicketRequest {
  type: TicketType;
  title: string;
  description?: string;
  priority?: TicketPriority;
  assignee?: string | null;
  assigneeType?: 'user' | 'agent' | null;
  parentKey?: string | null;
  labels?: string[];
  artifacts?: TicketArtifact[];
  standards?: Array<{ id: string; version?: string }>;
  by?: string;
}


/** An AI agent that tickets can be assigned to. */
export interface Agent {
  id: string;
  name: string;
  description: string;
  ticketTypes: TicketType[];
  enabled: boolean;
  createdAt: string;
  /** The coding tool, for a coding agent; empty for AAE's own agents. */
  client?: CodingClient | '';
}

/** The tools a coding agent can be: each one has its own instruction file and MCP configuration. */
export type CodingClient = 'claude' | 'copilot' | 'antigravity' | 'other';

export interface CodingAgent extends Agent {
  client: CodingClient;
}

export interface CodingAgentList {
  agents: CodingAgent[];
  clients: CodingClient[];
}

/** The coding agents and whether a project supports each (all enabled ones until the project chooses). */
export interface ProjectCodingAgents {
  configured: boolean;
  agents: Array<CodingAgent & { supported: boolean }>;
}

/** Files to copy into a repository so a coding tool works with AAE on a project. */
export interface AgentSetup {
  client: CodingClient;
  agent: string;
  files: Array<{ path: string; description: string; content: string }>;
  notes: string[];
}

// ---- Model settings (admin) ----
export type ProviderId = 'anthropic' | 'gemini' | 'openai';

export interface ProviderSettings {
  id: ProviderId;
  label: string;
  configured: boolean;
  source: 'database' | 'environment' | null;
  /** Last characters of the key; the key itself is never returned. */
  keyHint: string | null;
  inferenceModel: string;
  defaultModel: string;
  models: string[];
  embeddingModels: string[];
  updatedAt: string | null;
  updatedBy: string | null;
}

export interface AgentModelMapping {
  role: string;
  label: string;
  description: string;
  provider: ProviderId | null;
  model: string | null;
  updatedAt: string | null;
}

export interface ModelSettings {
  providers: ProviderSettings[];
  default: { provider: ProviderId | null; model: string | null };
  assignments: AgentModelMapping[];
  embedding: {
    provider: 'local' | 'openai' | 'gemini';
    model: string;
    dim: number;
    active: { provider: string; model: string; dim: number };
    restartRequired: boolean;
    localModels: Array<{ model: string; dim: number }>;
    apiDims: number[];
  };
}

// ---- The local user ----
/** Areas a page may ask about (`useCan`); the one local user may do everything. */
export type AccessArea = 'tickets' | 'requirements' | 'repositories' | 'architecture';

export interface Me {
  user: User;
  platformAdmin: boolean;
  enforce: boolean;
  adminProjects: string[];
}

// ---- Repository analysis: classes by purpose <-> requirements ----
export type PurposeCategory = 'api' | 'service' | 'data-access' | 'model' | 'dto' | 'config' | 'ui-component' | 'security' | 'integration' | 'util' | 'exception' | 'type' | 'test' | 'other';

export interface ClassPurpose {
  name: string;
  path: string;
  repository: string;
  repositoryId: string;
  line: number | null;
  lang: string;
  category: PurposeCategory;
  /** One sentence: what the class is for. */
  summary: string;
  methods: string[];
  /** The LLM refined this description (optional, costs tokens). */
  refined: boolean;
}

/** A match with the cosine similarity and its relevance: standard deviations above the similarity to all candidates (null with too few candidates). */
export interface Matched {
  score: number;
  relevance: number | null;
}

export type ClassMatch = ClassPurpose & Matched;
export type RequirementMatch = Matched & { id: string; externalId: string | null; title: string; statement: string; priority: string | null };

export interface RelatedCode {
  requirement: { id: string; externalId: string | null; title: string; kind: 'requirement' };
  classes: ClassMatch[];
}

export interface ClassList {
  classes: ClassPurpose[];
  categories: Record<string, number>;
  categoryLabels: Record<PurposeCategory, string>;
}

export interface Traceability {
  minRelevance: number;
  minScore: number;
  requirements: Array<{ id: string; externalId: string | null; title: string; covered: boolean; bestScore: number; bestRelevance: number | null; classes: Array<ClassMatch & { match: boolean }> }>;
  summary: { requirements: number; covered: number; uncovered: string[]; classes: number; classesMatched: number; coverage: number };
}

// ---- Images attached to requirements ----
export interface RequirementAttachment {
  id: string;
  requirementId: string;
  requirementTitle: string;
  filename: string;
  contentType: string;
  size: number;
  width: number;
  height: number;
  caption: string;
  createdAt: string;
  createdBy: string;
  /** Always `own`: an image belongs to the requirement it is attached to. */
  scope: 'own';
  url: string;
}

export interface AttachmentRejected {
  filename: string;
  error: string;
  status: number;
}

