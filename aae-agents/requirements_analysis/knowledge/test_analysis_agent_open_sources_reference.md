# Test Analysis Agent Reference Guide (Open Sources Only)
## Practical Guidance for Test Case Generation, Impact Analysis, and Test Data Recommendation

**Purpose**: This document is prepared exclusively from freely available / open-source materials for use as RAG input to a Test Analysis Agent.  
It deliberately excludes copyrighted standards (ISO/IEC/IEEE 29119 series, IEEE 829, etc.) because their full text is not freely available for redistribution or chunking.

The agent can use this material when analyzing requirements + architecture/code inputs to:
- Generate structured, maintainable test cases
- Assess impact of requirement changes on existing tests
- Recommend new or updated test cases
- Suggest test data strategies, including CSV import from external sources

**Primary free source**:
- ISTQB® Certified Tester Foundation Level Syllabus v4.0.1 (freely downloadable)  
  Official page: https://istqb.org/certifications/certified-tester-foundation-level-ctfl-v4-0/  
  Direct-style link commonly used: https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf  
  Supporting: ISTQB Glossary (glossary.istqb.org)

**Other free / open references used**:
- Educational summaries of classic techniques (public teaching materials)
- Practitioner consensus on good test case characteristics
- Open GitHub collections of test design patterns (note licenses)
- Public guidance on synthetic / CSV-friendly test data

---

## 1. Core Free Source: ISTQB CTFL Syllabus v4.0.1 – Chapter 4 (Test Analysis and Design)

**Source PDF**: `ISTQB_CTFL_Syllabus_v4.0.1.pdf` (free)  
**Recommended chunking**: One chunk per major subsection (4.1–4.5 and their sub-sections).

### 4.1 Test Techniques Overview
Techniques support both test analysis (identifying what to test) and test design (how to test it).  
They help systematically create test conditions, coverage items, and test cases from a test basis (requirements, user stories, architecture models, etc.).

Classification:
- **Black-box** (specification-based): Independent of internal structure. Primary choice when only requirements/architecture are available.
- **White-box** (structure-based): Based on internal structure (code, models). Useful when code or detailed design is available.
- **Experience-based**: Relies on tester knowledge (error guessing, exploratory, checklists).
- **Collaboration-based**: Involves stakeholders (ATDD, acceptance criteria, collaborative user story writing).

**Agent rule**: Prefer black-box techniques first for requirement-driven work; add white-box or experience-based as supplements when code or domain knowledge is present.

### 4.2 Black-Box Techniques (Highest practical value for the agent)

#### 4.2.1 Equivalence Partitioning (EP)
- Divide input (or output) domains into partitions where the system is expected to behave the same way.
- Identify both valid and invalid partitions.
- Coverage: Test at least one representative value from each partition (Each Choice coverage when multiple independent parameters exist).
- Use when requirements describe ranges, sets of values, or categories.

**Agent application**: From a requirement statement, extract the domain, create partitions, and generate one test case per partition (valid + invalid).

#### 4.2.2 Boundary Value Analysis (BVA)
- Focus on the edges of ordered partitions (where defects are statistically more common).
- 2-value BVA: boundary + immediate neighbor.
- 3-value BVA: boundary + both neighbors.
- Always combine with EP.

**Agent application**: For any numeric or ordered range in a requirement, automatically suggest boundary test cases in addition to partition representatives.

#### 4.2.3 Decision Table Testing
- Model complex business rules as conditions and actions.
- Each column represents a feasible combination (rule).
- Generate test cases that exercise all feasible rules.

**Agent application**: When a requirement contains multiple conditions that interact, build a decision table and derive one test case per feasible rule. Flag contradictions or missing rules.

#### 4.2.4 State Transition Testing
- Model system behavior with states, events/transitions, and guards.
- Common coverage criteria: all states, all valid transitions (0-switch), or all transitions (including invalid).
- Test cases are sequences of events that exercise the chosen transitions.

**Agent application**: When requirements or architecture describe workflows, lifecycles, or status changes, recommend state-transition coverage and generate sequence-based test cases.

### 4.3 White-Box Techniques (when code is available)
- Statement testing / statement coverage
- Branch testing / branch coverage (preferred over statement coverage; 100 % branch implies 100 % statement)
- Value: Finds implementation-specific defects that black-box may miss.

**Agent application**: If repository analysis provides code, recommend complementary white-box checks and target branch coverage for critical paths.

### 4.4 Experience-Based Techniques
- Error guessing (predict likely defects from experience)
- Exploratory testing (design and execute simultaneously under a charter)
- Checklist-based testing

**Agent application**: Suggest these as supplements for high-risk areas or when formal techniques leave residual risk.

### 4.5 Collaboration-Based Approaches
- Collaborative user story writing
- Acceptance criteria (various formats, including Given-When-Then)
- Acceptance Test-Driven Development (ATDD) – derive test cases from acceptance criteria before implementation

**Agent application**: When inputs are user stories, extract acceptance criteria and generate test cases that cover positive, negative, and edge scenarios expressed in those criteria.

---

## 2. Characteristics of Good Test Cases (Practitioner Consensus – Freely Available Summaries)

Common recommendations synthesized from public practitioner discussions and educational materials:

- **Single purpose / atomic**: One test case verifies one clear behavior or condition.
- **Independent**: Does not rely on the execution order or side-effects of other test cases.
- **Includes both positive and negative paths**: Valid behavior and error/exception handling.
- **Boundary-aware**: Explicitly covers edges of domains.
- **Readable and maintainable**: Clear steps, precise expected results, easier to update than the code under test.
- **Traceable**: Linked to the requirement, user story, or architecture element it verifies.
- **Deterministic**: Produces the same result on every run given the same inputs and preconditions.
- **Self-checking**: Expected result is observable and unambiguous.

**Agent output rule**: Every generated test case should satisfy the above properties. When a requirement changes, re-evaluate linked test cases against these properties.

---

## 3. Practical Test Case Structure (Agent Output Template)

Recommended fields for every test case the agent produces (derived from common free practice, aligned with ISTQB concepts):

- Unique ID
- Title / Objective (clear, single behavior)
- Related requirement / user story / architecture element (traceability)
- Priority / Risk level
- Preconditions
- Test data / Inputs (exact values preferred)
- Steps (if procedural)
- Expected results (observable, specific)
- Postconditions / cleanup notes (optional)
- Technique(s) used (EP, BVA, Decision Table, etc.)
- Coverage item(s) addressed

When requirements change, the agent should list:
1. Impacted existing test cases (update / retire / no change) with rationale
2. New test cases required
3. Updated traceability links

---

## 4. Test Data Recommendation Guidance (Open Sources)

**Agent responsibilities for test data**:
- Derive required data from the chosen technique (partition representatives, boundary values, decision-table combinations, state sequences).
- Distinguish valid vs invalid data.
- Prefer CSV as the interchange format for import into the test suite or test data management tools.

**Suggested CSV schema**:
```csv
data_set_id,coverage_item,technique,valid_invalid,input_field_1,input_field_2,...,expected_outcome,source,notes
```

**Generation / sourcing options the agent may recommend** (all freely available approaches):
- Rule-based synthetic generation from equivalence partitions and boundaries
- Pairwise / combinatorial generation for multi-parameter conditions
- Open-source libraries commonly used for realistic fake data (Faker in Python/JavaScript, etc.) – generate then export to CSV
- User-supplied seed CSV that the agent expands according to technique rules
- Anonymized extracts from non-production sources when realistic distributions are needed

**Practical rules**:
- Always include both valid and invalid data sets.
- For ordered domains, explicitly list boundary values.
- Make data reusable and parameterizable rather than hard-coded.
- Document the generation method and any seed used for reproducibility.

---

## 5. Additional Free / Open Resources for Further Chunking

| Resource | Type | Relevance | Notes |
|----------|------|-----------|-------|
| ISTQB CTFL Syllabus v4.0.1 | Free PDF | Primary | Chapter 4 + Glossary terms |
| ISTQB Glossary (glossary.istqb.org) | Free online | Terminology consistency | Use for precise definitions of coverage, test condition, etc. |
| Public educational pages on EP & BVA | Free web | Technique details | e.g., teaching sites that explain partitions and boundaries with examples |
| Open GitHub collections of test design patterns | Free (check license) | Patterns & checklists | Example: Awesome-Test-Case-Design (CC BY-NC 4.0) – techniques, MAE pattern, risk thinking |
| Practitioner blogs summarizing good test case traits | Free web | Quality characteristics | Atomicity, independence, positive/negative coverage |

**Chunking recommendation**:
- One chunk per ISTQB subsection (4.2.1, 4.2.2, …).
- Separate chunks for “good test case characteristics” and “test data CSV guidance”.
- Enrich with metadata: `source`, `section`, `technique`, `use_case` (generation / impact_analysis / test_data).

---

## Agent Behavior Summary

When given requirements (new or updated) + optional architecture/code:

1. Identify the test basis and extract test conditions.
2. Select appropriate techniques (start with black-box from ISTQB Chapter 4).
3. Generate test cases following the structure and quality characteristics above.
4. Maintain / update traceability.
5. Produce an impact analysis for any changed requirements.
6. Recommend concrete test data (including CSV schema and sample generation approach).

All guidance in this document is drawn from freely available sources so it can be safely chunked and stored in a vector database without copyright concerns.

---

*Prepared for Test Analysis Agent. Content is original synthesis and paraphrasing of freely available materials. Always verify against the official free ISTQB syllabus for the most authoritative wording on techniques.*
