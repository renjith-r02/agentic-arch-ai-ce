# Requirements-analysis knowledge base

Business-analysis reference material used by the requirements-analysis agent (impact, effort, prioritisation, quality checks, decomposition). It is the content of the Qdrant collection `ra_knowledge`: every chunk extracted from the reference documents below, with its metadata.

`aae ingest` loads this file. It is the source of the knowledge base (the original PDFs are not distributed): edit the text of a chunk here and run `aae ingest --recreate`.

Do not edit the `<!-- chunk ... -->` / `<!-- document ... -->` marker lines: they carry the chunk ids and the retrieval metadata (operation, priority, page range, parent links).

## Source documents

| # | Source id | Document | Original file | Chunks |
|---|---|---|---|---|
| 1 | `impact_effort_matrix` | Effort-Impact Matrix (SCV Quality Improvement Toolkit, Tool 22) | [1. Effort Impact Matrix.pdf](<1. Effort Impact Matrix.pdf>) | 2 |
| 2 | `babok_v2` | A Guide to the Business Analysis Body of Knowledge (BABOK Guide) v2.0 | [2. Business Analysis Body of Knowledgev2.0.pdf](<2. Business Analysis Body of Knowledgev2.0.pdf>) | 30 |
| 3 | `ibm_get_it_right` | Get It Right the First Time: Writing Better Requirements (IBM) | [3. Get It Right IBM.pdf](<3. Get It Right IBM.pdf>) | 32 |
| 4 | `iiba_core_standard` | IIBA Business Analysis Standard | [4. International Institute of Business Analysis Standards.pdf](<4. International Institute of Business Analysis Standards.pdf>) | 8 |
| 5 | `moscow` | What is MoSCoW Prioritization? (Agile Business Consortium) | [5. MosCow_Prioritization.pdf](<5. MosCow_Prioritization.pdf>) | 11 |
| 6 | `wiegers_prioritization` | First Things First: Prioritizing Requirements (Karl E. Wiegers) | [6. Prioritizing Requirements.pdf](<6. Prioritizing Requirements.pdf>) | 4 |

---

<!-- document {"source": "impact_effort_matrix", "file": "1. Effort Impact Matrix.pdf"} -->
## Effort-Impact Matrix (SCV Quality Improvement Toolkit, Tool 22)

Source: `impact_effort_matrix`, original file: `docs/requirement-analysis/1. Effort Impact Matrix.pdf`

<!-- chunk {"chunk_id": "impact_effort_matrix::effort-impact-matrix-overview-and-how-to-create-::01", "source": "impact_effort_matrix", "section_title": "Effort-Impact Matrix: overview and how to create and use it", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "Effort-Impact Matrix (2x2)", "operation": ["impact_scoring", "effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:1", "parent_section": null, "decomposition_level": "high_level", "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": true, "token_count": 458}} -->
### Effort-Impact Matrix: overview and how to create and use it

*pages 1 | technique: Effort-Impact Matrix (2x2) | operations: impact_scoring, effort_estimation, prioritization | priority: high*

Plan Do Study Act MODEL FOR IMPROVEMENT What are we trying to accomplish?

How will we know a change is an improvement?

What change can we make that will result in improvement?

In any improvement project there may be many different change ideas that could help you achieve your aim.

Prioritisation matrixes are a structured visual tool designed to help you and your project team decide which change ideas to test first.

The Impact Effort Matrix is a structured visual tool to help focus your activity and energy and prioritise your change ideas. It’s best to complete this with your team to help build buy-in and communicate to stakeholders why you have chosen to test certain ideas before others.

Overview How to create and use a prioritisation matrix An Impact Effort matrix is created as part of a structured brainstorm once your team has generated their improvement ideas.

1. Draw a large 2x2 matrix on a whiteboard or a piece of flipchart paper (or use below template).

2. Label your axes.

– Vertical axis: Impact.

– Horizontal axis: Effort

3. Write all your improvement ideas from your brainstorming onto a post-it-note..

4. As a team, for each idea each idea, determine the level (high/medium/ low) of impact the change will have and effort it will take to implement (high/medium/low).

To determine the impact the change will have, consider:

– Evidence: is there global or local evidence this change makes a difference?

– Contribution: how much does this change contribute to our overall aim?

To determine the effort it will take to implement the change, consider:

– Speed: how quickly can we do this?

– Resources/Cost: how many resources does it take to implement?

– Acceptability: is this change likely to be adopted by the users of the system

5. Place each post-it-note in the most appropriate quadrant.

<!-- chunk {"chunk_id": "impact_effort_matrix::making-decisions-based-on-the-effort-impact-matr::01", "source": "impact_effort_matrix", "section_title": "Making decisions based on the Effort-Impact Matrix (quadrants)", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "Effort-Impact Matrix (2x2)", "operation": ["impact_scoring", "effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:2-3", "parent_section": null, "decomposition_level": "high_level", "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": true, "token_count": 298}} -->
### Making decisions based on the Effort-Impact Matrix (quadrants)

*pages 2-3 | technique: Effort-Impact Matrix (2x2) | operations: impact_scoring, effort_estimation, prioritization | priority: high*

Making decisions based on Effort – Impact Matrix Quick wins (High Impact, Low Effort): These tasks are usually prioritized first as they provide significant benefits with minimal effort.

Major projects (High Impact, High Effort): These tasks are important but require substantial effort. They are typically pursued next.

Fill-Ins (Low Impact, Low Effort): These tasks are not very impactful but can be done when there is extra capacity or as fillers between major tasks.

Hard slogs (Low Impact, High Effort): These tasks provide minimal benefit and require a lot of effort. They are often deprioritized or reconsidered.

A person’s perspective of impact or effort may be different to others and influenced by their ‘place’ in the system. When using prioritisation tools such as this matrix, the conversation and collaboration that occurs in order to reach consensus is a vital part of this process.

2x2 template: vertical axis IMPACT (Low to High), horizontal axis EFFORT (Low to High). Top-left Quick Wins (High Impact / Low Effort); top-right Major Projects (High Impact / High Effort); bottom-left Fill-Ins (Low Impact / Low Effort); bottom-right Hard Slogs (Low Impact / High Effort).

---

<!-- document {"source": "babok_v2", "file": "2. Business Analysis Body of Knowledgev2.0.pdf"} -->
## A Guide to the Business Analysis Body of Knowledge (BABOK Guide) v2.0

Source: `babok_v2`, original file: `docs/requirement-analysis/2. Business Analysis Body of Knowledgev2.0.pdf`

<!-- chunk {"chunk_id": "babok_v2::6-1-prioritize-requirements::parent", "source": "babok_v2", "section_title": "6.1 Prioritize Requirements", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Prioritize Requirements (6.1)", "operation": ["impact_scoring", "effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:105-109", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": true, "intact": false, "token_count": 314}} -->
### 6.1 Prioritize Requirements

*pages 105-109 | technique: Prioritize Requirements (6.1) | operations: impact_scoring, effort_estimation, prioritization | priority: high | parent overview*

6.1 Prioritize Requirements

Prioritization of requirements ensures that analysis and implementation efforts focus on the most critical requirements.

6.1 Prioritize Requirements: Description

Requirement prioritization is a decision process used to determine the relative importance of requirements. The importance of requirements may be based on their relative value, risk, difficulty of implementation, or on other criteria.

These priorities are used to determine which requirements should be targets for further analysis and to determine which requirements should be implemented first.

6.1 Prioritize Requirements: Input

Business Case: The business case states the key goals and measures of success for a project or organization, and priorities should be aligned with those goals and objectives.

Business Need: Serves as an alternative to the business case if no business case has been defined.

Requirements: Any requirement may be prioritized, at any point in its lifecycle. Requirements prioritization requires that requirements have been stated by stakeholders; however, the requirements may not have been fully analyzed or in their final form.

Requirements Management Plan: Defines the process that will be used to prioritize requirements.

<!-- chunk {"chunk_id": "babok_v2::6-2-organize-requirements::parent", "source": "babok_v2", "section_title": "6.2 Organize Requirements", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Organize Requirements (6.2)", "operation": ["modularization", "module_breakdown", "functional_decomposition", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:109-113", "parent_section": null, "decomposition_level": "high_level", "supports_token_effort": true, "parent_id": null, "is_parent": true, "intact": false, "token_count": 315}} -->
### 6.2 Organize Requirements

*pages 109-113 | technique: Organize Requirements (6.2) | operations: modularization, module_breakdown, functional_decomposition, work_breakdown_structure | priority: high | parent overview*

6.2 Organize Requirements

The purpose of organizing requirements is to create a set of views of the requirements for the new business solution that are comprehensive, complete, consistent, and understood from all stakeholder perspectives.

6.2 Organize Requirements: Description

There are two key objectives when organizing requirements.

• Understand which models are appropriate for the business domain and solution scope.

• Identify model interrelationships and dependencies. Requirements alone are not complex; it is the relationships and interdependencies among requirements that adds the element of complexity. Therefore, the organized requirements must also clearly depict the inherent relationships between requirements.

6.2 Organize Requirements: Input

Organizational Process Assets: Describe the structures and types of requirements information that stakeholders expect.

Requirements [Stated]: Requirements are stated in various forms as an output from elicitation activities. Stated requirements are the expressed desires of stakeholders, which must be analyzed to ensure that they reflect a genuine need.

Solution Scope: The selected requirements models must be sufficient to fully describe the solution scope from all needed perspectives.

<!-- chunk {"chunk_id": "babok_v2::6-3-specify-and-model-requirements::parent", "source": "babok_v2", "section_title": "6.3 Specify and Model Requirements", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Specify and Model Requirements (6.3)", "operation": ["quality_check", "module_breakdown", "subtask_decomposition", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:113-117", "parent_section": null, "decomposition_level": "high_level", "supports_token_effort": false, "parent_id": null, "is_parent": true, "intact": false, "token_count": 283}} -->
### 6.3 Specify and Model Requirements

*pages 113-117 | technique: Specify and Model Requirements (6.3) | operations: quality_check, module_breakdown, subtask_decomposition, coding_agent_handoff | priority: high | parent overview*

6.3 Specify and Model Requirements

To analyze expressed stakeholder desires and/or the current state of the organization using a combination of textual statements, matrices, diagrams and formal models.

6.3 Specify and Model Requirements: Description

Specifications and models are created to analyze the functioning of an organization and provide insight into opportunities for improvement. They also support a number of other objectives, including development and implementation of solutions, facilitating communication among stakeholders, supporting training activities and knowledge management, and ensuring compliance with contracts and regulations.

The specifics of this task are highly dependent on the techniques used for specifying and modeling requirements.

6.3 Specify and Model Requirements: Input

Requirements [Stated]: Specification or modeling of requirements is performed to structure and improve our understanding of needs as expressed by stakeholders.

Requirements Structure: Defines how the requirement fits into the general requirements and which other sets of requirements may include related information.

<!-- chunk {"chunk_id": "babok_v2::6-4-define-assumptions-and-constraints::parent", "source": "babok_v2", "section_title": "6.4 Define Assumptions and Constraints", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Define Assumptions and Constraints (6.4)", "operation": ["quality_check", "coding_agent_handoff"], "priority_for_agent": "medium", "page_range": "pdf:117-120", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": true, "intact": false, "token_count": 290}} -->
### 6.4 Define Assumptions and Constraints

*pages 117-120 | technique: Define Assumptions and Constraints (6.4) | operations: quality_check, coding_agent_handoff | priority: medium | parent overview*

6.4 Define Assumptions and Constraints

Identify factors other than requirements that may affect which solutions are viable.

6.4 Define Assumptions and Constraints: Description

Assumptions are factors that are believed to be true, but have not been confirmed. Assumptions may affect all aspects of the project and pose a certain degree of risk if they do not prove to be true. The business analyst identifies and documents assumptions, attempts to confirm the accuracy of the assumptions, and identifies and manages risks related to the ability of a solution to meet the business need.

Constraints are defined as restrictions or limitations on possible solutions. The business analyst is responsible for documenting any restrictions or limitations to the solution design, construction, testing, validation and deployment. Solution constraints describe aspects of the current state, or planned future state that may not be changed. They are not requirements, since they are not implemented in any form by the project team. Constraints are provided to the project team to inform them that options they would normally be allowed to consider are not available.

<!-- chunk {"chunk_id": "babok_v2::6-5-verify-requirements::parent", "source": "babok_v2", "section_title": "6.5 Verify Requirements", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Verify Requirements (6.5)", "operation": ["quality_check", "subtask_decomposition"], "priority_for_agent": "medium", "page_range": "pdf:120-123", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": true, "intact": false, "token_count": 298}} -->
### 6.5 Verify Requirements

*pages 120-123 | technique: Verify Requirements (6.5) | operations: quality_check, subtask_decomposition | priority: medium | parent overview*

6.5 Verify Requirements

Requirements verification ensures that requirements specifications and models meet the necessary standard of quality to allow them to be used effectively to guide further work.

6.5 Verify Requirements: Description

Verifying requirements ensures that the requirements have been defined correctly; that is, that they are of acceptable quality. Requirements that do not meet quality standards are defective and must be revised. Requirements verification constitutes a final check by the business analyst and key stakeholders to determine that the requirements are:

• ready for formal review and validation by the customers and users, and

• provide all the information needed for further work based on the requirements to be performed.

6.5 Verify Requirements: Input

Requirements [Any Except Stated]: Any requirement may be verified (including business, stakeholder, solution, and transition requirements). Verification is a quality check performed following analysis of a requirement.

Requirements [Any Except Stated]

6.5 Verify Requirements

6.5

Requirements [Veriﬁed]

Tasks Using This Output

Requirements Mgt. 6.6 and Communication Validate Requirements +

<!-- chunk {"chunk_id": "babok_v2::6-6-validate-requirements::parent", "source": "babok_v2", "section_title": "6.6 Validate Requirements", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Validate Requirements (6.6)", "operation": ["impact_scoring", "quality_check"], "priority_for_agent": "medium", "page_range": "pdf:123-126", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": true, "intact": false, "token_count": 316}} -->
### 6.6 Validate Requirements

*pages 123-126 | technique: Validate Requirements (6.6) | operations: impact_scoring, quality_check | priority: medium | parent overview*

6.6 Validate Requirements

The purpose of requirements validation is to ensure that all requirements support the delivery of value to the business, fulfill its goals and objectives, and meet a stakeholder need.

6.6 Validate Requirements: Description

Requirements validation is an ongoing process to ensure that stakeholder, solution, and transition requirements align to the business requirements.

Assessing what the outcome will be for the stakeholder when their need is satisfied can be helpful when validating requirements. Implementation of the requirements as a whole must be sufficient to achieve that desired future state for customers and users. In many cases, stakeholders will have different, conflicting needs and expectations that may be exposed through the validation process and will need to be reconciled. See Manage Solution Scope and Requirements (4.1).

6.6 Validate Requirements: Input

Business Case: The business case describes the overall business objectives and measurements that the solution is expected to deliver. To be valid, a requirement must contribute directly or indirectly to the business case. Other business requirements, including the business need, required capabilities, and solution scope may also be used for validation.

<!-- chunk {"chunk_id": "babok_v2::6-1-1-6-1-prioritize-requirements-purpose-6-1-pr::01", "source": "babok_v2", "section_title": "6.1 Prioritize Requirements: Purpose / 6.1 Prioritize Requirements: Description / 6.1 Prioritize Requirements: Input", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Prioritize Requirements (6.1)", "operation": ["impact_scoring", "effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:105-107", "parent_section": "6.1 Prioritize Requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "babok_v2::6-1-prioritize-requirements::parent", "is_parent": false, "intact": false, "token_count": 359}} -->
### 6.1 Prioritize Requirements: Purpose / 6.1 Prioritize Requirements: Description / 6.1 Prioritize Requirements: Input

*pages 105-107 | technique: Prioritize Requirements (6.1) | operations: impact_scoring, effort_estimation, prioritization | priority: high*

Prioritization of requirements ensures that analysis and implementation efforts focus on the most critical requirements.

6.1 Prioritize Requirements: Description

Requirement prioritization is a decision process used to determine the relative importance of requirements. The importance of requirements may be based on their relative value, risk, difficulty of implementation, or on other criteria.

These priorities are used to determine which requirements should be targets for further analysis and to determine which requirements should be implemented first.

6.1 Prioritize Requirements: Input

Business Case: The business case states the key goals and measures of success for a project or organization, and priorities should be aligned with those goals and objectives.

Business Need: Serves as an alternative to the business case if no business case has been defined.

Requirements: Any requirement may be prioritized, at any point in its lifecycle. Requirements prioritization requires that requirements have been stated by stakeholders; however, the requirements may not have been fully analyzed or in their final form.

Requirements Management Plan: Defines the process that will be used to prioritize requirements.

Stakeholder List, Roles, and Responsibilities: The list of stakeholders, annotated with their levels of authority and influence, is used to determine which stakeholders need to participate in prioritization.

<!-- chunk {"chunk_id": "babok_v2::6-1-4-6-1-prioritize-requirements-elements::01", "source": "babok_v2", "section_title": "6.1 Prioritize Requirements: Elements", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Prioritize Requirements (6.1)", "operation": ["impact_scoring", "effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:107", "parent_section": "6.1 Prioritize Requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "babok_v2::6-1-prioritize-requirements::parent", "is_parent": false, "intact": false, "token_count": 637}} -->
### 6.1 Prioritize Requirements: Elements

*pages 107 | technique: Prioritize Requirements (6.1) | operations: impact_scoring, effort_estimation, prioritization | priority: high*

.1 Basis for Prioritization Requirements may be prioritized using a number of different criteria, including:

Business Value: This approach prioritizes requirements based on cost-benefit analysis of their relative value to the organization. The most valuable requirements will be targeted for development first. This approach is common when enhancing an existing solution that already meets specified minimal requirements, or when delivering the solution incrementally.

Business or Technical Risk: This approach selects requirements that present the highest risk of project failure. Those requirements are investigated and implemented first to ensure that if the project fails it does so after as little expenditure as possible.

Implementation Difficulty: This approach selects requirements that are easiest to implement. This approach is often selected during a pilot of a new development process or tools or when rolling out a packaged solution, as it allows the project team to gain familiarity with those things while working on lower-risk requirements.

Likelihood of Success: This approach focuses on the requirements that are likely to produce quick and relatively certain successes. It is common when a project is controversial and early signs of progress are needed to gain support for the initiative.

Regulatory or Policy Compliance: This approach prioritizes requirements that must be implemented in order to meet regulatory or policy demands imposed on the organization, which may take precedence over other stakeholder interests.

Relationship to Other Requirements: A requirement may not be high value in and of itself, but may support other high-priority requirements and as such may be a candidate for early implementation.

Stakeholder Agreement: This approach requires the stakeholders to reach a consensus on which requirements are most useful or valuable. It is often used in combination with one or more of the other approaches described above.

Urgency: This approach prioritizes requirements based on time sensitivity.

.2 Challenges Challenges in facilitating a requirements prioritization session include:

Non-negotiable Demands: Stakeholders attempt to avoid difficult choices, fail to recognize the necessity for making tradeoffs, or desire to rank all requirements as high priority.

Unrealistic Tradeoffs: The solution development team may intentionally or unintentionally try to influence the result of the prioritization process by overestimating the difficulty or complexity of implementing certain requirements.

<!-- chunk {"chunk_id": "babok_v2::6-1-5-6-1-prioritize-requirements-techniques::01", "source": "babok_v2", "section_title": "6.1 Prioritize Requirements: Techniques", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Prioritize Requirements (6.1)", "operation": ["impact_scoring", "effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:108-109", "parent_section": "6.1 Prioritize Requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "babok_v2::6-1-prioritize-requirements::parent", "is_parent": false, "intact": false, "token_count": 648}} -->
### 6.1 Prioritize Requirements: Techniques

*pages 108-109 | technique: Prioritize Requirements (6.1) | operations: impact_scoring, effort_estimation, prioritization | priority: high*

.1 General Techniques Decision Analysis (9.8): Decision analysis may be used to identify high-value requirements.

Risk Analysis (9.24): Requirements that are considered risky may need to be investigated or implemented first, so that if risks cause the project to fail, the organization has invested as little as possible at that point.

.2 MoSCoW Analysis MoSCoW analysis divides requirements into four categories: Must, Should, Could, and Won’t. Category descriptions are as follows:

Must: Describes a requirement that must be satisfied in the final solution for the solution to be considered a success.

Should: Represents a high-priority item that should be included in the solution if it is possible. This is often a critical requirement but one which can be satisfied in other ways if strictly necessary.

Could: Describes a requirement which is considered desirable but not necessary. This will be included if time and resources permit.

Won’t: Represents a requirement that stakeholders have agreed will not be implemented in a given release, but may be considered for the future.

.3 Timeboxing/Budgeting Timeboxing or budgeting prioritizes requirements for investigation and implementation based on allocation of a fixed resource. It is used when the solution approach has been determined. Timeboxing prioritizes requirements based on the amount of work that the project team is capable of delivering in a set period of time. By contrast, budgeting is used when the project team has been allocated a fixed amount of money. The approach is most often used when a fixed deadline must be met or for solutions that are enhanced on a regular and frequent basis. There are a number of approaches that can be taken to determine which requirements can be included in a timeboxed iteration:

• All In: Begin with all the eligible requirements with assigned Duration or Cost. Remove the requirements in order to meet the calendar dates or budget limit.

• All Out: Begin with adding the requirement(s) with assigned duration or cost to the calendar or budget. Stop when the calendar dates are met or budget limit is reached.

• Selective: Begin by identifying high priority requirements added to the calendar or budget. Add or remove requirements in order to meet the calendar date or budget limit.

.4 Voting Voting methods allocate a fixed amount of resources (votes, play money, or other tokens) to each participant for them to distribute among proposed features or requirements.

The requirements that receive the most resources are the ones that will be investigated or developed first.

<!-- chunk {"chunk_id": "babok_v2::6-1-6-6-1-prioritize-requirements-stakeholders-6::01", "source": "babok_v2", "section_title": "6.1 Prioritize Requirements: Stakeholders / 6.1 Prioritize Requirements: Output", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Prioritize Requirements (6.1)", "operation": ["impact_scoring", "effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:109", "parent_section": "6.1 Prioritize Requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "babok_v2::6-1-prioritize-requirements::parent", "is_parent": false, "intact": false, "token_count": 261}} -->
### 6.1 Prioritize Requirements: Stakeholders / 6.1 Prioritize Requirements: Output

*pages 109 | technique: Prioritize Requirements (6.1) | operations: impact_scoring, effort_estimation, prioritization | priority: high*

Domain SME: Domain subject matter experts may be invited to participate in the prioritization of requirements, to assess the relative business need, and to negotiate their importance.

Implementation SME: Implementation subject matter experts may be asked to evaluate the relative complexity or risk associated with the implementation of certain requirements.

Project Manager: The project manager is responsible for the implementation of the solution and will use the priority of requirements as an input into the project plan.

Sponsor: Since sponsors are ultimately accountable for the business solution and major project decisions, they need to be invited to participate in the discussion.

6.1 Prioritize Requirements: Output

Requirements [Prioritized]: A prioritized requirement has an attribute that describes its relative importance to stakeholders and the organization. At the completion of this task, each requirement should have an assigned priority. The priorities may apply to a requirement or to a group or related requirements.

<!-- chunk {"chunk_id": "babok_v2::6-2-1-6-2-organize-requirements-purpose-6-2-orga::01", "source": "babok_v2", "section_title": "6.2 Organize Requirements: Purpose / 6.2 Organize Requirements: Description / 6.2 Organize Requirements: Input", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Organize Requirements (6.2)", "operation": ["modularization", "module_breakdown", "functional_decomposition", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:109-110", "parent_section": "6.2 Organize Requirements", "decomposition_level": "module", "supports_token_effort": true, "parent_id": "babok_v2::6-2-organize-requirements::parent", "is_parent": false, "intact": false, "token_count": 308}} -->
### 6.2 Organize Requirements: Purpose / 6.2 Organize Requirements: Description / 6.2 Organize Requirements: Input

*pages 109-110 | technique: Organize Requirements (6.2) | operations: modularization, module_breakdown, functional_decomposition, work_breakdown_structure | priority: high*

The purpose of organizing requirements is to create a set of views of the requirements for the new business solution that are comprehensive, complete, consistent, and understood from all stakeholder perspectives.

6.2 Organize Requirements: Description

There are two key objectives when organizing requirements.

• Understand which models are appropriate for the business domain and solution scope.

• Identify model interrelationships and dependencies. Requirements alone are not complex; it is the relationships and interdependencies among requirements that adds the element of complexity. Therefore, the organized requirements must also clearly depict the inherent relationships between requirements.

6.2 Organize Requirements: Input

Organizational Process Assets: Describe the structures and types of requirements information that stakeholders expect.

Requirements [Stated]: Requirements are stated in various forms as an output from elicitation activities. Stated requirements are the expressed desires of stakeholders, which must be analyzed to ensure that they reflect a genuine need.

Solution Scope: The selected requirements models must be sufficient to fully describe the solution scope from all needed perspectives.

<!-- chunk {"chunk_id": "babok_v2::6-2-4-6-2-organize-requirements-elements::01", "source": "babok_v2", "section_title": "6.2 Organize Requirements: Elements (part 1/2)", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Organize Requirements (6.2)", "operation": ["modularization", "module_breakdown", "functional_decomposition", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:110-112", "parent_section": "6.2 Organize Requirements", "decomposition_level": "module", "supports_token_effort": false, "parent_id": "babok_v2::6-2-organize-requirements::parent", "is_parent": false, "intact": false, "token_count": 884}} -->
### 6.2 Organize Requirements: Elements (part 1/2)

*pages 110-112 | technique: Organize Requirements (6.2) | operations: modularization, module_breakdown, functional_decomposition, work_breakdown_structure | priority: high*

The following guidelines will assist in promoting consistency, repeatability and a high level of quality:

• Follow organizational standards that describe the types of requirements that will be used consistently on projects. If no standard exists, the business analyst must select an appropriate set of techniques.

• Use simple, consistent definitions for each of the types of requirements described in natural language, and using the business terminology that is prevalent in the enterprise.

• Document dependencies and interrelationships among requirements.

• Produce a consistent set of models and templates to document the requirements, as described in Specify and Model Requirements (6.3).

The various levels of abstraction and models used are not mutually exclusive. It will usually be beneficial to create multiple models of and perspectives on the requirements in order to ensure understanding, although any given requirement should only appear in one model in order to avoid confusion or contradictions.

.1 Levels of Abstraction Requirements can be articulated on a number of different levels of abstraction. Requirements are frequently described as needing to say what needs to be done, not how to do it. This formulation can be problematic, as whether something is a “what” or a “how” depends on the perspective of the audience. For instance, a decision to implement a business process management engine can be what we are doing (from the perspective of the project team) and how we are improving our process agility (from the perspective of the enterprise architecture group). When practicing business analysis, we can distinguish between what and how by understanding that our perspective on the difference between those terms needs to be aligned with the perspective of our business stakeholders.

There are a number of formal structures for levels of abstraction, including those outlined in enterprise architecture frameworks. Alternatively, the business analyst may informally designate a set of requirements as “high” or “low” level based on the level of detail included. While requirements often become less abstract as the business analyst defines business requirements, stakeholder requirements, and solution requirements, this is not mandatory—any category of requirement can be expressed at whatever level of abstraction is appropriate for the audience. Methodologies may also determine the level of abstraction used when defining requirements.

.2 Model Selection The business analyst must determine which types of models will be required to describe the solution scope and meet the informational needs of stakeholders. These needs may vary over time.

Models abstract and simplify reality. No model can be a complete description of reality; the objective of developing a model is to simplify reality in a way that is useful. Each model represents a different view into the reality of the business domain. It is usually necessary to develop multiple models using different modeling techniques to completely analyze and document requirements.

Models do not have any inherent hierarchy—effective analysis can potentially start with any aspect of the model and reach out to encompass the others. For example, use case analysis can start with goals or events and capture process and relevant rules. Business Process Management starts by identifying processes and then derive roles, events and rules from the processes.

There are a number of general modeling concepts that are relevant to business analysis:

<!-- chunk {"chunk_id": "babok_v2::6-2-4-6-2-organize-requirements-elements::02", "source": "babok_v2", "section_title": "6.2 Organize Requirements: Elements (part 2/2)", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Organize Requirements (6.2)", "operation": ["modularization", "module_breakdown", "functional_decomposition", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:110-112", "parent_section": "6.2 Organize Requirements", "decomposition_level": "module", "supports_token_effort": false, "parent_id": "babok_v2::6-2-organize-requirements::parent", "is_parent": false, "intact": false, "token_count": 776}} -->
### 6.2 Organize Requirements: Elements (part 2/2)

*pages 110-112 | technique: Organize Requirements (6.2) | operations: modularization, module_breakdown, functional_decomposition, work_breakdown_structure | priority: high*

Models do not have any inherent hierarchy—effective analysis can potentially start with any aspect of the model and reach out to encompass the others. For example, use case analysis can start with goals or events and capture process and relevant rules. Business Process Management starts by identifying processes and then derive roles, events and rules from the processes.

There are a number of general modeling concepts that are relevant to business analysis:

User Classes, Profiles, or Roles. These models categorize and describe the people who directly interact with a solution. Each role groups together people with similar needs, expectations, and goals. Each role is likely to correspond to a stakeholder and should be investigated as a source of requirements. These are usually identified by performing Conduct Stakeholder Analysis (2.2) and are used in a number of analysis models, particularly in organization models (9.19), process models (9.21), and use cases (9.26).

Concepts and Relationships. Concepts usually correspond to something in the real world; a place, a person, a thing, an organization. They define the objects, entities or facts that are relevant to the business domain and what relationships they have with other concepts. Data models (9.7) expand on this to also describe the attributes associated with a concept.

Events. A request to a business system or organization to do something, such as a customer placing an order, or a manager requesting a report, can be described as an event. The organization must respond to an event, and in most cases an event will trigger or affect a business process. Events can come from outside the business area, from within it, or occur at scheduled times. Events can serve as the basis for a scope model (9.27) and may be described in other models, including process models (9.21), state diagrams (9.29), and use cases (9.26).

Processes. Processes are a sequence of repeatable activities executed within an organization. Processes can be simple (involving one person and a system) or complex (involving many people, departments, organizations and systems). Processes describe who and what has to be involved in fully responding to an event, or how people in the enterprise collaborate to achieve a goal. Processes are normally described in process models (9.21), although useful information may also be captured in organization models (9.19), state diagrams (9.29), or use cases (9.26).

Rules. Rules are used by the enterprise to enforce goals and guide decision-making. They determine when information associated with an entity may change, what values of information are valid, how decisions are made in a process, and what the organization’s priorities are. Business rules are normally described as such, although they may also be embedded in process models (9.21), state diagrams (9.29), and use cases (9.26).

Choose a set of modeling techniques that meet the informational needs of stakeholders and allow description of all five concepts to ensure full coverage of a business domain (assuming that full coverage is required).

<!-- chunk {"chunk_id": "babok_v2::6-2-5-6-2-organize-requirements-techniques-6-2-o::01", "source": "babok_v2", "section_title": "6.2 Organize Requirements: Techniques / 6.2 Organize Requirements: Stakeholders", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Organize Requirements (6.2)", "operation": ["modularization", "module_breakdown", "functional_decomposition", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:112-113", "parent_section": "6.2 Organize Requirements", "decomposition_level": "module", "supports_token_effort": false, "parent_id": "babok_v2::6-2-organize-requirements::parent", "is_parent": false, "intact": false, "token_count": 480}} -->
### 6.2 Organize Requirements: Techniques / 6.2 Organize Requirements: Stakeholders

*pages 112-113 | technique: Organize Requirements (6.2) | operations: modularization, module_breakdown, functional_decomposition, work_breakdown_structure | priority: high*

Business Rules Analysis (9.4): Business rules may be separated from other requirements for implementation and management in a business rules engine or similar.

Data Flow Diagrams (9.6): Shows how information flows through a system. Each function that modifies the data should be decomposed into lower levels until the system is sufficiently described.

Data Modeling (9.7): Describes the concepts and relationships relevant to the solution or business domain.

Functional Decomposition (9.12): Breaks down an organizational unit, product scope, or similar into its component parts. Each part can have its own set of requirements.

Organization Modeling (9.19): Describes the various organizational units, stakeholders, and their relationships. Requirements can be structured around the needs of each stakeholder or group.

Process Modeling (9.21): Requirements may be organized around relevant processes.

Processes themselves can embed subprocesses, and describe a hierarchy from the top level, end-to-end processes to the lowest-level individual activities.

Scenarios and Use Cases (9.26): Describe the requirements that support the individual goals of each actor, or the response to the triggering event.

Scope Modeling (9.27): Requirements may be organized based on the solution components they are related to.

User Stories (9.33): Describe the stakeholder objectives that the solution will support.

6.2 Organize Requirements: Stakeholders

Domain SME, End User, Implementation SME, and Sponsor: Affected by analysis techniques used to organize requirements since they need to verify and validate the requirements. The business analyst tailors the approach to meet the needs of key stakeholder groups, and must determine which models will be useful to each.

Project Manager: Uses the organized set of requirements to verify the scope of the solution and assess the work that needs to be done in the project.

<!-- chunk {"chunk_id": "babok_v2::6-2-7-6-2-organize-requirements-output::01", "source": "babok_v2", "section_title": "6.2 Organize Requirements: Output", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Organize Requirements (6.2)", "operation": ["modularization", "module_breakdown", "functional_decomposition", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:113", "parent_section": "6.2 Organize Requirements", "decomposition_level": "module", "supports_token_effort": false, "parent_id": "babok_v2::6-2-organize-requirements::parent", "is_parent": false, "intact": false, "token_count": 132}} -->
### 6.2 Organize Requirements: Output

*pages 113 | technique: Organize Requirements (6.2) | operations: modularization, module_breakdown, functional_decomposition, work_breakdown_structure | priority: high*

Requirements Structure: The output of this task is an organized structure for the requirements and a documented set of relationships between them. This structure is distinct from tracing, which links related requirements; rather, this structure is used so that the analyst and stakeholders know where a specific requirement should be found. Each model or set of requirements within the structure should have a clear implicit scope; that is, it should be clear to stakeholders what a particular model will and will not describe.

<!-- chunk {"chunk_id": "babok_v2::6-3-1-6-3-specify-and-model-requirements-purpose::01", "source": "babok_v2", "section_title": "6.3 Specify and Model Requirements: Purpose / 6.3 Specify and Model Requirements: Description / 6.3 Specify and Model Requirements: Input", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Specify and Model Requirements (6.3)", "operation": ["quality_check", "module_breakdown", "subtask_decomposition", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:113-114", "parent_section": "6.3 Specify and Model Requirements", "decomposition_level": "sub_module", "supports_token_effort": false, "parent_id": "babok_v2::6-3-specify-and-model-requirements::parent", "is_parent": false, "intact": false, "token_count": 274}} -->
### 6.3 Specify and Model Requirements: Purpose / 6.3 Specify and Model Requirements: Description / 6.3 Specify and Model Requirements: Input

*pages 113-114 | technique: Specify and Model Requirements (6.3) | operations: quality_check, module_breakdown, subtask_decomposition, coding_agent_handoff | priority: high*

To analyze expressed stakeholder desires and/or the current state of the organization using a combination of textual statements, matrices, diagrams and formal models.

6.3 Specify and Model Requirements: Description

Specifications and models are created to analyze the functioning of an organization and provide insight into opportunities for improvement. They also support a number of other objectives, including development and implementation of solutions, facilitating communication among stakeholders, supporting training activities and knowledge management, and ensuring compliance with contracts and regulations.

The specifics of this task are highly dependent on the techniques used for specifying and modeling requirements.

6.3 Specify and Model Requirements: Input

Requirements [Stated]: Specification or modeling of requirements is performed to structure and improve our understanding of needs as expressed by stakeholders.

Requirements Structure: Defines how the requirement fits into the general requirements and which other sets of requirements may include related information.

<!-- chunk {"chunk_id": "babok_v2::6-3-4-6-3-specify-and-model-requirements-element::01", "source": "babok_v2", "section_title": "6.3 Specify and Model Requirements: Elements (part 1/2)", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Specify and Model Requirements (6.3)", "operation": ["quality_check", "module_breakdown", "subtask_decomposition", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:114-116", "parent_section": "6.3 Specify and Model Requirements", "decomposition_level": "sub_module", "supports_token_effort": true, "parent_id": "babok_v2::6-3-specify-and-model-requirements::parent", "is_parent": false, "intact": false, "token_count": 879}} -->
### 6.3 Specify and Model Requirements: Elements (part 1/2)

*pages 114-116 | technique: Specify and Model Requirements (6.3) | operations: quality_check, module_breakdown, subtask_decomposition, coding_agent_handoff | priority: high*

.1 Text A textual requirement must describe the capabilities of the solution, any conditions that must exist for the requirement to operate, and any constraints that may prevent the solution from fulfilling the requirement. Guidelines for writing textual requirements include:

• Express one and only one requirement at a time.

• Avoid complex conditional clauses.

• Do not assume your reader has domain knowledge.

• Use terminology that is consistent.

• Express requirements as a verb or verb phrase.

• Write in the active voice, clearly describing who or what is responsible for fulfilling the requirement.

• Use terminology familiar to the stakeholders who must review or use the requirement.

.2 Matrix Documentation A table is the simplest form of a matrix. A table is used when the business analyst is looking to convey a set of requirements that have a complex but uniform structure which can be broken down into elements that apply to every entry in the table.

Requirements attributes and data dictionaries are often expressed in tabular form. Matrices are often used for traceability of requirements to each other, from requirements to test cases, and for gap analysis. Matrices are also used for prioritizing requirements by mapping them against project objectives.

A more complex matrix will also express information in the rows of the table. Rather than presenting repeating information, this form of matrix is usually intended to indicate that two elements are related in some fashion (for instance, that a requirement affects a particular data element).

.3 Models Modeling Formats A model is any simplified representation of a complex reality that is useful for understanding that reality and making decisions regarding it. Models may be either textual or graphical, or some combination of both. Graphical models are often referred to as diagrams.

The choice of which model(s) to use for a particular set of requirements is determined by the type of information to be communicated, as well as the audience who will consume the information. Models can:

• Describe a situation or define a problem

• Define boundaries for business domains and sub-domains, and describe the components within each defined boundary

• Describe thought processes and action flows

• Categorize and create hierarchies of items

• Show components and their relationships

• Show business logic

Whether or not a diagram is used in place of or in addition to a textual description is often determined by the audience for the information, as well as the level of detail in a particular model.

Models may be used not only to document requirements in their final form, but also as a tool while performing elicitation activities.

Notations Describe any symbol or notation used. On diagrams, this often means including a ‘key’ that aids in the interpretation of the symbols and/or colors used, or referring to an external standard.

Formal versus Informal Models A formal model follows semantics and iconography that are defined in a standard to indicate the meaning of each model element. A formal model can often convey a great deal of meaning, but some of the subtleties of the model may not be properly conveyed to an audience that is unfamiliar with the specific notation.

An informal model does not have a formal semantic definition and instead connects elements in ways that are meaningful for the analyst and the audience. While the model may be less expressive, it requires no special training to interpret.

<!-- chunk {"chunk_id": "babok_v2::6-3-4-6-3-specify-and-model-requirements-element::02", "source": "babok_v2", "section_title": "6.3 Specify and Model Requirements: Elements (part 2/2)", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Specify and Model Requirements (6.3)", "operation": ["quality_check", "module_breakdown", "subtask_decomposition", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:114-116", "parent_section": "6.3 Specify and Model Requirements", "decomposition_level": "sub_module", "supports_token_effort": true, "parent_id": "babok_v2::6-3-specify-and-model-requirements::parent", "is_parent": false, "intact": false, "token_count": 442}} -->
### 6.3 Specify and Model Requirements: Elements (part 2/2)

*pages 114-116 | technique: Specify and Model Requirements (6.3) | operations: quality_check, module_breakdown, subtask_decomposition, coding_agent_handoff | priority: high*

An informal model does not have a formal semantic definition and instead connects elements in ways that are meaningful for the analyst and the audience. While the model may be less expressive, it requires no special training to interpret.

.4 Capture Requirements Attributes As each requirement or set of requirements is specified and modeled, the relevant attributes, as selected when Plan Requirements Management Process (2.5) is performed, must be captured.

.5 Improvement Opportunities Analysts should work to identify opportunities to improve the operation of the business. Some common examples of opportunities that a business analyst is likely to identify include:

Automate Or Simplify The Work People Perform: Relatively simple tasks, where decisions are made on the basis of strict or inflexible rules, are prime candidates for automation.

Improve Access To Information: Provide greater amounts of information to staff who interface directly or indirectly with customers, thus reducing the need for specialists. Decision makers may not require this level of detail, but should be made aware of where and from whom they may get it if required. Normally, decision makers need to be provided with the meaning and relevance of the data acquired and used by operational personnel.

Reduce Complexity Of Interfaces: Interfaces are needed whenever work is transferred between systems or between people. Reducing their complexity can improve understanding.

Increase Consistency Of Behavior: Different workers may handle similar cases in a very different fashion, causing customer dissatisfaction and frustration.

Eliminate Redundancy: Different stakeholder groups may have common needs that can be met with a single solution, reducing the cost of implementation.

<!-- chunk {"chunk_id": "babok_v2::6-3-5-6-3-specify-and-model-requirements-techniq::01", "source": "babok_v2", "section_title": "6.3 Specify and Model Requirements: Techniques / 6.3 Specify and Model Requirements: Stakeholders / 6.3 Specify and Model Requirements: Output", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Specify and Model Requirements (6.3)", "operation": ["quality_check", "module_breakdown", "subtask_decomposition", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:117", "parent_section": "6.3 Specify and Model Requirements", "decomposition_level": "sub_module", "supports_token_effort": false, "parent_id": "babok_v2::6-3-specify-and-model-requirements::parent", "is_parent": false, "intact": false, "token_count": 300}} -->
### 6.3 Specify and Model Requirements: Techniques / 6.3 Specify and Model Requirements: Stakeholders / 6.3 Specify and Model Requirements: Output

*pages 117 | technique: Specify and Model Requirements (6.3) | operations: quality_check, module_breakdown, subtask_decomposition, coding_agent_handoff | priority: high*

.1 General Techniques Techniques that can be used to specify or model requirements include:

• Acceptance and Evaluation Criteria Definition (9.1)

• Business Rules Analysis (9.4)

• Data Dictionary and Glossary (9.5)

• Data Flow Diagrams (9.6)

• Data Modeling (9.7)

• Functional Decomposition (9.12)

• Interface Analysis (9.13)

• Metrics and Key Performance Indicators (9.16)

• Non-functional Requirements Analysis (9.17)

• Organization Modeling (9.19)

• Process Modeling (9.21)

• Prototyping (9.22)

• Scenarios and Use Cases (9.26)

• Sequence Diagrams (9.28)

• State Diagrams (9.29)

• User Stories (9.33)

6.3 Specify and Model Requirements: Stakeholders

Any Stakeholder: The business analyst may choose to perform this task alone and then separately package and communicate the requirements to stakeholders for their review and/or approval, or invite some or all stakeholders to participate in this task (depending on which requirements are being analyzed, the business analysis approach, the preferences of the business analyst, and other factors).

6.3 Specify and Model Requirements: Output

Requirements [Analyzed]: Modeled and specified requirements are produced by this task.

<!-- chunk {"chunk_id": "babok_v2::6-4-1-6-4-define-assumptions-and-constraints-pur::01", "source": "babok_v2", "section_title": "6.4 Define Assumptions and Constraints: Purpose / 6.4 Define Assumptions and Constraints: Description / 6.4 Define Assumptions and Constraints: Input", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Define Assumptions and Constraints (6.4)", "operation": ["quality_check", "coding_agent_handoff"], "priority_for_agent": "medium", "page_range": "pdf:117-118", "parent_section": "6.4 Define Assumptions and Constraints", "decomposition_level": null, "supports_token_effort": false, "parent_id": "babok_v2::6-4-define-assumptions-and-constraints::parent", "is_parent": false, "intact": false, "token_count": 432}} -->
### 6.4 Define Assumptions and Constraints: Purpose / 6.4 Define Assumptions and Constraints: Description / 6.4 Define Assumptions and Constraints: Input

*pages 117-118 | technique: Define Assumptions and Constraints (6.4) | operations: quality_check, coding_agent_handoff | priority: medium*

Identify factors other than requirements that may affect which solutions are viable.

6.4 Define Assumptions and Constraints: Description

Assumptions are factors that are believed to be true, but have not been confirmed. Assumptions may affect all aspects of the project and pose a certain degree of risk if they do not prove to be true. The business analyst identifies and documents assumptions, attempts to confirm the accuracy of the assumptions, and identifies and manages risks related to the ability of a solution to meet the business need.

Constraints are defined as restrictions or limitations on possible solutions. The business analyst is responsible for documenting any restrictions or limitations to the solution design, construction, testing, validation and deployment. Solution constraints describe aspects of the current state, or planned future state that may not be changed. They are not requirements, since they are not implemented in any form by the project team. Constraints are provided to the project team to inform them that options they would normally be allowed to consider are not available.

Assumptions and constraints are generally documented with associated attributes (e.g., date identified, owner, impact, associated risk, and other explanatory information). They are defined and clarified as requirements are understood. In many cases, lower-level requirements may be dependent on, and therefore traced back to, the presence of an assumption or constraint and so may be affected if the assumption proves false or the constraint is changed.

6.4 Define Assumptions and Constraints: Input

Stakeholder Concerns: Assumptions and constraints are identified through elicitation from stakeholders.

<!-- chunk {"chunk_id": "babok_v2::6-4-4-6-4-define-assumptions-and-constraints-ele::01", "source": "babok_v2", "section_title": "6.4 Define Assumptions and Constraints: Elements", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Define Assumptions and Constraints (6.4)", "operation": ["quality_check", "coding_agent_handoff"], "priority_for_agent": "medium", "page_range": "pdf:118-119", "parent_section": "6.4 Define Assumptions and Constraints", "decomposition_level": null, "supports_token_effort": false, "parent_id": "babok_v2::6-4-define-assumptions-and-constraints::parent", "is_parent": false, "intact": false, "token_count": 512}} -->
### 6.4 Define Assumptions and Constraints: Elements

*pages 118-119 | technique: Define Assumptions and Constraints (6.4) | operations: quality_check, coding_agent_handoff | priority: medium*

.1 Assumptions An assumption is anything that is believed to be true but that has not actually been verified. Assumptions can relate to something in the present or in the future. Assumptions need to be documented, and if an assumption is found to be false it will usually impact the project in some manner. Assumptions are therefore a source of potential project risk. Assumptions may also reflect an understanding of how desired outcomes are likely to be achieved. For instance, stakeholders may believe that customers will respond in a certain way to a change in how a product is delivered, but there may be only anecdotal evidence to support that belief.

.2 Business Constraints Business constraints describe limitations on available solutions, or an aspect of the current state that cannot be changed by the deployment of the new solution. They may reflect budgetary restrictions, time restrictions, limits on the number of resources available, restrictions based on the skills of the project team and the stakeholders, a requirement that certain stakeholders not be affected by the implementation of the solution, or any other organizational restriction. Constraints need to be carefully examined to ensure that they are accurate and justified.

.3 Technical Constraints Technical constraints include any architecture decisions that are made that may impact the design of the solution. These may include development languages, hardware and software platforms, and application software that must be used. Technical constraints may also describe restrictions such as resource utilization, message size and timing, software size, maximum number of and size of files, records and data elements. Technical constraints include any enterprise architecture standards that must be followed.

Technical constraints may create a situation where a requirement cannot be met using the current solution approach or by a solution component and the business analyst must work with the project team to identify other ways to meet the associated business need.

<!-- chunk {"chunk_id": "babok_v2::6-4-5-6-4-define-assumptions-and-constraints-tec::01", "source": "babok_v2", "section_title": "6.4 Define Assumptions and Constraints: Techniques / 6.4 Define Assumptions and Constraints: Stakeholders / 6.4 Define Assumptions and Constraints: Output", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Define Assumptions and Constraints (6.4)", "operation": ["quality_check", "coding_agent_handoff"], "priority_for_agent": "medium", "page_range": "pdf:120", "parent_section": "6.4 Define Assumptions and Constraints", "decomposition_level": null, "supports_token_effort": true, "parent_id": "babok_v2::6-4-define-assumptions-and-constraints::parent", "is_parent": false, "intact": false, "token_count": 339}} -->
### 6.4 Define Assumptions and Constraints: Techniques / 6.4 Define Assumptions and Constraints: Stakeholders / 6.4 Define Assumptions and Constraints: Output

*pages 120 | technique: Define Assumptions and Constraints (6.4) | operations: quality_check, coding_agent_handoff | priority: medium*

Problem Tracking (9.20): Both assumptions and constraints are often identified, reviewed and managed using the ongoing planning, monitoring, and issue/risk management activities of the project team.

Risk Analysis (9.24): Assess the risk (both positive and negative) if an assumption proves invalid, or a constraint is removed.

6.4 Define Assumptions and Constraints: Stakeholders

Implementation SME: Must take the assumptions and constraints into account when designing a solution.

Project Manager: Must assess assumptions and constraints to identify potential risks that may impact project delivery, and manage against schedule, cost and resource constraints.

All Stakeholders: The stakeholder who is responsible for defining a particular assumption or constraint should be involved in any discussion that involves changing it. Since assumptions and constraints can originate from and/or affect any stakeholder all stakeholders may be involved in the identification of assumptions or constraints.

6.4 Define Assumptions and Constraints: Output

Assumptions and Constraints: Assumptions and constraints will limit potential solution options and will be monitored for potential changes. While they are not technically requirements, they can be managed and communicated by performing the tasks in Chapter 4: Requirements Management and Communication.

<!-- chunk {"chunk_id": "babok_v2::6-5-1-6-5-verify-requirements-purpose-6-5-verify::01", "source": "babok_v2", "section_title": "6.5 Verify Requirements: Purpose / 6.5 Verify Requirements: Description / 6.5 Verify Requirements: Input", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Verify Requirements (6.5)", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:120-121", "parent_section": "6.5 Verify Requirements", "decomposition_level": null, "supports_token_effort": false, "parent_id": "babok_v2::6-5-verify-requirements::parent", "is_parent": false, "intact": false, "token_count": 292}} -->
### 6.5 Verify Requirements: Purpose / 6.5 Verify Requirements: Description / 6.5 Verify Requirements: Input

*pages 120-121 | technique: Verify Requirements (6.5) | operations: quality_check | priority: medium*

Requirements verification ensures that requirements specifications and models meet the necessary standard of quality to allow them to be used effectively to guide further work.

6.5 Verify Requirements: Description

Verifying requirements ensures that the requirements have been defined correctly; that is, that they are of acceptable quality. Requirements that do not meet quality standards are defective and must be revised. Requirements verification constitutes a final check by the business analyst and key stakeholders to determine that the requirements are:

• ready for formal review and validation by the customers and users, and

• provide all the information needed for further work based on the requirements to be performed.

6.5 Verify Requirements: Input

Requirements [Any Except Stated]: Any requirement may be verified (including business, stakeholder, solution, and transition requirements). Verification is a quality check performed following analysis of a requirement.

Requirements [Any Except Stated]

6.5 Verify Requirements

6.5

Requirements [Veriﬁed]

Tasks Using This Output

Requirements Mgt. 6.6 and Communication Validate Requirements +

<!-- chunk {"chunk_id": "babok_v2::6-5-4-6-5-verify-requirements-elements::01", "source": "babok_v2", "section_title": "6.5 Verify Requirements: Elements", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Verify Requirements (6.5)", "operation": ["quality_check", "subtask_decomposition"], "priority_for_agent": "medium", "page_range": "pdf:121-122", "parent_section": "6.5 Verify Requirements", "decomposition_level": null, "supports_token_effort": false, "parent_id": "babok_v2::6-5-verify-requirements::parent", "is_parent": false, "intact": false, "token_count": 836}} -->
### 6.5 Verify Requirements: Elements

*pages 121-122 | technique: Verify Requirements (6.5) | operations: quality_check, subtask_decomposition | priority: medium*

The business analyst verifies that requirements have been specified in well-written requirements statements.

.1 Characteristics of Requirements Quality At a minimum, a high quality requirement exhibits the following characteristics:

Cohesive: A cohesive set of requirements relates to only one thing, whether that is a business process, business rule, organizational unit, or so forth. All requirements in a set or model should support its overall purpose and scope.

Complete: The entire set of requirements should represent all relevant requirements. Also each individual requirement should be complete. Ensure each requirement is self- contained without any missing information.

Consistent: Ensure that individual requirements do not contradict each other or describe the same requirement using different wording. In addition, the level of detail supplied for each requirement in a set or model should be the same.

Correct: Defects in requirements will lead to defects in the resulting solution.

Feasible: Each requirement must be implementable within the existing infrastructure, with the existing budget, timeline and resources available to the team (or the project must develop the capability to implement the requirement). The business analyst needs to work with the project team to make these determinations.

Modifiable: Related requirements must be grouped together in order for requirements to be modifiable. This characteristic is exhibited by a logical structuring of the requirements.

Unambiguous: Individual requirements must never be unclear. A requirement must not allow for multiple divergent valid interpretations of the requirement.

Testable: There must be a way to prove that a requirement has been fulfilled. Each requirement should be testable—that is, it must be possible to design a test that can be used to determine if a solution has met the requirement or some other means of determining whether to accept a solution that meets the requirement.

.2 Verification Activities Verification activities are typically performed iteratively throughout the requirements analysis process. Verification activities include:

• Check for completeness within each requirements model. For example, data flow diagrams will have all components and data flows labeled, and all data flows will have arrows indicating direction.

• Compare each prepared requirements model (textual or graphical) against all other prepared requirements models. Check for elements that are mentioned in one model that are missing in the other models. Also check that the same component is referenced the same way in all models – for example, use of consistent language, e.g., ‘customer’ and ‘client’. Resolve all discrepancies, correcting terminology, or adding/ deleting components as needed.

• Make sure all variations to the documented processes have been identified and documented. Pay particular attention to common branching logic – e.g. “none found”, “one and only one found” or “more than one found”.

• Make sure all triggers and outcomes have been accounted for in all variations.

• Make sure the terminology used in expressing the requirement is understandable to stakeholders and consistent with the use of those terms within the organization.

• Add examples where appropriate for clarification and to strengthen the business case.

<!-- chunk {"chunk_id": "babok_v2::6-5-5-6-5-verify-requirements-techniques-6-5-ver::01", "source": "babok_v2", "section_title": "6.5 Verify Requirements: Techniques / 6.5 Verify Requirements: Stakeholders / 6.5 Verify Requirements: Output", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Verify Requirements (6.5)", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:122-123", "parent_section": "6.5 Verify Requirements", "decomposition_level": null, "supports_token_effort": false, "parent_id": "babok_v2::6-5-verify-requirements::parent", "is_parent": false, "intact": false, "token_count": 443}} -->
### 6.5 Verify Requirements: Techniques / 6.5 Verify Requirements: Stakeholders / 6.5 Verify Requirements: Output

*pages 122-123 | technique: Verify Requirements (6.5) | operations: quality_check | priority: medium*

.1 General Techniques Acceptance and Evaluation Criteria Definition (9.1): Ensure that requirements are stated clearly enough to devise a set of tests that can prove that the requirement has been met.

Problem Tracking (9.20): May be used to ensure that any problems identified during verification are resolved.

Structured Walkthrough (9.30): Used to inspect requirements documentation to identify ambiguous or unclear requirements.

.2 Checklists Checklists are useful as a quality control technique for requirements documentation. They may include a standard set of quality elements that the business analyst or other reviewers use to validate the requirements or be specifically developed to capture issues of concern to the project. The purpose of a checklist is to ensure that items that the organization or project team has determined are important are included in the final requirements deliverable(s), or that process steps that the organization or project team has determined must be followed are addressed. Checklists may also be developed on a project basis to help ensure consistency of approach and outcomes, particularly on large projects where multiple sub-project teams are working.

6.5 Verify Requirements: Stakeholders

All Stakeholders: The business analyst, in conjunction with the domain and technical subject matter experts, has the primary responsibility for determining that this task has been completed. Other stakeholders may discover problematic requirements during requirements communication. Therefore, virtually all project stakeholders are involved in this task.

6.5 Verify Requirements: Output

Requirements [Verified]: Verified requirements are of sufficient quality to allow further work based on those requirements to be performed.

<!-- chunk {"chunk_id": "babok_v2::6-6-1-6-6-validate-requirements-purpose-6-6-vali::01", "source": "babok_v2", "section_title": "6.6 Validate Requirements: Purpose / 6.6 Validate Requirements: Description / 6.6 Validate Requirements: Input", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Validate Requirements (6.6)", "operation": ["impact_scoring", "quality_check"], "priority_for_agent": "medium", "page_range": "pdf:123-124", "parent_section": "6.6 Validate Requirements", "decomposition_level": null, "supports_token_effort": false, "parent_id": "babok_v2::6-6-validate-requirements::parent", "is_parent": false, "intact": false, "token_count": 391}} -->
### 6.6 Validate Requirements: Purpose / 6.6 Validate Requirements: Description / 6.6 Validate Requirements: Input

*pages 123-124 | technique: Validate Requirements (6.6) | operations: impact_scoring, quality_check | priority: medium*

The purpose of requirements validation is to ensure that all requirements support the delivery of value to the business, fulfill its goals and objectives, and meet a stakeholder need.

6.6 Validate Requirements: Description

Requirements validation is an ongoing process to ensure that stakeholder, solution, and transition requirements align to the business requirements.

Assessing what the outcome will be for the stakeholder when their need is satisfied can be helpful when validating requirements. Implementation of the requirements as a whole must be sufficient to achieve that desired future state for customers and users. In many cases, stakeholders will have different, conflicting needs and expectations that may be exposed through the validation process and will need to be reconciled. See Manage Solution Scope and Requirements (4.1).

6.6 Validate Requirements: Input

Business Case: The business case describes the overall business objectives and measurements that the solution is expected to deliver. To be valid, a requirement must contribute directly or indirectly to the business case. Other business requirements, including the business need, required capabilities, and solution scope may also be used for validation.

Stakeholder, Solution, or Transition Requirements [Verified]: Requirements need to be verified for validation to be completed. If a requirement cannot be verified, it cannot be successfully implemented and so cannot meet a business need. However, validation activities may begin before requirements are completely verified.

<!-- chunk {"chunk_id": "babok_v2::6-6-4-6-6-validate-requirements-elements::01", "source": "babok_v2", "section_title": "6.6 Validate Requirements: Elements", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Validate Requirements (6.6)", "operation": ["impact_scoring", "quality_check"], "priority_for_agent": "medium", "page_range": "pdf:124-125", "parent_section": "6.6 Validate Requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "babok_v2::6-6-validate-requirements::parent", "is_parent": false, "intact": false, "token_count": 918}} -->
### 6.6 Validate Requirements: Elements

*pages 124-125 | technique: Validate Requirements (6.6) | operations: impact_scoring, quality_check | priority: medium*

.1 Identify Assumptions In many cases it may not be possible to prove that implementation of the requirement will result in the desired benefit. If an organization is launching an unprecedented product or service, it may be necessary to make assumptions about customer or stakeholder response, as there are no similar previous experiences to rely on. In other cases, it may be difficult or impossible to prove that a particular problem derives from an identified root cause. Stakeholders may have assumed that certain benefits will result from the implementation of a requirement, and these assumptions must be identified and defined so that associated risks can be managed. See Define Assumptions and Constraints (6.4).

.2 Define Measurable Evaluation Criteria While the forecasted business benefits are defined in the business case, the specific measurement criteria and evaluation process may not have been included. Following the definition of the benefits that will result from the implementation of a requirement, it is necessary to define the evaluation criteria that will be used to evaluate how successful the resulting change has been after the solution is deployed (see Metrics and Key Performance Indicators (9.16) for information on the selection of appropriate criteria, and Evaluate Solution Performance (7.6) for details on how this assessment is performed post-implementation).

.3 Determine Business Value The business case defines the value delivered by a solution that meets the solution scope, but it is also possible to assess individual requirements or features to determine if they also deliver business value. Specify and Model Requirements (6.3) outlines some ways in which a requirement can deliver business value. A requirement that does not deliver direct or indirect value to a stakeholder is a strong candidate for elimination. Value does not need to be monetary. Business value can be delivered through requirements that support compliance with regulatory or other standards, alignment with internal standards or policies of the organization, or increased satisfaction for stakeholders, even if those things do not have a direct measurable financial benefit.

.4 Determine Dependencies for Benefits Realization Not all requirements contribute directly to the end result desired by the organization and described in the business case. See Manage Requirements Traceability (4.2) for the types of relationships that might exist.

.5 Evaluate Alignment with Business Case and Opportunity Cost A requirement can be of value to a stakeholder and still not be a desirable part of a solution. A requirement that is not aligned with the business case should be defined and approved in a separate business case, or considered for removal from the solution scope. Ultimately, each requirement must be traceable to the objectives in the business case, and should also minimize the opportunity cost of implementation.

At the project level, opportunity cost refers to the benefits that could have been achieved with an alternative investment rather than this one. In other words, it is the cost of what you cannot do or have because you chose to invest in this project instead of another one. This concept can also be applied to decisions made within a project. For example, if a project team spends time and energy implementing a feature in a software application, that effort cannot be applied towards additional testing, training for the users, bug fixes, or other project work. That lost work represents the opportunity cost of the decision. The opportunity cost of any decision is equal to the value of the best alternative use of those resources.

<!-- chunk {"chunk_id": "babok_v2::6-6-5-6-6-validate-requirements-techniques-6-6-v::01", "source": "babok_v2", "section_title": "6.6 Validate Requirements: Techniques / 6.6 Validate Requirements: Stakeholders / 6.6 Validate Requirements: Outputs", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Validate Requirements (6.6)", "operation": ["impact_scoring", "quality_check"], "priority_for_agent": "medium", "page_range": "pdf:125-126", "parent_section": "6.6 Validate Requirements", "decomposition_level": null, "supports_token_effort": false, "parent_id": "babok_v2::6-6-validate-requirements::parent", "is_parent": false, "intact": false, "token_count": 290}} -->
### 6.6 Validate Requirements: Techniques / 6.6 Validate Requirements: Stakeholders / 6.6 Validate Requirements: Outputs

*pages 125-126 | technique: Validate Requirements (6.6) | operations: impact_scoring, quality_check | priority: medium*

Acceptance and Evaluation Criteria Definition (9.1): Acceptance criteria are the quality metrics that must be met to achieve acceptance by a stakeholder.

Metrics and Key Performance Indicators (9.16): Used to select appropriate performance measures for a solution, solution component, or requirement.

Prototyping (9.22): Prototyping of product components is used to gain user agreement with the proposed solution.

Risk Analysis (9.24): Risk analysis can be used to identify possible scenarios that would alter the value delivered by a requirement.

Structured Walkthrough (9.30): Review meetings are conducted to confirm whether the stakeholder agrees that their needs are met.

6.6 Validate Requirements: Stakeholders

All Stakeholders: Virtually all stakeholders are involved in or impacted by validation activities.

6.6 Validate Requirements: Outputs

Requirements [Validated]: Validated requirements are those that can be demonstrated to deliver value to stakeholders and are aligned with the business goals and objectives. If a requirement cannot be validated, it does not benefit the organization, does not fall within the solution scope, or both.

<!-- chunk {"chunk_id": "babok_v2::6-6-requirements-analysis-knowledge-area-overvie::01", "source": "babok_v2", "section_title": "6 Requirements Analysis (knowledge area overview)", "metadata": {"knowledge_area": "Requirements Analysis", "technique": "Requirements Analysis overview", "operation": ["prioritization", "modularization"], "priority_for_agent": "medium", "page_range": "pdf:105", "parent_section": "6 Requirements Analysis", "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 597}} -->
### 6 Requirements Analysis (knowledge area overview)

*pages 105 | technique: Requirements Analysis overview | operations: prioritization, modularization | priority: medium*

The Requirements Analysis Knowledge Area describes the tasks and techniques used by a business analyst to analyze stated requirements in order to define the required capabilities of a potential solution that will fulfill stakeholder needs. It covers the definition of stakeholder requirements, which describe what a solution must be capable of doing to meet the needs of one or more stakeholder groups, and solution requirements, which describe the behavior of solution components in enough detail to allow them to be constructed. The tasks in this knowledge area apply to both stakeholder and solution requirements.

In addition, requirements analysis may be performed to develop models of the current state of an organization. These domain models are useful for validating the solution scope with business and technical stakeholders, for analyzing the current state of an organization to identify opportunities for improvement, or for assisting stakeholders in understanding that current state.

Note: the performance of all requirements analysis activities are governed by the business analysis plans (see 2.3), and business analysis performance metrics should be tracked (see 2.6). Figure 6–1: Requirements Analysis Input/Output Diagram Inputs Tasks 5.5 5.1 * Outputs 6.1 6.2 Business Case Business Need Requirements Prioritize Organize 6.4 6.2 6.1 Requirements Requirements 2.5 3.3 Assumptions Requirements Requirements 6.3 6.4 and Constraints Structure [Prioritized] Specify and Model Deﬁne Assumptions Organizational Requirements Stakeholder Requirements and Constraints Process Assets Management Concerns 6.6 6.5 6.3 Plan 6.6 6.5 Requirements Requirements Stakeholder or Validate 2.2 5.4 Verify Requirements [Validated] [Veriﬁed] Solution Requirements Requirements Stakeholder Solution Scope List, Roles, and Responsibilities

6.1.1 Purpose Prioritization of requirements ensures that analysis and implementation efforts focus on the most critical requirements.

6.1.2 Description Requirement prioritization is a decision process used to determine the relative importance of requirements. The importance of requirements may be based on their relative value, risk, difficulty of implementation, or on other criteria.

These priorities are used to determine which requirements should be targets for further analysis and to determine which requirements should be implemented first.

<!-- chunk {"chunk_id": "babok_v2::9-12-9-12-functional-decomposition-technique::01", "source": "babok_v2", "section_title": "9.12 Functional Decomposition (technique)", "metadata": {"knowledge_area": "Techniques", "technique": "Functional Decomposition", "operation": ["effort_estimation", "modularization", "module_breakdown", "subtask_decomposition", "functional_decomposition", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:180-182", "parent_section": null, "decomposition_level": "module", "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": true, "token_count": 587}} -->
### 9.12 Functional Decomposition (technique)

*pages 180-182 | technique: Functional Decomposition | operations: effort_estimation, modularization, module_breakdown, subtask_decomposition, functional_decomposition, work_breakdown_structure | priority: high*

Purpose

To decompose processes, functional areas, or deliverables into their component parts and allow each part to be analyzed independently.

Description

Functional decomposition involves breaking down a large problem into smaller functions or deliverables. The primary goal of functional decomposition is to ensure that the problem is separated into sub-problems that are as independent as possible, so that work can be assigned to different groups. This provides the ability to scale and manage larger projects.

Elements

Functional decomposition identifies the high-level functions of an organization or solution and then breaks those functions into smaller pieces, such as sub-processes and activities, features, and so forth.

When decomposing an organizational function, models start with a top-level function, typically corresponding with an organizational unit and continue to drill down into sub-functions, representing the processes carried out by that unit, and beneath those sub-processes and individual activities (the names for each level are conventions only, and do not imply that decomposition must halt after the fourth level is reached). These can be represented by a hierarchical diagram, a tree diagram, or by numbering each sub-function. Each function is wholly comprised of the sub-functions beneath it. The process of functional decomposition continues until a sub-function cannot be broken down into two or more lower level functions.

A similar process can be carried out for the work involved in a project. This decomposition (known as a Work Breakdown Structure or WBS) breaks the project scope down phases, work packages and deliverables. Decomposition can also be performed to describe a product or process.

Usage Considerations

.1 Advantages

• Creates a conceptual model of the work that needs to be completed to deliver the new business solution.

• Provides all stakeholders with a consistent view of the scope of the effort.

• Assists estimating in that estimates can be made for smaller, and therefore more readily understandable, subsets of the whole. .2 Disadvantages

• There is no way to be certain that all components have been captured.

• Decomposing a problem without fully understanding the relationship between pieces of the problem may create an inappropriate structure that impedes analysis.

---

<!-- document {"source": "ibm_get_it_right", "file": "3. Get It Right IBM.pdf"} -->
## Get It Right the First Time: Writing Better Requirements (IBM)

Source: `ibm_get_it_right`, original file: `docs/requirement-analysis/3. Get It Right IBM.pdf`

<!-- chunk {"chunk_id": "ibm_get_it_right::chapter-2-how-to-write-better-requirements::parent", "source": "ibm_get_it_right", "section_title": "Chapter 2: How to write better requirements", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Writing better requirements", "operation": ["quality_check"], "priority_for_agent": "low", "page_range": "pdf:11-13", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": true, "intact": false, "token_count": 329}} -->
### Chapter 2: How to write better requirements

*pages 11-13 | technique: Writing better requirements | operations: quality_check | priority: low | parent overview*

Chapter 2: How to write better requirements

Defining a good set of requirements is critical for project success. If you can do a good job with requirements, you can save a fortune. So don't feel ashamed about putting effort into ensuring that they are right. The key points of this book are straightforward. Getting a good set of requirements is hardly a technical issue—it involves human interaction and an organized approach. Requirements are the vital communication line between users and developers. System engineering is a human issue, which works only when everyone involved cooperates to solve problems. Projects succeed when they stay focused on results, so that whatever is developed aims only to satisfy the need and deliver only what users want. This is only possible when users' needs are clearly defined, and their problem is fully described in writing. Here are some tips on getting started:

• Start writing requirements now!

• Produce a document at the soonest, then stimulate immediate feedback.

• Clean up the requirements, removing design and multiple requirements as you go along.

• Define an outline structure first—or if you can't, do it as you go along.

• Brainstorm and hold internal reviews continually.

• Exposure to users and rapid correction is much better than analysis by experts.

<!-- chunk {"chunk_id": "ibm_get_it_right::chapter-3-definition-and-structure-of-a-requirem::parent", "source": "ibm_get_it_right", "section_title": "Chapter 3: Definition and structure of a requirement", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Anatomy of a requirement statement (shall/will/must)", "operation": ["quality_check", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:15-16", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": true, "intact": false, "token_count": 238}} -->
### Chapter 3: Definition and structure of a requirement

*pages 15-16 | technique: Anatomy of a requirement statement (shall/will/must) | operations: quality_check, coding_agent_handoff | priority: high | parent overview*

Chapter 3: Definition and structure of a requirement

A single, individual (atomic) requirement must be a sentence. Single words, phrases, and collections of acronyms and abbreviations do not make a requirement. For a requirement to be understood (the first criterion), it must be a complete, correct sentence. An example of this is as follows: The reader shall be able to understand the requirement. This requirement has a subject (the reader) and a predicate (understand the requirement). The phrase shall be able to joins the two together to form a complete requirement. Each atomic requirement written must be in this form, or it will not serve the user or the reader well. The use of a subject implies a user, owner, system under discussion, or design entity to which the requirement will be related. The predicate should be an action phrase or expression of something that must get done for, by, with, or to the subject.

Shall, will, and must

<!-- chunk {"chunk_id": "ibm_get_it_right::chapter-5-writing-user-and-system-requirements::parent", "source": "ibm_get_it_right", "section_title": "Chapter 5: Writing user and system requirements", "metadata": {"knowledge_area": "Requirements Engineering: Specification", "technique": "User vs system requirements; testability", "operation": ["quality_check", "module_breakdown", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:19-21", "parent_section": null, "decomposition_level": "high_level", "supports_token_effort": true, "parent_id": null, "is_parent": true, "intact": false, "token_count": 237}} -->
### Chapter 5: Writing user and system requirements

*pages 19-21 | technique: User vs system requirements; testability | operations: quality_check, module_breakdown, coding_agent_handoff | priority: high | parent overview*

Chapter 5: Writing user and system requirements

User and system requirements differ in what they define and how they define it. User requirements define the results and qualities the user wants; system requirements define what the system must do to achieve this. User requirements are owned by the users, whereas system requirements are owned by the developers.

Writing the user requirements

The main task of a user requirement is to help users express their needs in writing. For an engineer with a technical or software bias, getting into your users' way of thinking is difficult. Typically, technical people come from a range of different professions, but they usually have their own language and concepts. Requirements are hard to formulate exactly and you may need several revisions to get them just right. Start with a draft and sharpen up the wording later. Initially, just aim to get the basic intention down on paper.

What is a user?

<!-- chunk {"chunk_id": "ibm_get_it_right::chapter-7-organizing-requirements::parent", "source": "ibm_get_it_right", "section_title": "Chapter 7: Organizing requirements", "metadata": {"knowledge_area": "Requirements Engineering: Organization", "technique": "Organizing requirements (structure, scope, priorities)", "operation": ["prioritization", "modularization", "module_breakdown", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:29-31", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": true, "intact": false, "token_count": 457}} -->
### Chapter 7: Organizing requirements

*pages 29-31 | technique: Organizing requirements (structure, scope, priorities) | operations: prioritization, modularization, module_breakdown, work_breakdown_structure | priority: high | parent overview*

Chapter 7: Organizing requirements

A medium-sized project typically demands hundreds of requirements. Readers can only understand these fully when the requirements document is organized logically. The best structure for user requirements follows the natural patterns of use, structured like a scenario or use case. Everyday language is the only medium that users and developers share. Everyone can immediately understand requirements so written; therefore you might think writing in plain language would be the ideal way to define user needs. But simple text isn't good at showing how different user needs fit together. After all, you want to make a system, not a mass of unrelated functions. So, you need to make a structure that will organize the requirements. The structure must give readers insight into the text. A good structure shows the requirements at different levels of detail and allows readers to focus on one section at a time. The users have to understand and dominate the user requirements, whoever wrote them. A combination of textual requirements and a scenario-like structure of section headings is very effective. This can be supplemented if you use simple diagrams. Diagrams must be easy for users to understand. Most kinds of engineering diagrams are not suitable for non-technical users. Dataflow analysis creates hundreds of diagrams, so users feel lost, and they give up. Flowcharts can get big, losing users in a mass of detail. The goal is to show users just one simple structure, but also allow for any amount of detail. To do this, arrange what users need under chapter headings. Users can then see the whole pattern before diving into the details. You probably need three levels of headings to organize the requirements. Try not to use many more than that. Your structure should explain itself.

<!-- chunk {"chunk_id": "ibm_get_it_right::chapter-9-reviews::parent", "source": "ibm_get_it_right", "section_title": "Chapter 9: Reviews", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Requirement reviews", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:35-37", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": true, "intact": false, "token_count": 201}} -->
### Chapter 9: Reviews

*pages 35-37 | technique: Requirement reviews | operations: quality_check | priority: medium | parent overview*

Chapter 9: Reviews

Reviews are meant to discover problems early enough to solve them quickly and cheaply. Reviews can be informal—showing draft documents to your colleagues, or correcting an outline structure. These informal reviews are excellent for getting the right structure and removing obvious mistakes. Formal reviews are more wide-ranging and expensive. They start with careful preparation, so that comments are organized in time for the formal meeting. The meeting itself produces decisions on all review items. After the meeting, the review actions must be pursued to completion.

The review process

The review process involves three main steps:

• collecting review comments from all stakeholders

• deciding what to do about the comments, usually by agreeing to changes to the requirements

<!-- chunk {"chunk_id": "ibm_get_it_right::chapter-a-appendix-writing-pitfalls-to-avoid::parent", "source": "ibm_get_it_right", "section_title": "Chapter A: Appendix: Writing pitfalls to avoid", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Writing pitfalls to avoid", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:43-46", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": true, "intact": false, "token_count": 320}} -->
### Chapter A: Appendix: Writing pitfalls to avoid

*pages 43-46 | technique: Writing pitfalls to avoid | operations: quality_check | priority: medium | parent overview*

Chapter A: Appendix: Writing pitfalls to avoid

Listed below are some pitfalls to avoid in defining and writing requirements. In some senses they are an inverse of the definition of writing good requirements. In other cases showing examples of what not to do can help explain better.

Avoid ambiguity

Avoidance of ambiguity is one of the subtlest and most difficult issues in writing requirements. Try to write as clearly and explicitly as possible. Remember if this is carried too far, the text becomes dull and unreadable—and therefore cannot be improved by other people. Although this book emphasizes structured written expression of requirements, informal text, diagrams, conversations, and phone calls are excellent ways of removing ambiguity. Dangerous ambiguities can be caused by the word for, and also by many more subtle errors. Example: The same subsystem shall also be able to generate a visible or audible caution/warning signal for the attention of the co-pilot or navigator. Which subsystem? Is the signal to be visible, audible, or both? Is it both caution and warning, just caution, or just warning? Is it for both the co-pilot and the navigator, or just one of them? If just one of them, which one and under what conditions?

Don't make multiple requirements

<!-- chunk {"chunk_id": "ibm_get_it_right::chapter-b-appendix-list-of-possible-constraints::parent", "source": "ibm_get_it_right", "section_title": "Chapter B: Appendix: List of possible constraints", "metadata": {"knowledge_area": "Requirements Engineering: Constraints", "technique": "Constraint categories (non-functional)", "operation": ["quality_check", "modularization", "module_breakdown"], "priority_for_agent": "medium", "page_range": "pdf:47-49", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": true, "intact": false, "token_count": 250}} -->
### Chapter B: Appendix: List of possible constraints

*pages 47-49 | technique: Constraint categories (non-functional) | operations: quality_check, modularization, module_breakdown | priority: medium | parent overview*

Chapter B: Appendix: List of possible constraints

Many requirements are not functions, but qualities of behavior that users want. In this way they constrain the system within acceptable operational bounds. These constraints are also referred to as non-functional requirements—again, because they do not specify functions of the systems. Examples of the most common and important non-functional requirements include performance, interface, safety, and a group referred to as the ilities (reliability, availability, maintainability, portability, and others). Provided below is a list of some constraints and a brief definition of each. Your system may have other constraints resulting for the uniqueness of your problem area. Do not hesitate to define new and specific constraints. Two general guidelines about constraints: 1. They are best linked to a functional requirement. 2. Group them together in your information model or document to review and evaluate them together.

Performance requirements

<!-- chunk {"chunk_id": "ibm_get_it_right::2-overview-guidelines-to-keep-in-mind::01", "source": "ibm_get_it_right", "section_title": "Overview / Guidelines to keep in mind", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Writing better requirements", "operation": ["quality_check"], "priority_for_agent": "low", "page_range": "pdf:11-12", "parent_section": "Chapter 2: How to write better requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "ibm_get_it_right::chapter-2-how-to-write-better-requirements::parent", "is_parent": false, "intact": false, "token_count": 772}} -->
### Overview / Guidelines to keep in mind

*pages 11-12 | technique: Writing better requirements | operations: quality_check | priority: low*

Defining a good set of requirements is critical for project success. If you can do a good job with requirements, you can save a fortune. So don't feel ashamed about putting effort into ensuring that they are right. The key points of this book are straightforward. Getting a good set of requirements is hardly a technical issue—it involves human interaction and an organized approach. Requirements are the vital communication line between users and developers. System engineering is a human issue, which works only when everyone involved cooperates to solve problems. Projects succeed when they stay focused on results, so that whatever is developed aims only to satisfy the need and deliver only what users want. This is only possible when users' needs are clearly defined, and their problem is fully described in writing. Here are some tips on getting started:

• Start writing requirements now!

• Produce a document at the soonest, then stimulate immediate feedback.

• Clean up the requirements, removing design and multiple requirements as you go along.

• Define an outline structure first—or if you can't, do it as you go along.

• Brainstorm and hold internal reviews continually.

• Exposure to users and rapid correction is much better than analysis by experts.

Guidelines to keep in mind

1. Keep focused on results during development work, especially within a large project—the objective is to solve a problem experienced by users. Users do not necessarily want the system to have elaborate controls. They do not always need it to look good, to use the latest technologies, or to offer comprehensive documentation compliant with some standard or other. The results that users want are described in the user requirements. The results wanted by users are the developers' goals. They drive the development, and they are the primary test of the system. The system is acceptable if it delivers the desired results. 2. Satisfy the need, and pay continual attention to what it is your users need. Users are human, and will certainly change their views as time goes on. Their working environment is in constant change. Your system, if it is at all successful, will certainly change their way of working still further—so it will change their needs. Be on the lookout for new requirements. These may lead to new business opportunities for your products. 3. Demonstrate success and do not wait for the project to end before showing results. Start on day one by demonstrating that you are in tune with your users— wishes and needs. Early on, create presentations and prototypes to show progress, and to check out your understanding. Divide your project into a series of small and successful steps. That way, there can be no large and unpleasant surprises. 4. Deliver what users want. If the contract is wrong, take steps to agree on changes with your customer. Ensure that the system does whatever it takes to keep deliverables in line with what your users really need. If you help your users to get what they want, they'll do all they can to help you with additional time or resources.

<!-- chunk {"chunk_id": "ibm_get_it_right::2-remember-what-requirements-are-for-requirement::01", "source": "ibm_get_it_right", "section_title": "Remember what requirements are for / Requirements are a human issue", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Writing better requirements", "operation": ["quality_check"], "priority_for_agent": "low", "page_range": "pdf:12-13", "parent_section": "Chapter 2: How to write better requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "ibm_get_it_right::chapter-2-how-to-write-better-requirements::parent", "is_parent": false, "intact": false, "token_count": 462}} -->
### Remember what requirements are for / Requirements are a human issue

*pages 12-13 | technique: Writing better requirements | operations: quality_check | priority: low*

Writing requirements is not an end in itself. It is not merely extra work or an additional activity to ensure checks and balances or to meet a standard. Requirements have a real purpose in the development of any system. They are essential:

• To show results the users want from the system.

• To show traceability back to sources and the history of changes.

• To show what the organization needs.

• To show what the system must do.

• To form a basis for the design and design optimization.

• To enable a logical approach to change management.

• To partition the work out to contractors.

• To act as a foundation for testing and payment.

• To test the system or any of its parts during development.

• To communicate the basics about the system in non-technical terms to all participants.

Requirements are a human issue

Requirements are the primary means of communication between users and developers. Within a large project, they may easily be the only way users can tell the developers what they want. A requirements document has the force of a contract behind it, but the needs that it expresses come from people. The people who write requirements have a difficult job. They must understand the requirements, and be able to organize them into a coherent structure. They have to be able to understand solutions, but not to impose them on the designers. Perhaps the most difficult of all, they have to be. They have to produce text that is clear, short, precise, and unambiguous—yet also readable and complete. In summary, to create better requirements:

• Find out what users want.

• Help organize their needs into a clear document structure.

• Fill the structure with neatly sorted requirements.

• Check it out with users.

• Have it formally reviewed.

• Ensure that the solution stays in line with the requirements as they evolve.

<!-- chunk {"chunk_id": "ibm_get_it_right::3-a-requirement-shall-be-a-complete-sentence-sha::01", "source": "ibm_get_it_right", "section_title": "A requirement shall be a complete sentence / Shall, will, and must", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Anatomy of a requirement statement (shall/will/must)", "operation": ["quality_check", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:15-16", "parent_section": "Chapter 3: Definition and structure of a requirement", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-3-definition-and-structure-of-a-requirem::parent", "is_parent": false, "intact": false, "token_count": 449}} -->
### A requirement shall be a complete sentence / Shall, will, and must

*pages 15-16 | technique: Anatomy of a requirement statement (shall/will/must) | operations: quality_check, coding_agent_handoff | priority: high*

A single, individual (atomic) requirement must be a sentence. Single words, phrases, and collections of acronyms and abbreviations do not make a requirement. For a requirement to be understood (the first criterion), it must be a complete, correct sentence. An example of this is as follows: The reader shall be able to understand the requirement. This requirement has a subject (the reader) and a predicate (understand the requirement). The phrase shall be able to joins the two together to form a complete requirement. Each atomic requirement written must be in this form, or it will not serve the user or the reader well. The use of a subject implies a user, owner, system under discussion, or design entity to which the requirement will be related. The predicate should be an action phrase or expression of something that must get done for, by, with, or to the subject.

Shall, will, and must

Consistent use of the verb to be solidifies the link between subject and predicate. In requirements language, however, shall has a very significant meaning. It signals that this sentence is a requirement and, which must be followed or adhered to. Other shall words include will and must to signify a mandatory condition surrounding the requirement. For example: The reader must comply with this documentation convention. This statement relates to what is acceptable to the user insofar as compliance to this requirement. Less restrictive words are often used to denote non-mandatory or optional requirements. For example: The document should take no longer than one hour to read.

Of course, if the document is not readable in one hour, the overall system might still be acceptable. One criterion is merely desirable or optional and is so written with should, may, or words like it is desired that.

<!-- chunk {"chunk_id": "ibm_get_it_right::3-anatomy-of-a-good-requirement::01", "source": "ibm_get_it_right", "section_title": "Anatomy of a good requirement", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Anatomy of a requirement statement (shall/will/must)", "operation": ["quality_check", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:16", "parent_section": "Chapter 3: Definition and structure of a requirement", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-3-definition-and-structure-of-a-requirem::parent", "is_parent": false, "intact": false, "token_count": 211}} -->
### Anatomy of a good requirement

*pages 16 | technique: Anatomy of a requirement statement (shall/will/must) | operations: quality_check, coding_agent_handoff | priority: high*

To some extent, each requirement can be analyzed and broken down to perform basic checks. Each user requirement should have:

• a user type who benefits from the requirement

• a defined, desirable state for the user to reach

• a person responsible for implementing the requirement

• metrics or some mechanism to allow a test to be written against the requirement The requirement, The order entry clerk shall be able to complete ten customer orders in less than an hour. can be broken up into component parts. The order entry clerk is the user type. The state that the order entry clerk reaches is to complete ten customer orders. The requirement is clearly measurable and even shows some performance criteria in completing ten orders per hour. The challenge is to seek out the user type, end result, and success measure in every requirement.

<!-- chunk {"chunk_id": "ibm_get_it_right::4-criteria-for-a-good-requirement-checklist-for-::01", "source": "ibm_get_it_right", "section_title": "Criteria for a good requirement (checklist for each requirement and for the set)", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Criteria for a good requirement", "operation": ["quality_check"], "priority_for_agent": "high", "page_range": "pdf:17-18", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": true, "token_count": 797}} -->
### Criteria for a good requirement (checklist for each requirement and for the set)

*pages 17-18 | technique: Criteria for a good requirement | operations: quality_check | priority: high*

Good requirements should all follow the same set of criteria no matter the area or description being written about. Check that each requirement is valid against this list. You will find that quite soon you do this automatically whenever you see a requirement.

For each requirement ask the question:

• Is it correct? (asks for something possible, do-able, legal)

• Is it complete? (a complete sentence, as discussed above)

• Is it clear? (unambiguous and not confusing)

• Is it consistent? (not in conflict with other requirements)

• Is it verifiable? (can we determine that the system meets the requirement?)

• Is it traceable? (uniquely identified and can be tracked)

• Is it feasible? (accomplished within cost and schedule) Other criteria to strive for:

• Is the requirement modular and able to standalone? (non complex, non run-on requirements with few and/or references and few external references)

• Does it have a reasonable priority?

• Is it genuinely a user or system requirement? (not a design constraint)

• Is its source shown?

Check the requirements as a set

Next, check the set of requirements as a whole. You need to assess that all the requirements together are realistic, complete, consistent, and concise. These are much tougher questions than those on individual requirements. The only way to be sure they are adequately addressed is for you and the users to have a clear picture in your minds of what the problem is, and for the user requirement structure to reflect that picture accurately. Then you can see when you check over the requirements that they are in fact complete. Questions of consistency and realism make you think about what each requirement implies, and whether that requirement can be fulfilled in the real world, given all the other requirements. As we shall see, good document structure is vital.

Guidelines for writing good requirements

Provided below are some simple guidelines to follow in writing any requirement. For consistency, the example of an aircraft is used throughout. 1. Define one requirement at a time. The pilot shall be able to control the aircraft's angle of climb with one hand. The pilot shall be able to feel the angle of climb from the climb control. 2. Avoid conjunctions (and, or) that make multiple requirements. The navigator shall be able to view the aircraft's position relative to the route's radio beacons. The navigator shall be able to view the aircraft's position estimated by inertial guidance. 3. Avoid let-out clauses (unless, except, if necessary, but). Each cabin crew member shall be provided a rear-facing seat. 4. Use simple direct sentences. The pilot shall be able to view the airspeed. 5. Use a limited (500 word) vocabulary (especially if your audience is international). The airline shall be able to change the aircraft from business to holiday charter use in less than 12 hours. There is no need to use words like reconfigured. 6. Identify the type of user who wants each requirement. The navigator shall be able to... 7. Focus on stating what result is to be provided for that type of user. ...view storm clouds by radar... 8. Define verifiable criteria. ...at least 100 miles ahead.

<!-- chunk {"chunk_id": "ibm_get_it_right::5-chapter-5-writing-user-and-system-requirements::01", "source": "ibm_get_it_right", "section_title": "Chapter 5: Writing user and system requirements / Writing the user requirements / What is a user?", "metadata": {"knowledge_area": "Requirements Engineering: Specification", "technique": "User vs system requirements; testability", "operation": ["quality_check", "module_breakdown", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:19", "parent_section": "Chapter 5: Writing user and system requirements", "decomposition_level": "sub_module", "supports_token_effort": true, "parent_id": "ibm_get_it_right::chapter-5-writing-user-and-system-requirements::parent", "is_parent": false, "intact": false, "token_count": 406}} -->
### Chapter 5: Writing user and system requirements / Writing the user requirements / What is a user?

*pages 19 | technique: User vs system requirements; testability | operations: quality_check, module_breakdown, coding_agent_handoff | priority: high*

User and system requirements differ in what they define and how they define it. User requirements define the results and qualities the user wants; system requirements define what the system must do to achieve this. User requirements are owned by the users, whereas system requirements are owned by the developers.

Writing the user requirements

The main task of a user requirement is to help users express their needs in writing. For an engineer with a technical or software bias, getting into your users' way of thinking is difficult. Typically, technical people come from a range of different professions, but they usually have their own language and concepts. Requirements are hard to formulate exactly and you may need several revisions to get them just right. Start with a draft and sharpen up the wording later. Initially, just aim to get the basic intention down on paper.

What is a user?

The first step is to define the different user types. Each group of users has a unique set of requirements for the system. The first thing to realize, therefore, is that what you hear depends on whom you ask. A user is someone involved in using the system when it is actually working. Using is not restricted to only mean operating a system. Anyone involved in maintaining, interacting with, involved in the approval cycle or even checking safety are all users, but a safety inspector is certainly not a system operator. Examples of users are:

• An order entry clerk

• A shipping and handling clerk

• A salesperson

• A department supervisor responsible for order approval and of course the customer who places the order

<!-- chunk {"chunk_id": "ibm_get_it_right::5-making-requirements-testable-system-requiremen::01", "source": "ibm_get_it_right", "section_title": "Making requirements testable / System Requirements", "metadata": {"knowledge_area": "Requirements Engineering: Specification", "technique": "User vs system requirements; testability", "operation": ["quality_check", "module_breakdown", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:21", "parent_section": "Chapter 5: Writing user and system requirements", "decomposition_level": "sub_module", "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-5-writing-user-and-system-requirements::parent", "is_parent": false, "intact": false, "token_count": 237}} -->
### Making requirements testable / System Requirements

*pages 21 | technique: User vs system requirements; testability | operations: quality_check, module_breakdown, coding_agent_handoff | priority: high*

During the requirements work, you need to plan to make the system testable. The system requirements say what the system must do, but these need to be combined with test criteria so that anyone testing the system knows exactly how to carry out each test. For example, the thrust of a jet engine depends on the air temperature and pressure, so the test of that system requirement is not completely specified without these conditions. The details of the tests can be worked out while the design is being made, but the overall plan for the tests needs to be in place first—so it should be ready with the system requirements.

System Requirements

Description of the problem Abstract solution In user language In developer language Organized by goals Organized by functions in a hierarchy or by objects Subject: a type of user Subject: the system or subsystem Defines what the user gets Defines what the system does Owned by users Owned by developers

<!-- chunk {"chunk_id": "ibm_get_it_right::5-system-requirements-writing-system-requirement::01", "source": "ibm_get_it_right", "section_title": "System requirements / Writing system requirements", "metadata": {"knowledge_area": "Requirements Engineering: Specification", "technique": "User vs system requirements; testability", "operation": ["quality_check", "module_breakdown", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:19-21", "parent_section": "Chapter 5: Writing user and system requirements", "decomposition_level": "sub_module", "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-5-writing-user-and-system-requirements::parent", "is_parent": false, "intact": false, "token_count": 616}} -->
### System requirements / Writing system requirements

*pages 19-21 | technique: User vs system requirements; testability | operations: quality_check, module_breakdown, coding_agent_handoff | priority: high*

System requirements define what a future system must do. In this sense they differ from user requirements because they talk about the end product, not just the results that are needed. The system requirements must define how the system has to interface with the systems around it. System requirements provide an abstract model that shows that they solve every part of the problem, so they must all trace back to the user requirements, which made them necessary. Systems for businesses of all kinds have to work within limits of safety, performance, reliability, or whatever else is important to the business. Constraints are just as important as actual system functions. What it must not do is as important as what it must do.

Writing system requirements

You can look at system requirements in much the same way as you do user requirements—they say in writing what a system must do to meet the needs of its users. The big difference is that the system requirements define the system in abstract, sometimes dynamic terms. The user requirements just look at the problem; the system requirements look at the solution and commit to specific technologies while still leaving space for designers to work. System requirements define the system without going into the detail of design. Eventually the designers will come up with just one particular solution, which is their job. Your job in specifying the system is to make clear to the designers whether any particular solution would be acceptable. To start designing unintentionally is all too easy because it is more comfortable to be definite than to leave choices open. Just as you make each user requirement begin with a kind of user who wanted that particular result, so you make each system requirement refer to a specific function. For example: The order entry system shall provide the ship date of ordered items. It is then easy for the order entry designers to select only their requirements to work on; not distracted by requirements of other subsystems. Another distinction of system requirements is that they are not the start of your project. You already have some user requirements, which state what is wanted. You need to show that the system requirements completely satisfy the user requirements. To do this, trace between the two documents so that it is clear where each item comes from, and that it is sufficient for its purpose.

The table below distinguishes between user and system requirements.

<!-- chunk {"chunk_id": "ibm_get_it_right::7-organizing-requirements-in-practice-defining-t::01", "source": "ibm_get_it_right", "section_title": "Organizing requirements in practice / Defining the scope", "metadata": {"knowledge_area": "Requirements Engineering: Organization", "technique": "Organizing requirements (structure, scope, priorities)", "operation": ["prioritization", "modularization", "module_breakdown", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:30-31", "parent_section": "Chapter 7: Organizing requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "ibm_get_it_right::chapter-7-organizing-requirements::parent", "is_parent": false, "intact": false, "token_count": 571}} -->
### Organizing requirements in practice / Defining the scope

*pages 30-31 | technique: Organizing requirements (structure, scope, priorities) | operations: prioritization, modularization, module_breakdown, work_breakdown_structure | priority: high*

The following example shows you one way to organize your document.

Work out a complete scenario-like heading structure (top two levels, as illustrated) for the capabilities chapter of the user requirements document for a passenger aircraft.

Defining the scope

Projects only succeed when they know what they must accomplish. It is vital to define exactly what your system does and does not have to cover, from the start. System scope is like a hole, perhaps defined by what it is not, rather than what it is.

A clear view about what to include is critical. All too often there is confusion about whether something is in or out of a system. For example, users may have legitimate requirements that are impossible to meet in the time available or too expensive for the customer's pocket. So the system's scope has to be cut down to ensure success.

The scope of any system is defined by negotiation between the customer, who states what is needed from a business perspective, and the developer, who says what is practical. Technical users always want more than the customer is willing to pay for. Make sure you know who has the final say on system scope.

The best approach to scoping is for the customer to state up-front what is needed, even before the requirements are collected. Of course, the customer must never stop users from asking for what they want, even if it is slightly out-of-scope. That does not mean that those requirements will necessarily be implemented. Keep them, but mark them as to be implemented later—in other words, give them a priority. This is far better than deleting requirements, only to have them re-introduced and re-argued at the next review meeting.

Sometimes a system has to be limited in scope because a requirement cannot be met with the available budget. The first rule here is not to despair. Developers can often suggest simpler alternatives that will do 80% of what the users wanted. Once the customer has made clear how much can be afforded, developers and users can sit down with the requirements and work out how to get as much as possible done within the budget. They may well be able to implement several of the to be implemented later requirements in a modified form. It is vital that you agree upon any such compromises in advance.

<!-- chunk {"chunk_id": "ibm_get_it_right::7-putting-the-requirements-in-the-right-place::01", "source": "ibm_get_it_right", "section_title": "Putting the requirements in the right place", "metadata": {"knowledge_area": "Requirements Engineering: Organization", "technique": "Organizing requirements (structure, scope, priorities)", "operation": ["prioritization", "modularization", "module_breakdown", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:31", "parent_section": "Chapter 7: Organizing requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "ibm_get_it_right::chapter-7-organizing-requirements::parent", "is_parent": false, "intact": false, "token_count": 186}} -->
### Putting the requirements in the right place

*pages 31 | technique: Organizing requirements (structure, scope, priorities) | operations: prioritization, modularization, module_breakdown, work_breakdown_structure | priority: high*

After collecting user requirements from different sources, you need to sort them out so that they make sense and can be understood when taken as a whole. The most natural way to make the document do this is to arrange requirements around a basic sequence of goals which deliver what users want, enhanced with extra sequences to cope with exceptions. You'll know you have the structure right when users of any type instantly see how their part fits into the whole thing. Identify where each requirement fits into the structure and put it there. This task demands that you view the structure as a hierarchy, not just as a list or table. If there is still no appropriate section for a requirement, create one and agree on changes with the users.

<!-- chunk {"chunk_id": "ibm_get_it_right::7-you-need-structure-as-well-as-text::01", "source": "ibm_get_it_right", "section_title": "You need structure as well as text", "metadata": {"knowledge_area": "Requirements Engineering: Organization", "technique": "Organizing requirements (structure, scope, priorities)", "operation": ["prioritization", "modularization", "module_breakdown", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:29", "parent_section": "Chapter 7: Organizing requirements", "decomposition_level": null, "supports_token_effort": true, "parent_id": "ibm_get_it_right::chapter-7-organizing-requirements::parent", "is_parent": false, "intact": false, "token_count": 448}} -->
### You need structure as well as text

*pages 29 | technique: Organizing requirements (structure, scope, priorities) | operations: prioritization, modularization, module_breakdown, work_breakdown_structure | priority: high*

A medium-sized project typically demands hundreds of requirements. Readers can only understand these fully when the requirements document is organized logically. The best structure for user requirements follows the natural patterns of use, structured like a scenario or use case. Everyday language is the only medium that users and developers share. Everyone can immediately understand requirements so written; therefore you might think writing in plain language would be the ideal way to define user needs. But simple text isn't good at showing how different user needs fit together. After all, you want to make a system, not a mass of unrelated functions. So, you need to make a structure that will organize the requirements. The structure must give readers insight into the text. A good structure shows the requirements at different levels of detail and allows readers to focus on one section at a time. The users have to understand and dominate the user requirements, whoever wrote them. A combination of textual requirements and a scenario-like structure of section headings is very effective. This can be supplemented if you use simple diagrams. Diagrams must be easy for users to understand. Most kinds of engineering diagrams are not suitable for non-technical users. Dataflow analysis creates hundreds of diagrams, so users feel lost, and they give up. Flowcharts can get big, losing users in a mass of detail. The goal is to show users just one simple structure, but also allow for any amount of detail. To do this, arrange what users need under chapter headings. Users can then see the whole pattern before diving into the details. You probably need three levels of headings to organize the requirements. Try not to use many more than that. Your structure should explain itself.

<!-- chunk {"chunk_id": "ibm_get_it_right::8-chapter-8-requirements-aids-for-analysis-statu::01", "source": "ibm_get_it_right", "section_title": "Chapter 8: Requirements: Aids for Analysis / Status information is essential / Analysis made simple", "metadata": {"knowledge_area": "Requirements Engineering: Analysis", "technique": "Requirements status & analysis aids", "operation": ["effort_estimation", "prioritization", "quality_check"], "priority_for_agent": "medium", "page_range": "pdf:33-34", "parent_section": "Chapter 8: Requirements: Aids for Analysis", "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 654}} -->
### Chapter 8: Requirements: Aids for Analysis / Status information is essential / Analysis made simple

*pages 33-34 | technique: Requirements status & analysis aids | operations: effort_estimation, prioritization, quality_check | priority: medium*

One of the key benefits of having requirements is that you can view and manage the system without having it physically built. This is especially important in software-intensive projects. Two key uses of the body of requirements are to make engineering decisions and to manage the project.

Status information is essential

Up to now, this book has described requirements as if they were just pieces of text, probably single sentences containing the word shall and as few other words as possible. This is fine as far as it goes, but it is not the whole story. Each requirement consists of attributes, or status values, as well as text. Here's a checklist of actions to enable people on your project to track the source and status of your requirements. The values attached to each requirement are most easily handled with a requirements tool.

• Record the source or who suggested the requirement (also record when it was created and any rationale along with the original text).

• Record how far the requirement is towards being accepted (proposed, reviewed, accepted, rejected, to be modified).

• Record how urgently the requirement is wanted (mandatory, useful, optional, luxury).

• Record the requirement's priority in the development of any future system (date, version, or release number).

• Identify how the requirement will be verified (test, simulation, inspection, analysis).

• Record any other constraint or related information (safety, performance, or reliability attributes).

• Record any questions against the requirement (comments, action items or recommended changes).

Analysis made simple

As you can see, a wealth of information can be captured in addition to just the narrative requirement. Once this information is captured, questions concerning the status of the project can be answered.

• Show all the high priority requirements from the pilot on the flight control sub-system. Priority = High User = Pilot Subsystem = Flight Control

• Show those mandatory requirements in this release or version of the product. Urgency = Mandatory Release = 1.0

• Show all the requirements the maintainers proposed that could affect safety and performance. User = Maintainer Requirement Status = Proposed Related Constraints = Safety , Performance There is no limit to the power of this kind of structured analysis. Without requirements, the project may still ask some of these questions but the answers might not be based on the same data, or yield consistent results. A word of warning as well, be careful of using more attributes than you have time to maintain. The result is often out-of-date data.

<!-- chunk {"chunk_id": "ibm_get_it_right::9-chapter-9-reviews-the-review-process::01", "source": "ibm_get_it_right", "section_title": "Chapter 9: Reviews / The review process", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Requirement reviews", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:35-36", "parent_section": "Chapter 9: Reviews", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-9-reviews::parent", "is_parent": false, "intact": false, "token_count": 408}} -->
### Chapter 9: Reviews / The review process

*pages 35-36 | technique: Requirement reviews | operations: quality_check | priority: medium*

Reviews are meant to discover problems early enough to solve them quickly and cheaply. Reviews can be informal—showing draft documents to your colleagues, or correcting an outline structure. These informal reviews are excellent for getting the right structure and removing obvious mistakes. Formal reviews are more wide-ranging and expensive. They start with careful preparation, so that comments are organized in time for the formal meeting. The meeting itself produces decisions on all review items. After the meeting, the review actions must be pursued to completion.

The review process

The review process involves three main steps:

• collecting review comments from all stakeholders

• deciding what to do about the comments, usually by agreeing to changes to the requirements

• making the agreed upon changes to the document Only the middle stage happens in the review meeting. Getting all the participants or stakeholders together in a meeting is expensive, so perform as much work as possible beforehand. The stakeholders should review the document on their own time before the meeting, writing comments and sending them in to the review organizer. The organizer has an intense job, collecting and sorting all the comments to ensure the meeting runs smoothly. The purpose of the meeting is to make decisions on the review suggestions, which are available in advance to everyone.

The job of editing the requirements document or taking any other action (such as finding out extra information) is done as soon as possible after the meeting. The following example shows the structure of requirements for holding a review.

<!-- chunk {"chunk_id": "ibm_get_it_right::9-golden-rules-for-reviewing::01", "source": "ibm_get_it_right", "section_title": "Golden rules for reviewing:", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Requirement reviews", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:37", "parent_section": "Chapter 9: Reviews", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-9-reviews::parent", "is_parent": false, "intact": false, "token_count": 381}} -->
### Golden rules for reviewing:

*pages 37 | technique: Requirement reviews | operations: quality_check | priority: medium*

1. Encourage criticism—remember that people are improving the document, not criticizing you. Even the harshest criticism often contains a grain of truth. 2. A few specific people make the best reviewers, time and again. Cultivate them and make sure they have time allocated for the work. 3. It's not over until the corrections have been made and agreed upon. Allocate the available time sensibly so that you cover all suggestions. Only three decision outcomes are allowed: accept, reject, and accept with modifications. Try to make about 30 decisions per hour. You don't have to be nice to be a good reviewer—in fact it might help if you are not! 4. Reviews are great for making small decisions, but useless where a large amount of work is required. Get the structure of the document right before the review meeting, and then all the change suggestions can easily be accommodated. 5. Work hard to minimize inter-relationships and make the requirements easy for people to understand. To review any individual requirement in a document, people have to understand the whole set of requirements, and the inter-relationships between them. 800-page specifications can destroy a project because they are simply impossible to read. 6. Reviews are expensive because they tie up so many people, so aim to get everything right in a single formal review. Small-scale reviews and inspections with your local colleagues can happen anytime. Continue with these until you are sure that passing the formal review will be just a formality.

<!-- chunk {"chunk_id": "ibm_get_it_right::9-the-review-meeting-capturing-the-suggestions-m::01", "source": "ibm_get_it_right", "section_title": "The review meeting / Capturing the suggestions / Make the necessary changes", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Requirement reviews", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:36-37", "parent_section": "Chapter 9: Reviews", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-9-reviews::parent", "is_parent": false, "intact": false, "token_count": 465}} -->
### The review meeting / Capturing the suggestions / Make the necessary changes

*pages 36-37 | technique: Requirement reviews | operations: quality_check | priority: medium*

The review meeting aims to improve the quality of requirements. In reviewing, focus the maximum amount of intelligence onto a document to get it as close as possible to telling the developers exactly what users want. Reviewing needs to be treated as an opportunity to improve the state of the program to get the best results. Different participants have their own intentions; such as to make their own lives as convenient as possible, or to get their own requirements satisfied regardless of the impact on everybody else. This is why reviews must involve everybody with an interest in the problem, and why a leader must be in control of the proceedings. Remember— take the attitude that every suggestion is a gift.

Capturing the suggestions

First, the requirements have to be frozen. Keep an exact record of the version number and date of everything you send out to reviewers, and keep a reference copy in your project library. Make a backup of the review documents on a disk or tape. For small informal developments, reviewers can write over (identical) printed copies of the document and send them back in. But for bigger projects, it is better to suggest changes on a specific form. Collect all the suggestions, and sort them into the order of the document. Where several people have made the same point, staple the suggestions together so that they are handled as one.

Make the necessary changes

After the review, plan to step through the suggestions, deciding whether to accept or reject them. Document all your decisions as you go along. If more work is needed before a decision can be reached, allocate some time for that work. Be sure to address all the decisions and have them implemented in an updated version of the requirements document. Publish minutes that identify the suggestions and decisions, and provide the disposition of the actions.

<!-- chunk {"chunk_id": "ibm_get_it_right::a-avoid-mixing-different-kinds-of-requirements-d::01", "source": "ibm_get_it_right", "section_title": "Avoid mixing different kinds of requirements / Do not speculate / Do not play on ambiguous requirements", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Writing pitfalls to avoid", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:45", "parent_section": "Chapter A: Appendix: Writing pitfalls to avoid", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-a-appendix-writing-pitfalls-to-avoid::parent", "is_parent": false, "intact": false, "token_count": 412}} -->
### Avoid mixing different kinds of requirements / Do not speculate / Do not play on ambiguous requirements

*pages 45 | technique: Writing pitfalls to avoid | operations: quality_check | priority: medium*

The user requirements form a complete model of what users want. They need to be organized coherently to show gaps and overlaps. The same applies to system requirements—form a complete functional model of the proposed system. A quick road to confusion is to mix up requirements for users, systems, and how the system should be designed, tested, or installed. Danger signs are any references to system, design, testing, or installation. Example: The user shall be able to view the currently selected channel number which shall be displayed in 14pt Swiss type on an LCD panel tested to Federal Regulation Standard 567-89 and mounted with shockproof rubber washers.

Do not speculate

Requirements are part of a contract between customer and developer. There is no room for wish lists—general terms about things that somebody probably wants. Danger signs include vagueness about which type of user is speaking, and generalization words: usually, generally, often, normally, typically. Example: Users normally require early indication of intrusion into the system.

Do not play on ambiguous requirements

Some constructions (such as the use of or and unless in requirements) allow different groups of readers to understand different things from the same wording. Developers could use this technique deliberately, so as to postpone, until too late, any possibility of the customer's asking for what was truly wanted. This is dangerous and could easily backfire. The only approach that works is for developers to make requirements as clear as possible, and for all stakeholders to co-operate. In the long run, project success is in everybody's interest.

<!-- chunk {"chunk_id": "ibm_get_it_right::a-chapter-a-appendix-writing-pitfalls-to-avoid-a::01", "source": "ibm_get_it_right", "section_title": "Chapter A: Appendix: Writing pitfalls to avoid / Avoid ambiguity / Don't make multiple requirements", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Writing pitfalls to avoid", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:43", "parent_section": "Chapter A: Appendix: Writing pitfalls to avoid", "decomposition_level": null, "supports_token_effort": true, "parent_id": "ibm_get_it_right::chapter-a-appendix-writing-pitfalls-to-avoid::parent", "is_parent": false, "intact": false, "token_count": 422}} -->
### Chapter A: Appendix: Writing pitfalls to avoid / Avoid ambiguity / Don't make multiple requirements

*pages 43 | technique: Writing pitfalls to avoid | operations: quality_check | priority: medium*

Listed below are some pitfalls to avoid in defining and writing requirements. In some senses they are an inverse of the definition of writing good requirements. In other cases showing examples of what not to do can help explain better.

Avoid ambiguity

Avoidance of ambiguity is one of the subtlest and most difficult issues in writing requirements. Try to write as clearly and explicitly as possible. Remember if this is carried too far, the text becomes dull and unreadable—and therefore cannot be improved by other people. Although this book emphasizes structured written expression of requirements, informal text, diagrams, conversations, and phone calls are excellent ways of removing ambiguity. Dangerous ambiguities can be caused by the word for, and also by many more subtle errors. Example: The same subsystem shall also be able to generate a visible or audible caution/warning signal for the attention of the co-pilot or navigator. Which subsystem? Is the signal to be visible, audible, or both? Is it both caution and warning, just caution, or just warning? Is it for both the co-pilot and the navigator, or just one of them? If just one of them, which one and under what conditions?

Don't make multiple requirements

Requirements which contain conjunctions (words that join sentences together) are dangerous. Problems arise when readers try to puzzle out which part applies, especially if the different clauses seem to conflict, or if the individual parts apply separately. Dangerous conjunctions include and, or, with, also. Example: The battery low warning lamp shall light up when the voltage drops below 3.6 Volts— and the current workspace or input data shall be saved.

<!-- chunk {"chunk_id": "ibm_get_it_right::a-do-not-use-vague-undefinable-terms-do-not-expr::01", "source": "ibm_get_it_right", "section_title": "Do not use vague undefinable terms / Do not express possibilities / Avoid wishful thinking", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Writing pitfalls to avoid", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:45-46", "parent_section": "Chapter A: Appendix: Writing pitfalls to avoid", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-a-appendix-writing-pitfalls-to-avoid::parent", "is_parent": false, "intact": false, "token_count": 322}} -->
### Do not use vague undefinable terms / Do not express possibilities / Avoid wishful thinking

*pages 45-46 | technique: Writing pitfalls to avoid | operations: quality_check | priority: medium*

Many words used informally to indicate system quality are too vague for use in requirements. Vague terms include: user-friendly, versatile, flexible, approximately, as possible.

Requirements using these terms are unverifiable because there is no definite test to show whether the system has the indicated property. Examples: The print dialog shall be versatile and user-friendly. The OK status indicator lamp shall be illuminated as soon as possible after the system self-check is completed.

Do not express possibilities

Suggestions that are not explicitly stated as requirements are invariably ignored by developers. Possible options are indicated with terms such as: may, might, should, ought, could, perhaps, probably. Example: The reception subsystem probably ought to be powerful enough to receive a signal inside a steel-framed building.

Avoid wishful thinking

Engineering is a real-world activity. No system or component is perfect. Wishful thinking means asking for the impossible. Wishful terms include: 100% reliable; Safe; Handle all unexpected failures; Please all users; Run on all platforms; Never fail; Upgradeable to all future situations. Examples: The gearbox shall be 100% safe in normal operation. The network shall handle all unexpected errors without crashing.

<!-- chunk {"chunk_id": "ibm_get_it_right::a-never-build-in-let-out-or-escape-clauses-don-t::01", "source": "ibm_get_it_right", "section_title": "Never build in let-out or escape clauses / Don't ramble / Refrain from designing the system", "metadata": {"knowledge_area": "Requirements Engineering: Quality", "technique": "Writing pitfalls to avoid", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:44", "parent_section": "Chapter A: Appendix: Writing pitfalls to avoid", "decomposition_level": null, "supports_token_effort": true, "parent_id": "ibm_get_it_right::chapter-a-appendix-writing-pitfalls-to-avoid::parent", "is_parent": false, "intact": false, "token_count": 464}} -->
### Never build in let-out or escape clauses / Don't ramble / Refrain from designing the system

*pages 44 | technique: Writing pitfalls to avoid | operations: quality_check | priority: medium*

Requirements which contain let-outs or escapes are dangerous. They look as though they are asking for something definite, but at the last moment they back down and allow for other options. Problems arise when the requirements are to be tested, and someone has to decide what (if anything) could prove the requirement was not met. Dangerous let-outs include: if, when, but, except, unless, although. Examples: The forward passenger doors shall open automatically when the aircraft has halted— except when the rear ramp is deployed. The fire alarm shall always be sounded when smoke is detected— unless the alarm is being tested or the engineer has suppressed the alarm. (This is a truly dangerous requirement!)

Don't ramble

Long rambling sentences, especially when combined with arcane language, references to unreachable documents, and other defects of writing, quickly lead to confusion and error. Example: Provided that the designated input signals from the specified devices are received in the correct order where the system is able to differentiate the designators— the output signal shall comply with the required framework of section 3.1.5 to indicate the desired input state.

Refrain from designing the system

Requirements specify the design envelope, and if we supply too much detail we start to design the system. Going too far is tempting for designers, especially when they come to their favorite bits. Danger signs include names of components, materials, software objects/procedures, and database fields. Example: The antenna shall be capable of receiving FM signals— using a copper core with nylon covering and a waterproof hardened rubber shield. Specifying design rather than actual need increases the cost of systems by placing needless constraints on development and manufacture. Often knowing why is much better than knowing what.

<!-- chunk {"chunk_id": "ibm_get_it_right::b-chapter-b-appendix-list-of-possible-constraint::01", "source": "ibm_get_it_right", "section_title": "Chapter B: Appendix: List of possible constraints / Performance requirements / Interface requirements", "metadata": {"knowledge_area": "Requirements Engineering: Constraints", "technique": "Constraint categories (non-functional)", "operation": ["quality_check", "modularization", "module_breakdown"], "priority_for_agent": "medium", "page_range": "pdf:47", "parent_section": "Chapter B: Appendix: List of possible constraints", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-b-appendix-list-of-possible-constraints::parent", "is_parent": false, "intact": false, "token_count": 430}} -->
### Chapter B: Appendix: List of possible constraints / Performance requirements / Interface requirements

*pages 47 | technique: Constraint categories (non-functional) | operations: quality_check, modularization, module_breakdown | priority: medium*

Many requirements are not functions, but qualities of behavior that users want. In this way they constrain the system within acceptable operational bounds. These constraints are also referred to as non-functional requirements—again, because they do not specify functions of the systems. Examples of the most common and important non-functional requirements include performance, interface, safety, and a group referred to as the ilities (reliability, availability, maintainability, portability, and others). Provided below is a list of some constraints and a brief definition of each. Your system may have other constraints resulting for the uniqueness of your problem area. Do not hesitate to define new and specific constraints. Two general guidelines about constraints: 1. They are best linked to a functional requirement. 2. Group them together in your information model or document to review and evaluate them together.

Performance requirements

Performance requirements typically quantify the operational value of other requirements. Performance requirements are often a numeric value assigned to the requirement, or even more typically have a relationship between two or more requirements. Make sure they are visualized together and that the end-to-end performance constraints apply to the whole system. Examples of performance requirements include calls per hour, response time, flight range, and number of fixes.

Interface requirements

Interface requirements in a User or System requirements document usually means a wholly external companion or co-operating system. In this case an interface requirement should specify only two end points and specify the purpose and what the payload across the interface is.

<!-- chunk {"chunk_id": "ibm_get_it_right::b-maintainability-availability::01", "source": "ibm_get_it_right", "section_title": "Maintainability / Availability", "metadata": {"knowledge_area": "Requirements Engineering: Constraints", "technique": "Constraint categories (non-functional)", "operation": ["quality_check", "modularization", "module_breakdown"], "priority_for_agent": "medium", "page_range": "pdf:48-49", "parent_section": "Chapter B: Appendix: List of possible constraints", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-b-appendix-list-of-possible-constraints::parent", "is_parent": false, "intact": false, "token_count": 179}} -->
### Maintainability / Availability

*pages 48-49 | technique: Constraint categories (non-functional) | operations: quality_check, modularization, module_breakdown | priority: medium*

Description of the system's maintenance requirements should be specified. Types and level of maintenance (User, Level 1, Field, preventative, and manufacture) should be defined as well as distribution method for updates, who will perform the maintenance, and any documentation required (related to documentation requirements). Others include time between repairs, time to repair, and any warranty information.

Availability

Length of time the system should be ready for use is in-service, or operational. Often specified as a percentage of time during a given interval. Can also specify or point to what actions to take if the time or percentage drops below that level (call maintenance, issue a report, and so on).

<!-- chunk {"chunk_id": "ibm_get_it_right::b-safety-requirements-training-requirements-docu::01", "source": "ibm_get_it_right", "section_title": "Safety requirements / Training requirements / Documentation requirements / Reliability / Portability", "metadata": {"knowledge_area": "Requirements Engineering: Constraints", "technique": "Constraint categories (non-functional)", "operation": ["quality_check", "modularization", "module_breakdown"], "priority_for_agent": "medium", "page_range": "pdf:47-48", "parent_section": "Chapter B: Appendix: List of possible constraints", "decomposition_level": null, "supports_token_effort": false, "parent_id": "ibm_get_it_right::chapter-b-appendix-list-of-possible-constraints::parent", "is_parent": false, "intact": false, "token_count": 482}} -->
### Safety requirements / Training requirements / Documentation requirements / Reliability / Portability

*pages 47-48 | technique: Constraint categories (non-functional) | operations: quality_check, modularization, module_breakdown | priority: medium*

Safety requirements define those qualities the system must have to ensure safety of the system. These include rounded edges, grounding, hazardous materials, noise levels, and all the hazards and faults that could threaten safety. Define safety requirements by analyzing the functions, and later the design, of a system to consider how likely each hazard is, what can be done to reduce it to an acceptable level, and what to do if a breach of safety occurs.

Training requirements

Training is often an issue in large systems as a good number of people must be trained, retrained, and perhaps certified. Training requirements should specify the type and location of training (embedded, classroom, individual, and field), desired length of training (hours, days, and weeks) and type of people to be trained. State any pre-requisites or start-of-training criteria the system might place on those trained.

Documentation requirements

Most systems require a large amount of documentation upon system delivery. Types of documents, such as user manuals, installation guides, training material (related to training requirements), and maintenance manuals are some examples. Guidelines on length of documents, reading level, format, and medium (paper, CD, or Web-Based) may also be specified.

Reliability

How long must the system function under normal and abnormal conditions? Minimum times (minutes, hours, days) should be specified as to how long the system should operate before incurring downtime, reboots, or going off-line.

Portability

Defines the desired level of system portability to other platforms, usually in terms of percentage of code to be rewritten in order for the software to run on another system. Portability requirements can also mean requirements for different methods of transportability (rail, air, truck or ship) and any such consideration like fuel level, max wind speed protection, shake, rattle, and roll.

<!-- chunk {"chunk_id": "ibm_get_it_right::c-breaking-down-requirements-goal-key-steps-deco::01", "source": "ibm_get_it_right", "section_title": "Breaking down requirements: goal, key steps, decomposition, relationships, example", "metadata": {"knowledge_area": "Requirements Engineering: Decomposition", "technique": "Requirement breakdown (goal -> key steps -> sub-steps)", "operation": ["effort_estimation", "modularization", "module_breakdown", "subtask_decomposition", "functional_decomposition", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:51-53", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": true, "token_count": 1144}} -->
### Breaking down requirements: goal, key steps, decomposition, relationships, example

*pages 51-53 | technique: Requirement breakdown (goal -> key steps -> sub-steps) | operations: effort_estimation, modularization, module_breakdown, subtask_decomposition, functional_decomposition, work_breakdown_structure | priority: high*

Part of defining a good set of requirements is in breaking a high-level activity or function down into smaller steps or sub-functions. This part of getting it right means the following: 1. Set the main goal. 2. Define the key steps. 3. Decompose or break them down into smaller steps. 4. Relate any links between smaller steps or other requirements.

The goal

First, identify the goal for the whole problem. This is simple if you begin with the word to, as this gets you thinking about a single action or mission. For example, the goal for a transportation enterprise is to get the goods delivered. The goal for an accounting office is to get payment for the company's products.

Key steps

Next, write down the short sequence of key steps that you must take, to achieve the goal. You may be able to do this directly with the help of some users. Starting at the end (having reached the goal) and working backwards is the easiest approach. For example:

• To get payment into your company's account, you have to pay in the customer's checks.

• To get the checks, you have to send out invoices to the customers.

• To send the invoices, you obviously have to work out what they owe you.

• To work out ... You can see why it helps to work backwards a step at a time, because the answer, for each small step, is usually simple. Organizing the user requirements into a time sequence (or operational scenario) works well. For a first cut, the key results needed by users form a single normal business sequence: a clear flow from first to last. You can step through the structure like a scenario, and quickly detect gaps and duplication. Later, you will add other sequences, such as abnormal behavior or exception handling. These will build more structure around the first-cut sequence. For example, you can expect emergency actions to branch off from the sequence of normal actions.

Decompose or break down into even smaller steps

Once the high-level steps to achieving the goals are agreed upon, decompose each step into the smaller steps needed to reach its goal, and again check out your understanding with the users. If progress towards the goal is built up in stages, the final step to reaching the goal is similar to the goal itself. Conversely, sometimes several goals can be worked on simultaneously. For example, to respond to a major incident, three sub-goals can be worked on in parallel, and none of them resemble the goal. Some steps may involve plenty of work. Calculating the invoiced amount for an important customer may mean keeping a complete database covering orders, previous payments, discounts, state taxes, delivery charges, credit notes, and much more. So you can repeat the process just explained, breaking each step down as if it were the goal. The steps leading to a goal are usually simple for users to identify. See how much easier it is to understand the problem when it is arranged in order! Structure makes it easy to see what is there—and what is missing. Make the structure easier to understand by:

• emphasizing the sequences with numbered headings

• choosing larger type for the higher-level headings

• indenting the headings differently from the text

Define any relationships

One of the main by-products of decomposition is the relationship between other requirements as we break them down. Make sure you take time to understand and capture each of these relationships, as they will be extremely valuable later on.

An example

To illustrate this, the following example shows a simple patient aid system. Start with the top-level goal—the end result that the user actually wants from using the system—to help the patient recover. Then define the steps or subclass leading to that goal. Review the set of results that these high-level goals provide: are they what the users actually want? In the illustration, the results are that the patient's call is received, the aid needed by the patient is defined, the patient is taken to a hospital, and the defined medical aid is supplied to the patient. Together, these results plainly do achieve the top-level goal, which is to help the patient recover. How each of the results is to be achieved is not yet defined; but fortunately, even without that knowledge, users can agree with—or correct your understanding of—the goals. Using this approach, you can therefore be sure at every stage that the requirements are correct.

To prepare to treat patients in a major incident:

• Summon backup medical staff to hospital.

• Prepare casualty department.

• Summon backup ambulances to incident.

<!-- chunk {"chunk_id": "ibm_get_it_right::d-chapter-d-appendix-attributes-examples-of-attr::01", "source": "ibm_get_it_right", "section_title": "Chapter D: Appendix: Attributes / Examples of attributes", "metadata": {"knowledge_area": "Requirements Engineering: Attributes", "technique": "Requirement attributes (priority, difficulty, allocation)", "operation": ["impact_scoring", "effort_estimation", "prioritization", "coding_agent_handoff"], "priority_for_agent": "high", "page_range": "pdf:55-56", "parent_section": "Chapter D: Appendix: Attributes", "decomposition_level": "sub_task", "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 651}} -->
### Chapter D: Appendix: Attributes / Examples of attributes

*pages 55-56 | technique: Requirement attributes (priority, difficulty, allocation) | operations: impact_scoring, effort_estimation, prioritization, coding_agent_handoff | priority: high*

Attributes are a very important source of requirements information. Just as every person has attributes (age, hair color, gender), each requirement has a source, a relative importance, and time it was created. Attributes not only extend the meaning of each requirement; if created properly, they can yield significant information about the state of the system. Just as a query can be made on all men with brown hair over age 30 given our human example, queries on the status of requirements can be made such as all high-priority requirements from the customer in the last 30 days.

Examples of attributes

Listed below is a partial list of some common attributes and a brief description of their meaning. Some attributes are best described as a number, date, boolean (true or false) or a text field for entering free format comments. Other attributes can be expressed as lists. For instance, priority type is a list of high, medium, and low; Weekday is a list which includes Monday, Tuesday, and so on. Source: —Person, document or other origin of a given requirement, useful in determining whom to call for questions or whether the requirement needs to be grouped by persons making the demands. Priority: —Statement of relative importance of the requirement, either to the system (mandatory, critical, optional) or to other requirements (high, medium, low). It is good to track the mandatory or high as an indication of how well the system will meet the greatest needs or for metrics concerning compliance. Assigned to: —Who in the organization is responsible for making sure the requirement is met (person's name or organizational name). Comments: —Reviewer's or writer's comments on a requirement. Difficulty: —An indication of the level of effort needed or how hard it will be to implement the requirement (high, medium, low). Status: —Degree of completeness (completed, partial, not started). Risk: —Confidence measure on the likelihood of meeting (or not meeting) a requirement. Could be high, medium, low or one through ten. Due By: —Date the requirement must be provided. Method of verification: —Qualification type to be used to verify that a requirement has been met: analysis, demonstration, inspection, test, and walkthrough.

Level of test: —Describes the verification lifecycle stage at which the requirement is determined to be met: unit test, component, system or product. Subsystem allocation: —Name of system or subsystem a requirement is to be assigned to (flight control module, wing assembly, passenger cabin). Test number: —Identification of a test or other method of verification.

<!-- chunk {"chunk_id": "ibm_get_it_right::f-chapter-f-appendix-typical-requirements-proble::01", "source": "ibm_get_it_right", "section_title": "Chapter F: Appendix: Typical requirements problems / Top 10 requirements problems / How not to arrange your requirements / Nightmare requirements / Common problems with structure / Solution", "metadata": {"knowledge_area": "Requirements Engineering: Organization", "technique": "Organizing requirements (structure, scope, priorities)", "operation": ["prioritization", "modularization", "module_breakdown", "work_breakdown_structure"], "priority_for_agent": "high", "page_range": "pdf:59-62", "parent_section": "Chapter F: Appendix: Typical requirements problems", "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 611}} -->
### Chapter F: Appendix: Typical requirements problems / Top 10 requirements problems / How not to arrange your requirements / Nightmare requirements / Common problems with structure / Solution

*pages 59-62 | technique: Organizing requirements (structure, scope, priorities) | operations: prioritization, modularization, module_breakdown, work_breakdown_structure | priority: high*

Below are some problems commonly found with requirements. Be careful to learn these dangers and avoid them on your project.

Top 10 requirements problems

Any one of the following 10 problems commonly found could seriously affect your project: 1. Design mixed into the requirements 2. Mixture of user and system requirements 3. Methods and plans in the product requirements 4. No clear owner of the requirement 5. No visible means of testing the requirement 6. Customer too passive or too intrusive 7. Lack of structure: repetition or missing requirements 8. Configuration of requirement version not managed 9. Ambiguity, vagueness, poor wording

10. Commitment to impractical set of requirements

How not to arrange your requirements

The following example shows you how not to arrange your requirements.

In the real world, requirements are sometimes organized very confusingly. If you see a document like the one above, you'll know you have some serious work to do. Work out which documents each of the headings should be in. Hint: likely candidates are the User Requirements, System Requirements, Architectural Design, Development Plan, and Maintenance Plan (among others).

Nightmare requirements

Many people can unknowingly find themselves writing contorted and ambiguous requirements. Here are some examples of what can go wrong.

Common problems with structure

Listed below are some common problems that affect requirement structure and suggested solutions.

Solution

All readers need to understand the requirements Write requirements in everyday language

Long list of requirements is impossible to understand Make a simple structure of chapters and sections to group the requirements Requirements don't show what comes first Organize the chapters and sections in time order

Some requirements can be applied simultaneously, or in any order—a sequence is an unnecessarily tight ordering Mark whether sections in the structure are sequences, parallels, or alternatives

The basic sequence of requirements doesn't show what to do if something goes wrong Add a section for each exception, at the place where it could occur in the normal sequence

Some constraints apply to several requirements Use a requirements tool to link them together

Users find it hard to get an overview of the whole document All the above solutions, or — Add a simple diagram — Write an overview — Find out why they find it hard and restructure the document

---

<!-- document {"source": "iiba_core_standard", "file": "4. International Institute of Business Analysis Standards.pdf"} -->
## IIBA Business Analysis Standard

Source: `iiba_core_standard`, original file: `docs/requirement-analysis/4. International Institute of Business Analysis Standards.pdf`

<!-- chunk {"chunk_id": "iiba_core_standard::1-5-1-5-requirements-classification-schema::01", "source": "iiba_core_standard", "section_title": "1.5 Requirements Classification Schema", "metadata": {"knowledge_area": "Business Analysis Key Concepts", "technique": "Requirements Classification Schema (business/stakeholder/solution/transition)", "operation": ["impact_scoring", "quality_check", "modularization", "module_breakdown"], "priority_for_agent": "high", "page_range": "pdf:14", "parent_section": "1 Business Analysis Key Concepts", "decomposition_level": "high_level", "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": true, "token_count": 413}} -->
### 1.5 Requirements Classification Schema

*pages 14 | technique: Requirements Classification Schema (business/stakeholder/solution/transition) | operations: impact_scoring, quality_check, modularization, module_breakdown | priority: high*

For the purposes of the BABOK Guide. the following classification schema describes requirements:

• Business requirements: statements of goals, objectives, and outcomes that describe why a change has been initiated. They can apply to the whole of an enterprise, a business area, or a specific initiative.

• Stakeholder requirements: describe the needs of stakeholders that must be met in order to achieve the business requirements. They may serve as a bridge between business and solution requirements.

• Solution requirements: describe the capabilities and qualities of a solution that meets the stakeholder requirements. They provide the appropriate level of detail to allow for the development and implementation of the soluti on. Solution requirements can be divided into two sub-categories:

• functional requirements: describe the capabilities that a solution must have in terms of the behaviour and information that the solution will manage, and

• non-functional requirements or quality of service requirements: do not relate directly to the behaviour of functionality of the solution, but rather describe conditions under which a solution must remain effective or qualities that a solution must have.

• Transition requirements: describe the capabilities that the solution must have and the conditions the solution must meet to facilitate transition from the current state to the future state, but which are not needed once the change is complete. They are differentiated from other requirements types because they are of a temporary nature. Transition requirements address topics such as data conversion, training, and business continuity.

<!-- chunk {"chunk_id": "iiba_core_standard::2-5-requirements-analysis-and-design-definition-::01", "source": "iiba_core_standard", "section_title": "2.5 Requirements Analysis and Design Definition (overview)", "metadata": {"knowledge_area": "Requirements Analysis and Design Definition", "technique": "Requirements Analysis and Design Definition overview", "operation": ["quality_check", "modularization"], "priority_for_agent": "medium", "page_range": "pdf:40-41", "parent_section": "2.5 Requirements Analysis and Design Definition (overview)", "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 547}} -->
### 2.5 Requirements Analysis and Design Definition (overview)

*pages 40-41 | technique: Requirements Analysis and Design Definition overview | operations: quality_check, modularization | priority: medium*

The Requirements Analysis and Design Definition knowledge area describes the tasks that business analysts perform to structure and organize requirements discovered during elicitation activities, specify and model requirements and designs, validate and verify information, identify solution options that meet business needs, and estimate the potential value that could be realized for each solution option. This knowledge areacovers the incremental and iterative activities ranging from the initial concept and exploration of the need through the transformation of those needs into a particular recommended solution.

Both requirements and designs are important tools used by business analysts to define and guide change. The main difference between requirements and designs is in how they are used and by whom. One person's designs may be another person's requirements. Requirements and designs may be either high-level or very detailed based upon what is appropriate to those consuming the information.

The business analyst's role in modelling needs, requirements, designs, and solutions is instrumentalin conducting thoroughanalysis and communicating with other stakeholders. The form, level of detail, and what is being modelled are all dependent on the context, audience, and purpose.

Business analysts analyze the potential value of both requirements and designs. In collaboration withimplementationsubjectmatter experts,businessanalysts define solution options that can be evaluated in order to recommend the best solution option that meets the need and brings the most value.

The Requirements Analysis and Design Definition knowledge area includes the following tasks:

• Specify and Model Requirements

• Verify Requirements

• Validate Requirements

• Define Requirements Architecture

• Define Solution Options

• Analyze Potential Value and Recommend Solution Input

Requirements Information Elicitation Results (any state) Management (any state) Approach

Potential Value Solution Scope Change Strategy

Tasks

Output

Requirements Requirements Requirements (specified and (verified) (validated) modelled)

Requirements Solution Design Options Architecture Recommendation

<!-- chunk {"chunk_id": "iiba_core_standard::7-1-specify-and-model-requirements-7-1::01", "source": "iiba_core_standard", "section_title": "Specify and Model Requirements (7.1)", "metadata": {"knowledge_area": "Requirements Analysis and Design Definition", "technique": "Specify and Model Requirements (7.1)", "operation": ["module_breakdown", "coding_agent_handoff"], "priority_for_agent": "medium", "page_range": "pdf:41-42", "parent_section": "Specify and Model Requirements (7.1)", "decomposition_level": "sub_module", "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": false, "token_count": 169}} -->
### Specify and Model Requirements (7.1)

*pages 41-42 | technique: Specify and Model Requirements (7.1) | operations: module_breakdown, coding_agent_handoff | priority: medium*

Purpose: The purpose of Specify and Model Requirements is to analyze, synthesize, and refine elicitation results into requirements and designs.

Description: Specify and Model Requirements describes a set of requirements or designs in detail using analytical techniques.

Inputs:

• Elicitation Results (any state): modelling can begin with any elicitation result and may lead to the need for more elicitation to clarify or expand upon requirements. Elicitation and modelling may occur sequentially, iteratively, or concurrently.

Outputs:

• Requirements (specified and modelled): any combination of requirements and/or designs in the form of text, matrices, and diagrams.

<!-- chunk {"chunk_id": "iiba_core_standard::7-2-verify-requirements-7-2::01", "source": "iiba_core_standard", "section_title": "Verify Requirements (7.2)", "metadata": {"knowledge_area": "Requirements Analysis and Design Definition", "technique": "Verify / Validate Requirements (7.2-7.3)", "operation": ["quality_check"], "priority_for_agent": "medium", "page_range": "pdf:42", "parent_section": "Verify Requirements (7.2)", "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": false, "token_count": 184}} -->
### Verify Requirements (7.2)

*pages 42 | technique: Verify / Validate Requirements (7.2-7.3) | operations: quality_check | priority: medium*

Purpose: The purpose of Verify Requirements is to ensure that requirements and designs specifications and models meet quality standards and are usable for the purpose they serve.

Description: Verify Requirements ensures that a set of requirements or designs has been developed in enough detail to be usable by a particular stakeholder, is internally consistent, and is of high quality.

Inputs:

• Requirements (specified and modelled): any requirement, design, or set of those may be verified to ensure that text is well structured, and that matrices and modelling notation are used correctly.

Outputs:

• Requirements (verified): a set of requirements or designs that is of sufficient quality to be used as a basis for further work.

<!-- chunk {"chunk_id": "iiba_core_standard::7-3-validate-requirements-7-3::01", "source": "iiba_core_standard", "section_title": "Validate Requirements (7.3)", "metadata": {"knowledge_area": "Requirements Analysis and Design Definition", "technique": "Verify / Validate Requirements (7.2-7.3)", "operation": ["impact_scoring", "quality_check"], "priority_for_agent": "medium", "page_range": "pdf:42-43", "parent_section": "Validate Requirements (7.3)", "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": false, "token_count": 241}} -->
### Validate Requirements (7.3)

*pages 42-43 | technique: Verify / Validate Requirements (7.2-7.3) | operations: impact_scoring, quality_check | priority: medium*

Purpose:

The purpose of Validate Requirements is to ensure that all requirements and designs align to the business requirements and support the delivery of needed value.

Description:

Validate Requirements ensures that a set of requirements or designs delivers business value and supports the organization's goals and objectives.

Inputs:

• Requirements (specified and modelled): any types of requirements and designs can be validated. Validation activities may begin before requirements are completely verified. However, validation activities cannot be completed before requirements are completely verified.

Outputs:

• Requirements (validated): validated requirements and designs are those that can be demonstrated to deliver benefit to stakeholders and align with the business goals and objectives of the change. If a requirement or design cannot be validated, it either does not benefit the organization, does not fall within the solution scope, or both.

<!-- chunk {"chunk_id": "iiba_core_standard::7-4-define-requirements-architecture-7-4::01", "source": "iiba_core_standard", "section_title": "Define Requirements Architecture (7.4)", "metadata": {"knowledge_area": "Requirements Analysis and Design Definition", "technique": "Define Requirements Architecture (7.4)", "operation": ["modularization", "module_breakdown"], "priority_for_agent": "high", "page_range": "pdf:43", "parent_section": "Define Requirements Architecture (7.4)", "decomposition_level": "module", "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": false, "token_count": 249}} -->
### Define Requirements Architecture (7.4)

*pages 43 | technique: Define Requirements Architecture (7.4) | operations: modularization, module_breakdown | priority: high*

Purpose: The purpose of Define Requirements Architecture is to ensure that the requirements collectively support one another to fully achieve the objectives. Description: Define Requirements Architecture structures all requirements and designs so that they support the overall business purpose for a change and that they work effectively as a cohesive whole. Inputs:

• Information Management Approach: defines how the business analysis information (including requirements and models) will be stored and accessed.

• Requirements (any state): every requirement should be stated once, and only once, and incorporated into the requirements architecture so that the entire set may be evaluated for completeness.

• Solution Scope: must be considered to ensure the requirements architecture is aligned with the boundaries of the desired solution. Outputs:

• Requirements Architecture: the requirements and the interrelationships among them, as well as any contextual information that is recorded.

<!-- chunk {"chunk_id": "iiba_core_standard::7-5-define-design-options-7-5::01", "source": "iiba_core_standard", "section_title": "Define Design Options (7.5)", "metadata": {"knowledge_area": "Requirements Analysis and Design Definition", "technique": "Design options & potential value (7.5-7.6)", "operation": ["impact_scoring", "prioritization"], "priority_for_agent": "low", "page_range": "pdf:43-44", "parent_section": "Define Design Options (7.5)", "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": false, "token_count": 330}} -->
### Define Design Options (7.5)

*pages 43-44 | technique: Design options & potential value (7.5-7.6) | operations: impact_scoring, prioritization | priority: low*

Purpose: The purpose of Define Design Options is to define the solution approach, identify opportunities to improve the business, allocate requirements across solution components, and represent design options that achieve the desired future state.

Description:

Define Solution Options identifies, explores and describes different possible ways of meeting the need.

Inputs:

• Change Strategy: describes the approach that will be followed to transition to the future state. This may have some impact on design decisions in terms of what is feasible or possible.

• Requirements (validated, prioritized): only validated requirements are considered in design options. Knowing the requirement priorities aids in the suggestion of reasonable design options. R ements with the highest priorities might deserve more weight in choosing solution components to best meet them as compared to lower priority requirements.

• Requirements Architecture: the full set of requirements and their relationships is important for defining design options that can address the holistic set of requirements.

Outputs:

• Design Options: describe various ways to satisfy one or more needs in a context. They may include solution approach, potential improvement opportunities provided by the option, and the components that define the tion.

<!-- chunk {"chunk_id": "iiba_core_standard::7-6-analyze-potential-value-and-recommend-soluti::01", "source": "iiba_core_standard", "section_title": "Analyze Potential Value and Recommend Solution (7.6)", "metadata": {"knowledge_area": "Requirements Analysis and Design Definition", "technique": "Design options & potential value (7.5-7.6)", "operation": ["impact_scoring", "prioritization"], "priority_for_agent": "low", "page_range": "pdf:44", "parent_section": "Analyze Potential Value and Recommend Solution (7.6)", "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 234}} -->
### Analyze Potential Value and Recommend Solution (7.6)

*pages 44 | technique: Design options & potential value (7.5-7.6) | operations: impact_scoring, prioritization | priority: low*

Purpose: The purpose of Analyze Potential Value and Recommend Solution is to estimate the potential value for each design option and to establish which one is most appropriate to meet the enterprise’s requirements.

Description:

Analyze Potential Value and Recommend Solution assesses the business value associated with a potential solution and compares different options, including trade-offs, to identify and recommend the solution option that delivers the greatest overall value.

Inputs:

• Potential Value: can be used as a benchmark against which the value delivered by a design can be evaluated.

• Design Options: need to be evaluated and compared to one another to recommend one option for the solution.

Outputs:

• Solution Recommendation: identifies the suggested, most appropriate solution based on an evaluation of all defined design options. The recommended solution should maximize the value provided to the enterprise.

---

<!-- document {"source": "moscow", "file": "5. MosCow_Prioritization.pdf"} -->
## What is MoSCoW Prioritization? (Agile Business Consortium)

Source: `moscow`, original file: `docs/requirement-analysis/5. MosCow_Prioritization.pdf`

<!-- chunk {"chunk_id": "moscow::moscow-relating-to-a-speci-c-timeframe::parent", "source": "moscow", "section_title": "MoSCoW Relating to a Speciﬁc Timeframe", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW effort balancing (<=60% Must Have)", "operation": ["effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:8-12", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": true, "intact": false, "token_count": 331}} -->
### MoSCoW Relating to a Speciﬁc Timeframe

*pages 8-12 | technique: MoSCoW effort balancing (<=60% Must Have) | operations: effort_estimation, prioritization | priority: high | parent overview*

MoSCoW Relating to a Speciﬁc Timeframe

When deciding the eﬀort allocated for Must Have requirements, remember that anything other than a Must Have is, to some degree, contingency, since the Must Haves deﬁne the Minimum Usable SubseT which is guaranteed to be delivered. DSDM recommends:

• Getting the percentage of project/Project Increment Must Haves (in terms of eﬀort to deliver) to a level where the team’s conﬁdence to deliver them is high – typically no more than 60% Must Have eﬀort

DSDM deﬁnes what the diﬀerent priorities mean – the MoSCoW Rules. But whereas the deﬁnition of a Must Have is not negotiable, the diﬀerence between a Should Have and a Could Have can be quite subjective. It is very helpful if the team agree, at the start of their project, how these lower level priorities will be applied. Understanding in advance some objective criteria that separate a Should Have from a Could Have and ensuring that all roles on the project buy into what has been agreed can avoid much heated discussion later. Look for deﬁned boundaries that decide whether a requirement is a Should Have or a Could Have?

For example:

At what point does the number of people impacted raise a Could Have to a Should Have? Or, what value of beneﬁts would justify dropping this requirement from a Should Have to a Could Have?

<!-- chunk {"chunk_id": "moscow::agreeing-up-front-how-priorities-will-work-when-::01", "source": "moscow", "section_title": "Agreeing Up Front How Priorities Will Work / When to Prioritise", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW agreement & review practice", "operation": ["prioritization"], "priority_for_agent": "medium", "page_range": "pdf:10-11", "parent_section": "MoSCoW Relating to a Speciﬁc Timeframe", "decomposition_level": null, "supports_token_effort": false, "parent_id": "moscow::moscow-relating-to-a-speci-c-timeframe::parent", "is_parent": false, "intact": false, "token_count": 446}} -->
### Agreeing Up Front How Priorities Will Work / When to Prioritise

*pages 10-11 | technique: MoSCoW agreement & review practice | operations: prioritization | priority: medium*

DSDM deﬁnes what the diﬀerent priorities mean – the MoSCoW Rules. But whereas the deﬁnition of a Must Have is not negotiable, the diﬀerence between a Should Have and a Could Have can be quite subjective. It is very helpful if the team agree, at the start of their project, how these lower level priorities will be applied. Understanding in advance some objective criteria that separate a Should Have from a Could Have and ensuring that all roles on the project buy into what has been agreed can avoid much heated discussion later. Look for deﬁned boundaries that decide whether a requirement is a Should Have or a Could Have?

For example:

At what point does the number of people impacted raise a Could Have to a Should Have? Or, what value of beneﬁts would justify dropping this requirement from a Should Have to a Could Have?

Ideally this agreement is reached before the requirements are captured.

When to Prioritise

Every item of work has a priority. Priorities are set before work commences and the majority of this prioritisation activity happens during Foundations. However, priorities should be kept under continual review as work is completed. As new work arises, either through introduction of a new requirement or through the exposure of unexpected work associated with existing requirements, the decision must be made as to how critical it is to the success of the current work using the MoSCoW rules. When introducing new requirements, care needs to be taken not to increase the percentage of Must Have requirement eﬀort beyond the agreed project level. The priorities of uncompleted requirements should be reviewed throughout the project to ensure that they are still valid. As a minimum, they should be reviewed at the end of each Timebox and each Project Increment.

<!-- chunk {"chunk_id": "moscow::balancing-the-priorities::01", "source": "moscow", "section_title": "Balancing the Priorities", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW effort balancing (<=60% Must Have)", "operation": ["effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:8-10", "parent_section": "MoSCoW Relating to a Speciﬁc Timeframe", "decomposition_level": null, "supports_token_effort": true, "parent_id": "moscow::moscow-relating-to-a-speci-c-timeframe::parent", "is_parent": false, "intact": false, "token_count": 606}} -->
### Balancing the Priorities

*pages 8-10 | technique: MoSCoW effort balancing (<=60% Must Have) | operations: effort_estimation, prioritization | priority: high*

When deciding the eﬀort allocated for Must Have requirements, remember that anything other than a Must Have is, to some degree, contingency, since the Must Haves deﬁne the Minimum Usable SubseT which is guaranteed to be delivered. DSDM recommends:

• Getting the percentage of project/Project Increment Must Haves (in terms of eﬀort to deliver) to a level where the team’s conﬁdence to deliver them is high – typically no more than 60% Must Have eﬀort

• Agreeing a pool of Could Haves for the project/Project Increment that reﬂects a sensible level of contingency – typically around 20% Could Have eﬀort. Creating a sensible pool of Could Haves sets the correct expectations for the business from the start – that these requirements/User Stories may be delivered in their entirety in a best case scenario, but the primary project/Project Increment focus will always be on protecting the Must Haves and Should Haves This spread of priorities provides enough contingency to ensure conﬁdence in a successful project outcome. NB: When calculating eﬀort for a timeframe, Won’t Haves (for this timeframe) are excluded. DSDM’s recommendations reﬂect a typical project scenario. The important thing to make MoSCoW work is to have some visible ﬂexibility in the level of requirements which must be delivered. The safe percentage of Must Have requirements, in order to be conﬁdent of project success, is not to exceed 60% Must Have eﬀort.

MoSCoW Balancing Priorities Levels of Must Have eﬀort above 60% introduce a risk of failure, unless the team are working in a project where all of these criteria are true:

• Estimates are known to be accurate

• The approach is very well understood

• The team are “performing” (based on the Tuckman model)

• The environment is understood and low-risk in terms of the potential for external factors to introduce delays In some circumstances the percentage of Must Have eﬀort may be signiﬁcantly less than 60%. However this can be used to the beneﬁt of the business, by providing the greatest possible ﬂexibility to optimise value delivered across a larger proportion of Should Haves.

The exact split of eﬀort between Musts, Shoulds, and Coulds is down to each project team to agree, although DSDM also recommends creating a sensible pool of Could Haves, typically around 20% of the total eﬀort. Eﬀective MoSCoW prioritisation is all about balancing risk and predictability for each project.

<!-- chunk {"chunk_id": "moscow::discussing-and-reviewing-priorities::01", "source": "moscow", "section_title": "Discussing and Reviewing Priorities", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW agreement & review practice", "operation": ["prioritization"], "priority_for_agent": "medium", "page_range": "pdf:11-12", "parent_section": "MoSCoW Relating to a Speciﬁc Timeframe", "decomposition_level": null, "supports_token_effort": false, "parent_id": "moscow::moscow-relating-to-a-speci-c-timeframe::parent", "is_parent": false, "intact": false, "token_count": 324}} -->
### Discussing and Reviewing Priorities

*pages 11-12 | technique: MoSCoW agreement & review practice | operations: prioritization | priority: medium*

Any requirement deﬁned as a Must Have will, by deﬁnition, have a critical impact on the success of the project. The Project Manager, Business Analyst and any other member of the Solution Development Team should openly discuss requirements prioritised as Must Have where they are not obvious Must Haves (“Without this would we cancel the project/increment?”); it is up to the Business Visionary or their empowered Business Ambassador to explain why a requirement is a Must Have.

The escalation of decision-making processes should be agreed early on, e.g. Business Ambassador and Business Analyst to Business Visionary to Business Sponsor, and the level of empowerment agreed around decision-making at each level.

At the end of a Project Increment, all requirements that have not been met are re-prioritised in the light of the needs of the next Increment. This means that, for instance, a Could Have that is not met in one Increment may be reclassiﬁed subsequently as a Won’t Have for the next Increment, because it does not contribute enough towards the business needs to justify its inclusion. However, it could just as easily become a Must Have for the next Increment, if its low priority in the ﬁrst Increment was based on the fact it was simply not needed in the ﬁrst Solution Increment.

<!-- chunk {"chunk_id": "moscow::making-moscow-work::01", "source": "moscow", "section_title": "Making MoSCoW Work", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW agreement & review practice", "operation": ["prioritization", "functional_decomposition"], "priority_for_agent": "medium", "page_range": "pdf:13-14", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 331}} -->
### Making MoSCoW Work

*pages 13-14 | technique: MoSCoW agreement & review practice | operations: prioritization, functional_decomposition | priority: medium*

Requirements are identiﬁed at various levels of detail, from a high-level strategic viewpoint (typically during Feasibility) through to a more detailed, implementable level (typically during Evolutionary Development). Highlevel requirements can usually be decomposed to yield a mix of sub-requirements, which can then be prioritised individually. This ensures the ﬂexibility is maintained, so that if necessary, some of the detailed less important functionality can be dropped from the delivered solution to protect the project deadline.

It is this decomposition that can help resolve one of the problems that often confront teams: that all requirements appear to be Must Haves.

If all requirements were genuinely Must Haves, then the ﬂexibility derived from the MoSCoW prioritisation would no longer work. There would be no lower priority requirements to be dropped from the deliverables to keep a project on time and budget. This goes against the DSDM ethos of ﬁxing time and cost and ﬂexing features (the triangles diagram in the Philosophy and Fundamentals chapter). Believing everything is a Must Have is often symptomatic of insuﬃcient decomposition of requirements.

Remember that team members may cause scope creep by working on ”interesting” things rather than the important things. MoSCoW can help avoid this.

<!-- chunk {"chunk_id": "moscow::moscow-relating-to-a-speci-c-timeframe::01", "source": "moscow", "section_title": "MoSCoW Relating to a Speciﬁc Timeframe", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW agreement & review practice", "operation": ["prioritization"], "priority_for_agent": "medium", "page_range": "pdf:6-7", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 606}} -->
### MoSCoW Relating to a Speciﬁc Timeframe

*pages 6-7 | technique: MoSCoW agreement & review practice | operations: prioritization | priority: medium*

In a traditional project, all requirements are treated as Must Have, since the expectation is set from the start that everything will be delivered and that typically time (the end date) will slip if problems are encountered. DSDM projects have a very diﬀerent approach; ﬁxing time, cost and quality and negotiating features. By the end of Foundations, the end dates for the project and for the ﬁrst Project Increment are conﬁrmed.

In order to meet this commitment to the deadline, DSDM projects need to create contingency within the prioritised requirements. Therefore the primary focus initially is to create MoSCoW priorities for the project. However, when deciding what to deliver as part of the Project Increment, the next focus will be to agree MoSCoW priorities for that Increment. So at this point, a requirement may have two priorities; MoSCoW for the project and MoSCoW for the Increment. Finally, when planning a speciﬁc Timebox (at the start of each Timebox) the Solution Development Team will allocate a speciﬁc priority for the requirements for this Timebox. At this point, the majority of requirements are Won’t Have (for this Timebox). Only requirements that the Solution Development Team plan to work on in the development timebox are allocated a Must Have, Should Have or Could Have priority.

Therefore requirements may have three levels of priority:

• MoSCoW for the project

• MoSCoW for the Project Increment

• MoSCoW for this Timebox

For example:

Even if a Must Have requirement for an IT solution is the facility to archive old data, it is very likely that the solution could be used eﬀectively for a few months without this facility being in place. In this case, it is sensible to make the archive facility a Should Have or a Could Have for the ﬁrst Project Increment even though delivery of this facility is a Must Have before the end of the project. Similarly, a Must Have requirement for a Project Increment may be included as a Should Have or a Could Have (or a Won’t Have) for an early Timebox.

It is important that the bigger picture objectives (completion of the Project Increment and delivery of the project) are not forgotten when working at the Timebox level.

One simple way to deal with this is to create a separate Timebox PRL, a subset of the project PRL that is speciﬁcally associated with an individual Timebox and leave the priorities unchanged on the main PRL for the project.

<!-- chunk {"chunk_id": "moscow::the-business-sponsor-s-perspective::01", "source": "moscow", "section_title": "The Business Sponsor’s Perspective", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW agreement & review practice", "operation": ["prioritization"], "priority_for_agent": "medium", "page_range": "pdf:13", "parent_section": "Using MoSCoW to Manage Business Expectations", "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 215}} -->
### The Business Sponsor’s Perspective

*pages 13 | technique: MoSCoW agreement & review practice | operations: prioritization | priority: medium*

The starting point for all projects is the business vision. Associated with the business vision are a set of prioritised requirements that contribute to delivery of the vision. Also associated with the business vision is a Business Case that describes the project in terms of what value it will deliver back to the business. Depending on the organization, this Business Case may be an informal understanding or it may be deﬁned formally, showing what Return On Investment (ROI) is expected in order to justify the cost of the project.

The MoSCoW priorities are necessary to understand the Minimum Usable SubseT and the importance of individual requirements. The Business Visionary must ensure that the requirements are prioritised, evaluated in business terms, and delivered to provide the ROI required by the Business Case, in line with the business vision.

<!-- chunk {"chunk_id": "moscow::the-moscow-rules-must-should-could-won-t-have-mi::01", "source": "moscow", "section_title": "The MoSCoW Rules: Must, Should, Could, Won't Have (Minimum Usable Subset)", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW (Must/Should/Could/Won't) rules", "operation": ["impact_scoring", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:4-6", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": true, "token_count": 618}} -->
### The MoSCoW Rules: Must, Should, Could, Won't Have (Minimum Usable Subset)

*pages 4-6 | technique: MoSCoW (Must/Should/Could/Won't) rules | operations: impact_scoring, prioritization | priority: high*

Must Have

These provide the Minimum Usable SubseT (MUST) of requirements which the project guarantees to deliver. These may be deﬁned using some of the following:

• No point in delivering on target date without this; if it were not delivered, there would be no point deploying the solution on the intended date

• Not legal without it

• Unsafe without it

• Cannot deliver a viable solution without it Ask the question ‘what happens if this requirement is not met?’ If the answer is ‘cancel the project – there is no point in implementing a solution that does not meet this requirement’, then it is a Must Have requirement. If there is some way around it, even if it is a manual and painful workaround, then it is a Should Have or a Could Have requirement. Categorising a requirement as a Should Have or Could Have does not mean it won’t be delivered; simply that delivery is not guaranteed.

Should Have

Should Have requirements are deﬁned as:

• Important but not vital

• May be painful to leave out, but the solution is still viable

• May need some kind of workaround, e.g. management of expectations, some ineﬃciency, an existing solution, paperwork etc. The workaround may be just a temporary one One way of diﬀerentiating a Should Have requirement from a Could Have is by reviewing the degree of pain caused by the requirement not being met, measured in terms of business value or numbers of people aﬀected.

Could Have

Could Have requirements are deﬁned as:

• Wanted or desirable but less important

• Less impact if left out (compared with a Should Have) These are the requirements that provide the main pool of contingency, since they would only be delivered in their entirety in a best case scenario. When a problem occurs and the deadline is at risk, one or more of the Could haves provide the ﬁrst choice of what is to be dropped from this timeframe.

Won’t Have this time

These are requirements which the project team has agreed will not be delivered (as part of this timeframe). They are recorded in the Prioritised Requirements List where they help clarify the scope of the project. This avoids them being informally reintroduced at a later date. This also helps to manage expectations that some requirements will simply not make it into the Deployed Solution, at least not this time around. Won’t Haves can be very powerful in keeping the focus at this point in time on the more important Could Haves, Should Haves and particularly the Must Haves.

<!-- chunk {"chunk_id": "moscow::tips-for-assigning-priorities::01", "source": "moscow", "section_title": "Tips for Assigning Priorities", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW assignment tips", "operation": ["impact_scoring", "prioritization", "quality_check"], "priority_for_agent": "high", "page_range": "pdf:14-15", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": false, "token_count": 657}} -->
### Tips for Assigning Priorities

*pages 14-15 | technique: MoSCoW assignment tips | operations: impact_scoring, prioritization, quality_check | priority: high*

1. Ensure that the business roles, in particular the Business Visionary and the Business Analyst, are fully up to speed as to why and how DSDM prioritises requirements.

2. Consider starting with all requirements as Won’t Haves, and then justify why they need to be given a higher priority.

3. For each requirement that is proposed as a Must Have, ask: ‘what happens if this requirement is not met?’ If the answer is ‘cancel the project; there is no point in implementing a solution that does not meet this requirement’, then it really is a Must Have. If not, then decide whether it is Should Have or a Could Have (or even a Won’t Have this time)

4. Ask: ‘if I come to you the night before Deployment and tell you there is a problem with a Must Have requirement and that we can’t deliver it – will you stop the Deployment?’ If the answer is ‘yes’ then this is a Must Have requirement. If not, decide whether it is Should Have or a Could Have.

5. Is there a workaround, even if it is a manual one? If a workaround exists, then it is not a Must Have requirement. When determining whether this is a Should Have or a Could Have requirement, compare the cost of the workaround with the cost of delivering the requirement, including the cost of any associated delays and any additional cost to implement it later, rather than now.

6. Ask why the requirement is needed – for this project and this Project Increment.

7. Is this requirement dependent on any others being fulﬁlled? A Must Have cannot depend on the delivery of anything other than a Must Have because of the risk of a Should Have or Could Have not being delivered.

8. Allow diﬀerent priorities for acceptance criteria of a requirement.

For example:

‘The current back-up procedures need to ensure that the service can be restored as quickly as possible.’ How quick is that? Given enough time and money, that could be within seconds. A smarter deﬁnition would be to say it Should happen within four hours, but it Must happen within 24 hours.

9. Can this requirement be decomposed? Is it necessary to deliver each of these elements to fulﬁl the requirement? Are the decomposed elements of the same priority as each other?

10. Tie the requirement to a project objective. If the objective is not a Must Have, then probably neither is the requirement relating to it.

11. Does the priority change with time? For example, for an initial release a requirement is a Should Have, but it will become a Must Have for a later release.

12. Prioritise testing, using MoSCoW.

13. Use MoSCoW to prioritise your To Do list. It can be used for activities as well as requirements.

<!-- chunk {"chunk_id": "moscow::using-moscow-to-manage-business-expectations::01", "source": "moscow", "section_title": "Using MoSCoW to Manage Business Expectations", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW agreement & review practice", "operation": ["effort_estimation", "prioritization"], "priority_for_agent": "medium", "page_range": "pdf:12-13", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 572}} -->
### Using MoSCoW to Manage Business Expectations

*pages 12-13 | technique: MoSCoW agreement & review practice | operations: effort_estimation, prioritization | priority: medium*

The MoSCoW rules have been deﬁned in a way that allows the delivery of the Minimum Usable SubseT of requirements to be guaranteed. Both the Solution Development Team and those to whom they are delivering share this conﬁdence because the high percentage eﬀort of Shoulds and Coulds provides optimum contingency to ensure delivery of the Must Haves.

The business roles can certainly expect more than delivery of only the Must Haves. The Must Haves are guaranteed but it is perfectly reasonable for the business to expect delivery of more than the Minimum Usable SubseT in the timeframe, except under the most challenging of circumstances.

DSDM’s recommendation to create a sensible pool of Could Have contingency – typically around 20% of the total project/ increment eﬀort – identiﬁes requirements that are less important or which have less impact if not delivered, in order to protect the more important requirements. This approach implies that the business can reasonably expect the Should Have requirements to be met, in addition to all of the Must Haves. It also implies that in a best case scenario, the Could Have requirements would also be delivered.

The Solution Development Team cannot have the conﬁdence to guarantee delivery of all the Must Have, Should Have and Could Have requirements, even though these have all been estimated and are included in the plan. This is because the plan is based on early estimates and on requirements which have not yet been analysed in low-level detail. Applying pressure to a team to guarantee delivery of Musts, Shoulds and Coulds is counter-productive. It usually results in padded estimates which give a false perception of success. “We always achieve 100% (because we added signiﬁcant contingency to our ﬁgures”).

So, combining sensible prioritisation with timeboxing leads to predictability of delivery and therefore greater conﬁdence. This also protects the quality of the solution being delivered. Keeping project metrics to show the percentage of Should Haves and Could Haves delivered on each Project Increment or Timebox will either re-enforce this conﬁdence, if things are going well, or provide an early warning of problems, highlighting that some important (but not critical) requirements may not be met at the project level.

<!-- chunk {"chunk_id": "moscow::what-is-moscow-prioritization-introduction::01", "source": "moscow", "section_title": "What is MoSCoW Prioritization? / Introduction", "metadata": {"knowledge_area": "Prioritization & Value Analysis", "technique": "MoSCoW overview", "operation": ["prioritization"], "priority_for_agent": "medium", "page_range": "pdf:2-3", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": false, "token_count": 422}} -->
### What is MoSCoW Prioritization? / Introduction

*pages 2-3 | technique: MoSCoW overview | operations: prioritization | priority: medium*

MoSCoW is a prioritisation technique for helping to understand and manage priorities.

Introduction

In a DSDM project where time has been ﬁxed, it is vital to understand the relative importance of the work to be done in order to make progress and keep to deadlines. Prioritisation can be applied to requirements/User Stories, tasks, products, use cases, acceptance criteria and tests, although it is most commonly applied to requirements/ User Stories. (User Stories are a very eﬀective way of deﬁning requirements in an Agile style; see later chapter on Requirements and User Stories for more information.)

MoSCoW is a prioritisation technique for helping to understand and manage priorities. The letters stand for:

• Must Have

• Should Have

• Could Have

• Won’t Have this time

The use of the MoSCoW method works particularly well on projects. It also overcomes the problems associated with simpler prioritisation approaches which are based on relative priorities:

• The use of a simple high, medium or low classiﬁcation is weaker because deﬁnitions of these priorities are missing or need to be deﬁned. Nor does this categorization provide the business with a clear promise of what to expect. A categorisation with a single middle option, such as medium, also allows for indecision.

• The use of a simple sequential 1,2,3,4… priority is weaker because it deals less eﬀectively with items of similar importance. There may be prolonged and heated discussions over whether an item should be one place higher or lower. The speciﬁc use of Must Have, Should Have, Could Have or Won’t Have this time, provides a clear indication of that item and the expectations for its completion.

---

<!-- document {"source": "wiegers_prioritization", "file": "6. Prioritizing Requirements.pdf"} -->
## First Things First: Prioritizing Requirements (Karl E. Wiegers)

Source: `wiegers_prioritization`, original file: `docs/requirement-analysis/6. Prioritizing Requirements.pdf`

<!-- chunk {"chunk_id": "wiegers_prioritization::games-people-play-with-priorities::01", "source": "wiegers_prioritization", "section_title": "Games People Play with Priorities", "metadata": {"knowledge_area": "Requirements Prioritization", "technique": "Requirements prioritization rationale", "operation": ["prioritization"], "priority_for_agent": "medium", "page_range": "pdf:2", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 554}} -->
### Games People Play with Priorities

*pages 2 | technique: Requirements prioritization rationale | operations: prioritization | priority: medium*

The knee-jerk response to a request for customers to set priorities is, “I need all of these features. Just make it happen somehow.” This doesn’t help. It can be difficult to persuade customers to set priorities if they know that you may never be implement low priorityrequirements. A developer once told me that priorities are unnecessary, because if we wrote something in the software requirements specification (SRS), we intend to build it. However, that doesn’t consider the issue of when you should implement each function. Developers may not wish to bother with priorities, because that conflicts with the “we can do it all” attitude they want to convey to their customers and managers.

The reality is that some features are more essential than others. This becomes apparent during the all-too-common “rapid descoping phase” late in the project, when lower priority features are jettisoned to ensure the product is shipped on schedule. Setting priorities early in the project helps you make those trade-off decisions along the way, rather than in emergency mode at the end. Getting a feature half-developed before you determine that it’s low priority is wasteful and frustrating.

If left to their own devices, customers will set perhaps 85% of the requirements at high priority, 10% at medium, and 5% at low priority. This doesn’t give the project manager much to work with. Steve McConnell identified requirements scrubbing—eliminating those that are not essential and simplifying any that are unnecessarily complicated—as a best practice for rapid software development (see Rapid Development, Microsoft Press. 1996).

On one project I know of, the management steering team became impatient when the analyst insisted on prioritizing the requirements. The managers pointed out that they could often do without one feature, but another feature may need to be beefed up to make up for the omitted requirements. They reasoned that if they deferred too many requirements, the resulting system wouldn’t achieve the revenue that the business plan promised. When you evaluate priorities, look at the connections and interrelationships among different requirements and their alignment with the business requirements.

<!-- chunk {"chunk_id": "wiegers_prioritization::introduction-why-prioritize-requirements::01", "source": "wiegers_prioritization", "section_title": "Introduction / Why Prioritize Requirements?", "metadata": {"knowledge_area": "Requirements Prioritization", "technique": "Requirements prioritization rationale", "operation": ["impact_scoring", "prioritization"], "priority_for_agent": "medium", "page_range": "pdf:1", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": false, "token_count": 836}} -->
### Introduction / Why Prioritize Requirements?

*pages 1 | technique: Requirements prioritization rationale | operations: impact_scoring, prioritization | priority: medium*

1

Process Impact www.processimpact.com

Customers are never thrilled to find out they can’t get all the features they want in release 1.0 of a new software product (at least, not if they want the features to work). However, if the development team cannot deliver every requirement by the scheduled initial delivery date, the project stakeholders must agree on which subset to implement first. Any project with resource limitations has to establish the relative priorities of the requested features, use cases, or functional requirements. Prioritization helps the project manager resolve conflicts, plan for staged deliveries, and make the necessary trade-off decisions.

Why Prioritize Requirements?

One characteristic of excellent requirements is that they are explicitly prioritized. When customer expectations are high, timelines are short, and resources are limited, you want to make sure the product contains the most essential functions. Establishing each chunk of functionality’s relative importance lets you sequence construction to provide the greatest product value at the lowest cost. Customers and developers must collaborate on requirements prioritization. Developers do not always know which requirements are most important to the customers, and customers cannot judge the cost and technical difficulty associated with specific requirements.

A project manager has to balance the project scope against the constraints of schedule, budget, staff resources, and quality goals. One balancing strategy is to drop or defer low priority requirements to a later release when you accept new, higher priority requirements or other project conditions change. If customers don’t differentiate their requirements by importance and urgency, the project manager must make these trade-off decisions. Because customers may not agree with the project manager’s decisions, they must indicate which requirements are critical and which can wait. Establish priorities early in the project, while you have more options available for achieving a successful project outcome.

It’s difficult enough to get one customer to decide which of his or her requirements are most important; gaining agreement among multiple customers with diverse expectations is even more challenging. People naturally have their own interests at heart and they aren’t always willing to compromise their needs for someone else’s benefit. However, making such priority decisions is one of the customer’s responsibilities in the customer-developer partnership.

Customers prioritize requirements initially from the perspective of how valuable each one is to them. Once a developer points out the cost, technical risk, or other trade-offs associated with a specific requirement, though, the customers might decide it isn’t as essential as they thought. The developers might also determine that certain lower priority functions should be implemented early on because of their impact on the product architecture. When setting priorities, you need to balance the business benefit that each function provides against its cost and any implications it has for the product’s architectural foundation future evolution.

1 This paper was originally published in Software Development, September 1999. It is reprinted (with modifications) with permission from Software Development magazine.

<!-- chunk {"chunk_id": "wiegers_prioritization::prioritization-based-on-value-cost-and-risk-wieg::01", "source": "wiegers_prioritization", "section_title": "Prioritization Based on Value, Cost, and Risk (Wiegers scoring model)", "metadata": {"knowledge_area": "Requirements Prioritization", "technique": "Value-Cost-Risk relative priority model (Wiegers)", "operation": ["impact_scoring", "effort_estimation", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:3-6", "parent_section": null, "decomposition_level": null, "supports_token_effort": true, "parent_id": null, "is_parent": false, "intact": true, "token_count": 2587}} -->
### Prioritization Based on Value, Cost, and Risk (Wiegers scoring model)

*pages 3-6 | technique: Value-Cost-Risk relative priority model (Wiegers) | operations: impact_scoring, effort_estimation, prioritization | priority: high*

On a small project, the stakeholders can probably agree on requirement priorities informally. Larger or more contentious projects need a more structured approach, which removes some of the emotion, politics, and guesswork from prioritization.

Industry analysts have proposed several techniques that involve estimating the relative value and relative cost of each requirement, such that the highest priority requirements provide the largest fraction of the total product value at the smallest fraction of the total cost. In essence, you’re trying to identify those requirements that will maximize the product value within the existing cost constraints. Subjectively estimating the cost and value by pair-wise comparisons of all the requirements is impractical for anything more than a couple dozen requirements.

Another alternative, Quality Function Deployment (QFD), provides a robust and comprehensive method for relating customer value to the proposed product features. A third approach, based on Total Quality Management (TQM), rates each requirement against several specific, weighted project success criteria and computes a score to rank the priority of the requirements. However, in my experience few software organizations are willing to undertake the rigor of QFD or TQM.

In this article I describe a semi-quantitative analytical approach to requirements prioritization. As an example, we’ll consider a product called the Chemical Tracking System. The Chemical Tracking System will let research scientists request containers of chemicals to be supplied by the company’s chemical stockroom or by commercial chemical vendors. The system will store the location of every chemical container within the company, the quantity of material remaining in it, and the complete history of each container’s locations and usage. The Chemical Tracking System must also comply with federal and state government regulations that require quarterly chemical usage, storage, and disposal reports.

Table 2 illustrates a simple spreadsheet model to help you estimate the relative priorities for a set of product features such as those from the Chemical Tracking System. You can download this Excel spreadsheet from www.processimpact.com/goodies.shtml. This approach distributes a set of estimated priorities across a continuum, rather than grouping them into just a few priority levels. You can apply this model just as well to prioritize use cases or individual functional requirements. This prioritization scheme borrows from the QFD concept of customer value depending on both the customer benefit provided if a specific product feature is present and the penalty paid if that feature is absent. A feature’s attractiveness is directly proportional to the value it provides and inversely proportional to its cost and the technical risk associated with implementing it. All other things being equal, those features that have the highest risk-adjusted value/cost ratio should have the highest priority. Of course, these are not the only factors that affect prioritization, so don’t use this scheme as your only method for setting priorities.

Apply this prioritization scheme only to negotiable features, those that are not in the top priority category. For example, you wouldn’t include items in this priority analysis that implement the core business functions of the product, that you view as key product differentiators, or that are required for compliance with government regulations. You’re going to include those features no matter what. Once you’ve identified those features that absolutely must be included for the product to be shippable, scale the relative priorities of the remaining features using the model.

The typical participants in the prioritization process include:

• The project manager, who leads the process, arbitrates conflicts, and adjusts inputs from the other participants if necessary

• Key customer representatives, who supply the benefit and penalty ratings

• Development representatives, such as team technical leads, who supply the cost and risk ratings.

Follow eight steps to use this prioritization model.

Step 1. List all of the requirements, features, or use cases that you wish to prioritize in a spreadsheet; we’ll use features in this example. All of the items must be at the same level of abstraction. For example, don’t mix individual requirements with product features. If certain features are logically linked (that is, you would only implement feature B if feature A were included as well), include only the driving feature in the analysis. This model will work with up to several dozen features before it becomes unwieldy. If you have more items than that, abstract related features together to create a more manageable initial list. You can do a second round of analysis at a finer granularity of requirements detail if you need to.

Step 2. Estimate the relative benefit that each feature provides to the customer or the business on a scale from 1 to 9, with 1 indicating very little benefit and 9 being the maximum possible benefit. These benefits indicate alignment with the product’s business requirements. Your customer representatives are the best people to judge these benefits.

Step 3. Estimate the relative penalty the customer or business would suffer if the feature is not included. Again, use a scale from 1 to 9, where 1 means essentially no penalty and 9 indicates a very serious downside. For example, failing to comply with a government regulation could incur a high penalty even if the customer benefit is low, as would omitting a feature that any reasonable customer would expect, whether or not they explicitly requested it. Requirements that have both a low benefit and a low penalty add cost but little value; they may be instances of gold plating.

Step 4. The Total Value column is the sum of the relative benefit and penalty. By default, benefit and penalty are weighted equally. As a refinement, you can change the weights for these two factors. In Table 2, all benefit ratings are weighted twice as heavily as the penalty ratings. The spreadsheet totals the feature values and calculates the percentage of the total product value provided by these features that is attributable to each feature.

Step 5. Estimate the relative cost of implementing each feature, again on a scale ranging from a low of 1 to a high of 9. The spreadsheet will calculate the percentage of total cost for each feature. Developers estimate the cost ratings based on factors such as the requirement complexity, the extent of user interface work required, the potential ability to reuse existing designs or code, and the levels of testing and documentation needed.

Step 6. Developers estimate the relative degree of technical or other risk associated with each feature on a scale from 1 to 9. An estimate of 1 means you can program it in your sleep, while 9 indicates serious concerns about feasibility, the availability of staff with the needed expertise, or the use of unproven or unfamiliar tools and technologies. The spreadsheet will calculate the percentage of the total risk that comes from each feature.

By default, cost and risk are weighted equally, and each carries the same weight as the benefit and penalty terms. You can adjust the cost and risk weightings in the spreadsheet. In Table 2, risk has one-half the weight of the cost factor, which has the same weight as the penalty term. If you don’t want to consider risk in the model, set the risk weighting value to zero.

Step 7. Once you enter the estimates into the spreadsheet, it calculates a priority number for each feature. The formula for the Priority column is: priority = value %/ (cost % * cost weight + risk % * risk weight).

Step 8. Sort the list of features in descending order by calculated priority. The features at the top of the list have the most favorable balance of value, cost, and risk, and thus should have higher implementation priority. The key customer and developer representatives should review the completed spreadsheet to agree on the ratings and the resulting sequence.

This semi-quantitative method is not mathematically rigorous, and it is limited by your ability to estimate the benefit, penalty, cost, and risk for each item. Therefore, use the calculated priority sequence only as a guideline. It will take you awhile to calibrate your rating scales for a set of requirements, so iterate through the list after rating all the requirements and make any necessary adjustments. Calibrate this model for your own use with a set of completed requirements or features from a previous product. Adjust the weighting factors until the calculate priority sequence agrees with your after-the-fact evaluation of how important the requirements in your test set really were.

This model can also help you make trade-off decisions when you’re evaluating proposed new requirements. Estimate their priority using the model to tell you how they match up against existing requirements, so you can choose an appropriate implementation sequence. Any actions you can take to move requirements prioritization from the political arena into an objective and analytical one will improve the project’s ability to deliver the most important functionality in the most appropriate sequence.

Table 2. Sample prioritization matrix for a Chemical Tracking System.

Relative Weights: 2 1 1 0.5 Feature Relative Relative Total Value % Relative Cost % Relative Risk % Priority Benefit Penalty Value Cost Risk

1. Query status of a vendor order 5 3 13 8.4 2 4.8 1 3.0 1.345

2. Generate a Chemical Stockroom 9 7 25 16.2 5 11.9 3 9.1 0.987 inventory report

3. See history of a specific chemical 5 5 15 9.7 3 7.1 2 6.1 0.957 container

4. Print a chemical safety datasheet 2 1 5 3.2 1 2.4 1 3.0 0.833

5. Maintain a list of hazardous 4 9 17 11.0 4 9.5 4 12.1 0.708 chemicals

6. Modify a pending chemical 4 3 11 7.1 3 7.1 2 6.1 0.702 request

7. Generate an individual laboratory 6 2 14 9.1 4 9.5 3 9.1 0.646 inventory report

8. Search vendor catalogs for a 9 8 26 16.9 7 16.7 8 24.2 0.586 specific chemical

9. Check training database for 3 4 10 6.5 4 9.5 2 6.1 0.517 hazardous chemical training record

10. Import chemical structures from 7 4 18 11.7 9 21.4 7 21.2 0.365 structure drawing tools Totals 54 46 154 100 42 100 33 100 --

<!-- chunk {"chunk_id": "wiegers_prioritization::prioritization-scales::01", "source": "wiegers_prioritization", "section_title": "Prioritization Scales", "metadata": {"knowledge_area": "Requirements Prioritization", "technique": "Priority scales (High/Medium/Low definitions)", "operation": ["impact_scoring", "prioritization"], "priority_for_agent": "high", "page_range": "pdf:2-3", "parent_section": null, "decomposition_level": null, "supports_token_effort": false, "parent_id": null, "is_parent": false, "intact": true, "token_count": 559}} -->
### Prioritization Scales

*pages 2-3 | technique: Priority scales (High/Medium/Low definitions) | operations: impact_scoring, prioritization | priority: high*

A common approach to prioritization is to group requirements into three priority categories. Table 1 shows two typical three-level scales. All such scales are subjective and imprecise, so everyone involved must agree on the meaning of each level in the scale they use. Priority is a key attribute of each requirement that should be included in the SRS or requirements database. Establish a convention for your SRS so the reader knows whether the priority assigned to a higher-level requirement is inherited by all of its subordinate or derived requirements, or whether every individual requirement should have its own priority attribute.

Another issue is the granularity at which you prioritize requirements. Even a medium-sized project can have hundreds or thousands of detailed functional requirements, too many to classify analytically and consistently. You need to choose an appropriate level of abstraction for the prioritization. This could be at the use case level, the feature level, or the detailed functional requirement level, whichever makes logical sense for your situation.

Table 1. Two requirements prioritization scales.

Names Meanings

High a mission critical requirement; required for next release Medium supports necessary system operations; required eventually but could wait until a later release if necessary Low a functional or quality enhancement; would be nice to have someday if resources permit Essential the product is not acceptable unless these requirements are satisfied Conditional would enhance the product, but the product is not unacceptable if absent Optional functions that may or may not be worthwhile

Keep the prioritization as simple as possible to help you make the necessary development choices. You may decide to do an initial prioritization at the feature level and then prioritize the functional requirements within a specific high-priority feature separately. This will help you distinguish the core functionality that must be present for that feature to work at all from refinements you could add in a later release. Include even the low-priority requirements in the SRS. Their priority may change over time and knowing about them now will help you plan ahead for future enhancements.
