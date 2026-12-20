"""Starter standards (only inserted into an empty database)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .standards import Content, Metadata, Rule

if TYPE_CHECKING:
    from .standards import StandardsStore

R, REC, OPT = "Required", "Recommended", "Optional"


def _r(title: str, description: str, level: str = R) -> Rule:
    return Rule(title=title, description=description, level=level)  # type: ignore[arg-type]


SECURITY = [
    _r("No secrets in source control", "Credentials, tokens and keys must come from the approved secret manager, never from code, config files or images."),
    _r("Encrypt data in transit", "All network traffic must use TLS 1.2 or newer; plain HTTP is only allowed on loopback."),
    _r("Validate all input", "Validate and sanitise every external input on the server side; use parameterised queries for all database access."),
    _r("Authenticate and authorise every request", "Enforce authentication and least-privilege authorisation on all endpoints; deny by default."),
    _r("Dependency vulnerability scanning", "Builds must scan third-party dependencies and fail on known critical vulnerabilities.", REC),
    _r("No sensitive data in logs", "Passwords, tokens and personal data must be masked or omitted from logs and error messages."),
]
ARCHITECTURE = [
    _r("Service boundary rules", "Services must be loosely coupled and communicate only through well-defined boundaries. Shared domain logic must not leak across service boundaries."),
    _r("API design standards", "All APIs must follow RESTful principles, use consistent resource naming, pagination, error handling, and versioning via URI."),
    _r("Deployment topology conventions", "Use approved deployment topologies only. All production workloads must be highly available across multiple availability zones."),
]
TESTING = [
    _r("Unit test coverage threshold", "All production code must have a minimum unit test coverage of 80% (statement coverage)."),
    _r("Integration test patterns", "Integration tests must follow the approved patterns defined in the AAE Testing Framework.", REC),
    _r("Contract testing requirements", "Contract tests are required for all internal and external service integrations."),
    _r("UI component testing", "All reusable UI components must have corresponding UI tests using the approved test library.", REC),
    _r("Test data management", "Tests must use managed test data sets from the Test Data Service. No hardcoded credentials or sensitive data in tests."),
    _r("Test reporting and quality gates", "Test results must be published to the AAE Quality Dashboard. Builds must pass defined quality gates."),
    # test-case design (knowledge/test_analysis_agent_open_sources_reference.md)
    _r("Atomic, independent and deterministic test cases", "A test case verifies one behaviour, does not depend on other cases or their order, and gives the same result on every run."),
    _r("Traceable test cases", "Every test case names the requirement or acceptance criterion it verifies; the automated test carries the test-case id in its name."),
    _r("Observable expected results", "The expected result of a test case is specific and observable, so the test checks itself."),
    _r("Cover positive, negative and boundary behaviour", "Test valid and invalid partitions and the boundaries of every ordered range (equivalence partitioning with boundary value analysis)."),
    _r("Systematic techniques for rules and states", "Use decision tables when conditions interact and state-transition tests for workflows and status changes.", REC),
    _r("Reproducible test data", "Keep valid and invalid data sets parameterised (CSV where they are exchanged) and record how they were generated, including any seed."),
]
CODING: dict[str, list[Rule]] = {
    "Python": [
        _r("Format and lint with ruff", "Code must pass `ruff format` and `ruff check` with the organisation configuration before merge."),
        _r("Type-annotate public APIs", "All public functions, methods and module-level constants must have type hints; run mypy or pyright in CI."),
        _r("No bare except", "Catch specific exceptions; never use bare `except:` or swallow exceptions silently."),
        _r("Pin dependencies", "Use a lock file (uv/poetry/pip-tools) and a virtual environment; no unpinned production dependencies."),
        _r("Use logging, not print", "Use the `logging` module with structured messages; `print` is not allowed in library or service code.", REC),
        _r("Docstrings for public modules", "Public modules, classes and functions need a short docstring describing purpose and behaviour.", REC),
    ],
    "Spring Boot": [
        _r("Use constructor injection", "Always use constructor-based dependency injection instead of field injection."),
        _r("Property naming convention", "Use kebab-case for property names in application.yml and @Value annotations.", REC),
        _r("Avoid @Autowired on fields", "Field injection is discouraged. Use constructor or setter injection instead."),
        _r("Loggers must be private static final", "Use private static final Logger for class logging.", REC),
        _r("Externalise configuration", "Environment-specific values must come from profiles or environment variables, not from code."),
    ],
    "Java": [
        _r("Follow the Google Java Style", "Use the organisation formatter configuration; naming: classes PascalCase, methods and variables camelCase, constants UPPER_SNAKE."),
        _r("Prefer immutability", "Make fields final where possible and favour immutable value objects and records.", REC),
        _r("Do not return null collections", "Return empty collections instead of null; use Optional for absent single values."),
        _r("Use try-with-resources", "Every AutoCloseable must be managed with try-with-resources."),
        _r("No System.out / printStackTrace", "Use the SLF4J logger; do not print to stdout or call printStackTrace()."),
        _r("Override equals and hashCode together", "Classes that override equals must also override hashCode consistently.", REC),
    ],
    "Unix": [
        _r("Strict mode in shell scripts", "Bash scripts must start with a shebang and `set -euo pipefail`."),
        _r("Quote variable expansions", "Always quote variable expansions (\"$var\") unless word splitting is intended and commented."),
        _r("Pass shellcheck", "Scripts must pass shellcheck with no errors in CI."),
        _r("Idempotent scripts", "Provisioning and deployment scripts must be safe to run repeatedly."),
        _r("Least privilege", "Do not run services as root; use dedicated service accounts and restrictive file modes (umask 027)."),
        _r("No hard-coded paths or secrets", "Take paths and credentials from arguments, environment or the secret manager.", REC),
    ],
}


def seed_standards(store: "StandardsStore") -> None:
    def publish(sid: str, rules: list[Rule], owner: str, applies: str, when: str, who: str) -> None:
        store.save_draft(sid, Content(rules=rules, metadata=Metadata(owner=owner, applies_to=applies, tags=[]), notes=""),
                         version_notes="Initial published version", reviewers=["u-local"], by=who)
        v = store.publish(sid, by=who)
        store._db.execute("UPDATE standard_versions SET published_at=?, created_at=?, updated_at=? WHERE id=?", (when, when, when, v.id))

    for cat, rules, owner, applies in (("security", SECURITY, "Security Team", "All applications and services"),
                                       ("architecture", ARCHITECTURE, "Architecture Board", "All services"),
                                       ("testing", TESTING, "Quality Engineering", "All AAE applications")):
        s = store.create(cat, by="Alex Morgan")
        publish(s.id, rules, owner, applies, "2024-05-10T09:00:00+00:00", "Alex Morgan")
    for tech, rules in CODING.items():
        s = store.create("coding", tech, by="Alex Morgan")
        publish(s.id, rules, "Engineering Standards Guild", f"All {tech} code", "2024-05-12T09:00:00+00:00", "Alex Morgan")
    # A work-in-progress draft, like a real backlog of changes
    sb = "coding-spring-boot"
    base = store.latest_published(sb).content.model_copy(deep=True)
    base.rules[1].description = "Use kebab-case for property names in application.yml and @Value annotations; keys must be lowercase."
    base.rules.append(_r("Use Spring Boot starters", "Prefer official starters over individual dependencies; no version overrides without an exception.", REC))
    store.save_draft(sb, base, version_notes="Clarify property naming and add starter guidance.", reviewers=["u-local"], by="Taylor Kim")
