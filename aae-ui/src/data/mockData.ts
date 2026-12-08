/**
" * Remaining fixtures: the signed-in user and legacy `REQ-xxxx` architecture specs.
 * Projects and requirements now come from aae-api.
 */
import type { RequirementDetail, User } from '@/types';

export const users: User[] = [
  { id: 'u-alex', name: 'Alex Johnson', email: 'alex.johnson@acme.com', role: 'Platform Admin' },
  { id: 'u-morgan', name: 'Alex Morgan', email: 'alex.morgan@acme.com', role: 'Standards Lead' },
  { id: 'u-amit', name: 'Amit Kumar', email: 'amit.kumar@acme.com', role: 'Solution Architect' },
  { id: 'u-jamie', name: 'Jamie Lin', email: 'jamie.lin@acme.com', role: 'Engineer' },
];

export const requirementDetails: Record<string, RequirementDetail> = {
  'REQ-0012': {
    id: 'REQ-0012',
    title: 'User Authentication',
    status: 'Approved',
    statement:
      'The system shall authenticate users via secure username and password credentials. Upon successful authentication, a time-bound JWT access token and refresh token shall be issued. The system shall enforce multi-factor authentication (MFA) for privileged users and support account lockout after consecutive failed attempts.',
    priority: 'High',
    source: 'Stakeholder Requirements Workshop',
    owner: 'Product Security Team',
    updatedAt: '2024-05-20T10:30:00',
    architect: {
      decisions:
        'We will use Auth0 as the identity provider with JWT RS256 signing. MFA will be enforced via Auth0 Guardian for users with roles in [ADMIN, FINANCE]. Account lockout threshold set to 5 attempts with 15-minute lock duration.',
      constraints: 'Must comply with PCI DSS 4.0 (req. 8.3.1) and ISO 27001 A.9.4.2. Authentication flow must complete in < 2 seconds (p95).',
      rationale:
        'Trade-off: Chose Auth0 over custom IAM to accelerate delivery and reduce operational overhead. Risk accepted: Dependency on third-party identity service with defined SLA and fallback plan.',
    },
    diagrams: [
      { id: 'd1', title: 'Component Diagram — Authentication Service', description: 'High-level component view showing auth service, identity provider, and session store.', kind: 'component' },
      { id: 'd2', title: 'Sequence Diagram — User Login Flow', description: 'End-to-end login and token issuance sequence including MFA challenge.', kind: 'sequence' },
      { id: 'd3', title: 'Deployment Topology — Authentication', description: 'Deployment view showing authentication components across zones and data centers.', kind: 'deployment' },
    ],
    checklist: [
      { label: 'Requirement statement is clear and unambiguous', state: 'done' },
      { label: 'Acceptance criteria are defined and testable', state: 'done' },
      { label: 'Quality attributes (perf, sec, reliab) considered', state: 'done' },
      { label: 'Architect inputs are complete', state: 'done' },
      { label: 'Linked to architecture decisions/diagrams', state: 'done' },
      { label: 'Quality evaluation is current', state: 'pending' },
      { label: 'Traced to stakeholder/source', state: 'warning' },
    ],
    quality: [
      { label: 'Completeness', value: 92, note: '8 open gaps' },
      { label: 'Consistency', value: 88, note: '3 conflicts' },
      { label: 'Ambiguity', value: 5, note: '2 ambiguous terms', invert: true },
      { label: 'Testability', value: 90, note: 'Verified by 12 test cases' },
    ],
    lastEvaluatedAt: '2024-05-20T10:45:00',
  },
};
