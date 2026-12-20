# Enterprise Python Coding Standards

| Field            | Value                                                          |
|------------------|----------------------------------------------------------------|
| Version          | 2.0 (consolidated)                                             |
| Effective date   | November 2026                                                  |
| Status           | Approved — Mandatory for all production code                   |
| Audience         | All engineers contributing to Python codebases                 |
| Document owner   | Architecture Team / Architecture Review Board (ARB)            |
| Applies to       | Services, libraries, jobs, CLIs, scripts, data pipelines, infrastructure-as-code written in Python, and notebooks promoted to production |
| Review cadence   | Annually, and on every Python minor-version upgrade            |

---

## Table of Contents

1. [Purpose, Goals & Scope](#1-purpose-goals--scope)
2. [Requirement Levels](#2-requirement-levels)
3. [Language & Runtime](#3-language--runtime)
4. [Project Structure & Architecture](#4-project-structure--architecture)
5. [Dependency & Environment Management](#5-dependency--environment-management)
6. [Formatting & Layout](#6-formatting--layout)
7. [Naming Conventions](#7-naming-conventions)
8. [Pythonic Idioms & Language Features](#8-pythonic-idioms--language-features)
9. [Type Hints & Static Analysis](#9-type-hints--static-analysis)
10. [Documentation & Comments](#10-documentation--comments)
11. [Functions, Classes & Design Principles](#11-functions-classes--design-principles)
12. [Error & Exception Handling](#12-error--exception-handling)
13. [Logging & Observability](#13-logging--observability)
14. [Configuration & Secrets](#14-configuration--secrets)
15. [Security Standards](#15-security-standards)
16. [Data Privacy & Sensitive Data Handling](#16-data-privacy--sensitive-data-handling)
17. [Data Validation & Serialization](#17-data-validation--serialization)
18. [Database & Persistence](#18-database--persistence)
19. [Concurrency & Asynchronous Code](#19-concurrency--asynchronous-code)
20. [Resilience & External Integrations](#20-resilience--external-integrations)
21. [Messaging & Event-Driven Systems](#21-messaging--event-driven-systems)
22. [API Design (REST/HTTP/gRPC)](#22-api-design-resthttpgrpc)
23. [CLI Tools, Scripts & Automation](#23-cli-tools-scripts--automation)
24. [Testing Standards](#24-testing-standards)
25. [Performance & Resource Management](#25-performance--resource-management)
26. [Data Pipelines & Notebooks](#26-data-pipelines--notebooks)
27. [AI-Assisted Development & GenAI Integration](#27-ai-assisted-development--genai-integration)
28. [Version Control & Code Review](#28-version-control--code-review)
29. [CI/CD Quality Gates](#29-cicd-quality-gates)
30. [Packaging, Versioning & Release](#30-packaging-versioning--release)
31. [Containerization & Deployment](#31-containerization--deployment)
32. [Deprecation & Backward Compatibility](#32-deprecation--backward-compatibility)
33. [Anti-Patterns Catalogue](#33-anti-patterns-catalogue)
34. [Exceptions & Waivers](#34-exceptions--waivers)
- [Appendix A — Reference Tool Configuration](#appendix-a--reference-tool-configuration)
- [Appendix B — Pull Request Checklist](#appendix-b--pull-request-checklist)
- [Appendix C — References](#appendix-c--references)
- [Appendix D — Revision History & Consolidation Notes](#appendix-d--revision-history--consolidation-notes)

---

## 1. Purpose, Goals & Scope

This document defines the mandatory coding standards for all Python code written in enterprise projects. The goals are:

- **Consistency** across teams and repositories
- **Readability and maintainability** by any engineer, at any time
- **Security by default**
- **Testability and reliability**
- **Performance awareness**
- **Operability** — code that is observable, configurable, and safe to deploy
- **Ease of onboarding and code review**

Rules of application:

- Baseline: **PEP 8**, **PEP 257**, **PEP 484** and related typing PEPs. Where this document is silent, PEP 8 applies; where it conflicts with PEP 8, **this document wins**.
- These standards apply to application code, libraries, scripts, infrastructure-as-code written in Python, and data pipelines.
- **Automation first:** if a rule can be enforced by a tool, it **MUST** be enforced in pre-commit and CI rather than in code review.
- Exceptions require documented architectural approval (see §34).

---

## 2. Requirement Levels

Keywords follow [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119):

| Keyword                  | Meaning                                                         |
|--------------------------|-----------------------------------------------------------------|
| **MUST / MUST NOT**      | Mandatory. Violations block merge.                              |
| **SHOULD / SHOULD NOT**  | Strong default. Deviation requires justification in the PR.     |
| **MAY**                  | Optional; team discretion.                                      |

---

## 3. Language & Runtime

- **Minimum Python version: 3.11**, or the version officially supported by the organization if higher.
- **New projects MUST start on 3.12 or later** — the latest stable version that has passed internal security and compatibility validation.
- **MUST** use a CPython version in active or security support per the [Python release schedule](https://devguide.python.org/versions/). Projects **MUST** upgrade before their version reaches end-of-life, and **SHOULD** stay within one minor version of the latest approved release.
- All code **MUST** be compatible with the project's declared minimum version, pinned consistently in:
  - `pyproject.toml` → `requires-python`
  - `.python-version`
  - the container base image tag
  - `ruff` `target-version` and `mypy` `python_version`
- `from __future__ import annotations` **MAY** be used where postponed evaluation helps (forward references, import cycles in type hints). It is unnecessary on Python versions where deferred annotation evaluation is the default. Be aware that it breaks libraries that evaluate annotations at runtime in some edge cases; Pydantic and FastAPI models **SHOULD** be tested when it is enabled.
- **MUST NOT** use Python 2 constructs or compatibility shims (`six`, other `__future__` imports).
- Version-gated features (e.g. PEP 695 `type` aliases and generic syntax need 3.12+, `@warnings.deprecated` needs 3.13+) **MUST** be used only when the project minimum supports them; otherwise use `typing_extensions`.

---

## 4. Project Structure & Architecture

### 4.1 Standard layout

The `src/` layout is **mandatory** for new projects. It prevents accidental imports of the working directory.

```text
project_root/
├── pyproject.toml          # Single source of truth: metadata, deps, tool config
├── uv.lock                 # Committed lock file (applications)
├── .python-version
├── .pre-commit-config.yaml
├── .env.example            # Dummy values only
├── README.md
├── CHANGELOG.md
├── CODEOWNERS
├── Dockerfile
├── src/
│   └── package_name/
│       ├── __init__.py
│       ├── py.typed            # Marks the package as typed
│       ├── main.py             # Entry point / composition root only
│       ├── domain/             # Core business logic: entities, value objects, domain services, ports
│       ├── application/        # Use cases / services / orchestration
│       ├── infrastructure/     # Adapters: DB repositories, external API clients, messaging, config
│       │   ├── persistence/
│       │   ├── clients/
│       │   └── config.py
│       └── api/                # Entry points: HTTP/gRPC routes, CLI commands, consumers; DTOs
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   └── conftest.py
├── docs/
│   └── adr/                    # Architecture Decision Records
└── scripts/                    # Dev/ops scripts — never imported by src
```

### 4.2 Architecture rules (clean / hexagonal)

- Dependency direction: `api` → `application` → `domain` ← `infrastructure`.
- **`domain` MUST remain free of infrastructure concerns.** It **MUST NOT** import frameworks, ORMs, HTTP clients, or `api`/`infrastructure` modules.
- `domain` defines **ports** (`Protocol` interfaces). `infrastructure` implements them as **adapters**. `application` depends on the ports, never on concrete adapters.
- Wiring of concrete implementations happens only in the **composition root** (`main.py` / app factory).
- **MUST NOT** create circular imports. Layer contracts **MUST** be enforced with `import-linter` for any service with more than one layer.
- Modules **SHOULD** stay under ~500 lines. Packages **SHOULD** be organized by feature or bounded context, not by technical type alone, once they grow.
- `utils`/`common` modules **MUST NOT** become dumping grounds. Domain-specific helpers belong in their domain package.
- `__init__.py` **SHOULD** be empty or only re-export the public API with an explicit `__all__`.

---

## 5. Dependency & Environment Management

- **MUST** declare all dependencies in `pyproject.toml` (PEP 621) as the single source of truth. `setup.py` or a hand-maintained `requirements.txt` as source of truth is prohibited for new projects.
- Approved managers: **`uv`** (default for new projects), `poetry`, or `pip-tools` (existing projects).
- **Applications MUST** commit a lock file that pins exact versions, including transitive dependencies, ideally with hashes.
- **Libraries MUST** use compatible release ranges (`>=1.4,<2`) and **MUST NOT** pin exact versions.
- **MUST** separate dependency groups: runtime, `dev`, `test`, `docs`.
- **MUST** resolve packages only from the enterprise-approved package index or proxy.
- **MUST** use isolated virtual environments. **MUST NOT** install into the system interpreter.
- New third-party dependencies **MUST** be evaluated for license compatibility (§15.8), maintenance status (recent releases, active maintainers), known CVEs, and transitive footprint. **Prefer well-maintained, actively supported packages**, and prefer the standard library when it is adequate.
- **Non-standard or critical dependencies MUST be documented** in the README (purpose, owner, why chosen over alternatives) or in an ADR.
- Dependency updates **MUST** be automated (Renovate/Dependabot) and reviewed at least monthly. Security patches **MUST** be applied within the SLA in §15.7.

---

## 6. Formatting & Layout

### 6.1 Tooling

| Concern          | Standard tool              | Permitted alternative (existing projects) |
|------------------|----------------------------|-------------------------------------------|
| Formatter        | `ruff format`              | `black`                                   |
| Linter           | `ruff check`               | —                                         |
| Import sorting   | `ruff` (isort rules)       | `isort` (black profile)                   |

A project **MUST** use exactly one formatter and one import sorter, configured in `pyproject.toml`.

### 6.2 Line length

- **Target: 100 characters.** The formatter wraps code to this limit.
- **Hard limit: 120 characters** (lint rule `E501` set to 120). This covers long strings, URLs, and comments the formatter cannot wrap. Anything longer needs a justified `# noqa: E501`.

### 6.3 Whitespace & layout

- Indentation: **4 spaces. Never tabs.**
- Blank lines:
  - **2** blank lines between top-level functions and classes.
  - **1** blank line between methods inside a class.
  - **1** blank line between logical sections inside a function, when it improves readability. If a function needs many sections, split it.
- No trailing whitespace. Files are UTF-8 and end with a single newline.
- Follow PEP 8 whitespace rules strictly (formatter-enforced).

### 6.4 Quotes & trailing commas

- **Double quotes** for strings (formatter-enforced). Use single quotes only to avoid escaping (`'He said "hi"'`).
- **Trailing commas** in multi-line collections, function signatures, and calls (the "magic trailing comma" keeps one item per line and improves diffs).

### 6.5 Imports

- Order: **standard library → third-party → first-party/local**, each group separated by a blank line (tool-enforced).
- **Absolute imports preferred.** Relative imports are allowed only within a package with a clear internal structure (`from .models import Order`).
- **One import statement per line** (`import os` and `import sys` on separate lines). Several related names from one module may share a line: `from collections.abc import Iterable, Mapping`.
- **Never** use wildcard imports (`from module import *`).
- **SHOULD** import modules rather than names when it makes the origin clearer (`import datetime as dt`).
- Imports needed only for type checking **SHOULD** go under `if TYPE_CHECKING:`.
- **MUST NOT** perform work with side effects at import time: no I/O, network calls, or heavy computation.

### 6.6 Suppressions

`# noqa`, `# type: ignore`, `# nosec`, and `# pragma: no cover` **MUST** be rule-specific and justified:

```python
result = eval_expr(tree)  # noqa: S307 -- input is AST-validated in parse_safe()
value = legacy.fetch()    # type: ignore[no-any-return] -- untyped SDK, see PROJ-1234
```

Bare `# noqa` or `# type: ignore` **MUST NOT** be used. Ignoring type checker or linter warnings without justification is an anti-pattern (§33).

---

## 7. Naming Conventions

| Entity                         | Convention                     | Example                                |
|--------------------------------|--------------------------------|----------------------------------------|
| Packages                       | `lowercase`, short; `snake_case` if needed | `billing`, `user_service`   |
| Modules                        | `snake_case`                   | `user_service.py`                      |
| Classes / Protocols            | `PascalCase`                   | `OrderProcessor`, `RateProvider`       |
| Exceptions                     | `PascalCase` + `Error` suffix  | `PaymentDeclinedError`                 |
| Functions / methods            | `snake_case`, verb-led         | `calculate_total()`                    |
| Variables / parameters         | `snake_case`, noun-led         | `user_id`                              |
| Constants (module-level)       | `UPPER_SNAKE_CASE`             | `MAX_RETRY_ATTEMPTS`                   |
| Enum members                   | `UPPER_SNAKE_CASE`             | `OrderStatus.SHIPPED`                  |
| Private / internal members     | `_leading_underscore`          | `_internal_cache`, `_build_payload()`  |
| Name-mangled                   | `__double_leading` — avoid unless needed to prevent subclass clashes | — |
| Type variables                 | `T`, or `PascalCase` + descriptive | `T`, `ResponseT`, `KeyT`           |
| Type aliases                   | `PascalCase`                   | `JsonDict`                             |
| Test functions                 | `test_<unit>_<scenario>_<expected>` | `test_total_with_discount_returns_net` |
| Test files                     | `test_<module>.py`             | `test_order_processor.py`              |

Rules:

- **Use domain language** (ubiquitous language from the business) rather than technical abbreviations: `policy_holder`, not `ph_rec`.
- Boolean variables and functions **MUST** read as predicates: `is_valid`, `has_permission`, `can_retry`, `should_notify`.
- Single-letter names are allowed only in very short scopes (loop indices `i`, `j`; comprehensions; mathematical notation).
- **MUST NOT** shadow built-ins (`id`, `type`, `list`, `input`, `filter`, `hash`, `format`).
- Abbreviations are allowed only when universally understood (`id`, `url`, `http`, `db`, `api`, `io`).
- Names **SHOULD** include units when ambiguous: `timeout_seconds`, `size_bytes`, `amount_cents`.
- Collections **SHOULD** be plural (`orders`); mappings **SHOULD** describe both sides (`price_by_sku`).

---

## 8. Pythonic Idioms & Language Features

- **Strings:** use f-strings for formatting (except in logging calls, §13.1). **MUST NOT** use `%` or `.format()` in new code outside logging.
- **Iteration:** use `enumerate()` instead of manual counters, and `zip(..., strict=True)` when lengths must match. Iterate over items directly, not over `range(len(x))`.
- **Comprehensions:** prefer them for simple transforms and filters. If a comprehension needs more than one `for` or an `if/else`, or exceeds ~2 lines, use a loop or a named helper.
- **Truthiness:** use `if items:` for emptiness. Use `is None` / `is not None` for None checks. **MUST NOT** compare booleans with `== True`.
- **Unpacking:** prefer tuple unpacking and `*rest` over index access.
- **`match` statements** **SHOULD** be used for structural matching over tagged data or ASTs, not as a replacement for a simple `if/elif`.
- **Walrus operator (`:=`)** **MAY** be used where it removes duplication (e.g. regex match then use). **MUST NOT** be used in ways that hurt readability.
- **Standard library first:** `pathlib` for paths, `dataclasses` for records, `enum` for fixed sets, `itertools`/`functools` for iteration and caching, `contextlib` for context managers, `collections` for specialized containers.
- **File I/O MUST specify `encoding="utf-8"`** explicitly when opening text files.
- **Dates/times:** use timezone-aware datetimes only, in **UTC** internally (`datetime.now(tz=UTC)`). Convert to local time only at presentation. **MUST NOT** use `datetime.utcnow()` or naive datetimes across module boundaries.
- **Money/precision:** use `decimal.Decimal` with explicit quantization and rounding mode. **MUST NOT** use `float` for currency.
- **Equality and hashing:** objects that define `__eq__` **MUST** also define `__hash__` correctly, or be unhashable.
- **MUST NOT** use `global` or `nonlocal` for business state.

---

## 9. Type Hints & Static Analysis

- **MUST** annotate all public functions, methods, and class attributes, including `-> None` returns.
- **SHOULD** annotate internal/private code too. Under `mypy --strict` this becomes mandatory for any module on the strict list, which **MUST** include all new modules.
- **MUST** pass `mypy --strict` (or `pyright` strict) in CI with zero errors. Legacy modules may sit on a ratcheting allow-list that only shrinks.
- **MUST** ship a `py.typed` marker in every internal library.
- Use modern syntax:
  - `list[str]`, `dict[str, int]`, `tuple[int, ...]` — not `typing.List`/`Dict`/`Tuple` (PEP 585).
  - `X | None` — not `Optional[X]` (PEP 604), in new code.
  - PEP 695 `type` aliases and generic syntax only on 3.12+ projects.
- **Functions that can return `None` MUST say so explicitly** (`-> User | None`). Callers **MUST** handle the `None` case; the type checker enforces this.
- **Accept abstract, return concrete:** parameters typed with `collections.abc` (`Iterable`, `Sequence`, `Mapping`), return values typed as concrete `list`/`dict`.
- **Use `Protocol`** for structural typing of dependencies (ports). Prefer it to ABC inheritance.
- **MUST** minimise `Any`. Each `Any` in a public signature needs a justification. Prefer `object`, `TypeVar`, `TypedDict`, or a model.
- **SHOULD** use:
  - `Final` for constants
  - `Literal` for fixed string sets
  - `NewType` for semantic identifiers (`UserId = NewType("UserId", str)`)
  - `@override` (from `typing` on 3.12+, otherwise `typing_extensions`) on overridden methods
  - `TypedDict` for typed dict payloads you cannot model as a class
  - `Self` for fluent/builder return types
- `cast()` is a code smell. Use it only at trust boundaries, with a comment.

```python
from collections.abc import Sequence
from decimal import Decimal
from typing import Final, Protocol

DEFAULT_CURRENCY: Final = "USD"


class RateProvider(Protocol):
    def get_rate(self, source: str, target: str) -> Decimal: ...


def get_user_by_id(user_id: str, *, active_only: bool = True) -> User | None:
    ...


def convert(amounts: Sequence[Decimal], provider: RateProvider, target: str) -> list[Decimal]:
    rate = provider.get_rate(DEFAULT_CURRENCY, target)
    return [amount * rate for amount in amounts]
```

---

## 10. Documentation & Comments

### 10.1 Module docstrings

**Every module MUST have a module-level docstring** describing its purpose and responsibilities. Test modules are exempt.

### 10.2 Function & class docstrings (PEP 257)

- Public APIs (modules, classes, functions, methods) **MUST** have docstrings.
- **Google style is the enterprise default.** NumPy style is permitted for scientific/data projects if used consistently across the whole project (configured in `ruff` `pydocstyle.convention`).
- A docstring includes:
  - a **one-line summary** in the imperative mood, ending with a period;
  - a **detailed description** if the behaviour is non-trivial (the *what* and *why*, not the *how*);
  - **`Args`, `Returns`/`Yields`, `Raises`** sections. Do not restate type hints in prose;
  - an **`Examples`** section (doctest-style) for complex public APIs and library entry points.
- Class docstrings describe the responsibility and invariants. `__init__` arguments are documented in the class docstring.

```python
def reserve_inventory(sku: str, quantity: int, *, warehouse_id: str) -> Reservation:
    """Reserve stock for an order line, holding it for the checkout window.

    Reservations expire automatically after ``RESERVATION_TTL`` unless confirmed.

    Args:
        sku: Stock-keeping unit identifier.
        quantity: Units to reserve. Must be positive.
        warehouse_id: Warehouse from which stock is drawn.

    Returns:
        The created reservation, including its expiry timestamp.

    Raises:
        InsufficientStockError: If available stock is below ``quantity``.
        ValueError: If ``quantity`` is not positive.

    Examples:
        >>> reservation = reserve_inventory("SKU-1", 2, warehouse_id="WH-EU-1")
        >>> reservation.quantity
        2
    """
```

### 10.3 Comments

- **Code should be self-documenting.** Clear names and small functions come first.
- Comments explain **why**, not **what**: intent, constraints, trade-offs, links to specs or incidents.
- **TODO/FIXME comments MUST include a ticket reference:** `# TODO(TICKET-123): remove after v2 migration`.
- **MUST NOT** commit commented-out code. Version control remembers it.

### 10.4 Repository documentation

Every repository **MUST** include:

- `README.md`: purpose, owning team and contact, local setup, how to run and test, configuration reference, critical dependencies, runbook/on-call link.
- `CHANGELOG.md` following [Keep a Changelog](https://keepachangelog.com/).
- `CODEOWNERS`.
- `docs/adr/` with Architecture Decision Records (Context → Decision → Consequences) for significant decisions and waivers.
- API documentation: OpenAPI for HTTP services, `.proto` files for gRPC, generated reference docs for libraries (`mkdocs` + `mkdocstrings`).

---

## 11. Functions, Classes & Design Principles

### 11.1 Functions

- **SHOULD** do one thing. Target ≤ 40 lines. Cyclomatic complexity **MUST** be ≤ 10; nesting depth **SHOULD** be ≤ 3.
- **SHOULD** take ≤ 5 parameters; beyond that, group them into a dataclass or model.
- **MUST** use keyword-only arguments (`*`) for boolean flags and optional configuration.
- **MUST NOT** use mutable default arguments:

```python
# ❌ Prohibited
def add_item(item: str, items: list[str] = []) -> list[str]: ...

# ✅ Required
def add_item(item: str, items: list[str] | None = None) -> list[str]:
    items = [] if items is None else items
    ...
```

- **SHOULD** use guard clauses and return early instead of deep nesting.
- **SHOULD** keep domain functions pure. Push side effects (I/O, time, randomness, environment) to the edges and inject them.
- **MUST NOT** use boolean parameters that switch between two unrelated behaviours. Write two functions instead.

### 11.2 Classes

- **SHOULD** use `@dataclass(frozen=True, slots=True)` or Pydantic models for data carriers, and prefer immutability.
- **SHOULD** favour composition over inheritance. Inheritance depth **SHOULD NOT** exceed 2 levels in application code.
- **MUST** use **dependency injection** through constructor parameters. **MUST NOT** instantiate infrastructure (DB sessions, HTTP clients) inside business logic.
- **MUST NOT** use global mutable state or module-level singletons that hold I/O resources, except through the composition root.
- **SHOULD** use `Enum`/`StrEnum` instead of magic strings and numbers.
- Use `@property` only for cheap, side-effect-free computations.
- Classes **SHOULD** have a single responsibility. A class over ~300 lines or 15 public methods is a "god class" candidate and must be justified or split.

### 11.3 Principles

- **SOLID**, **KISS**, **YAGNI**.
- **DRY** — avoid copy-paste code and prefer composition and well-named abstractions, but prefer duplication over the wrong abstraction (rule of three).
- **Explicit over implicit** (PEP 20). Metaprogramming, monkey-patching, custom metaclasses, and import-time side effects in production code need ARB approval.
- **Fail fast:** validate preconditions early and raise immediately with a clear message, rather than propagating invalid state.
- Use **context managers** (`with`) for every resource: files, locks, connections, sessions, temp directories.

---

## 12. Error & Exception Handling

### 12.1 Rules

- **MUST** define a domain-specific exception hierarchy per package, rooted in a single base exception:

```python
class BillingError(Exception):
    """Base for all billing-domain errors."""


class PaymentDeclinedError(BillingError):
    def __init__(self, payment_id: str, reason: str) -> None:
        super().__init__(f"Payment {payment_id} declined: {reason}")
        self.payment_id = payment_id
        self.reason = reason
```

- **Never** use bare `except:`.
- **Prefer specific exceptions.** Catch the narrowest type possible and keep `try` blocks minimal.
- **MUST NOT** catch broad `Exception`/`BaseException` except at **process or request boundaries** (top-level handler, worker loop, task runner). There it **MUST** be logged with the traceback and either re-raised or converted into a controlled error response.
- **MUST NOT** silently swallow exceptions (`except X: pass`). If suppression is intended, use `contextlib.suppress(SpecificError)` with a comment explaining why.
- **MUST** chain exceptions when translating them: `raise NewError(...) from original`.
- **Translate at the adapter boundary:** infrastructure exceptions (e.g. `sqlalchemy.exc.IntegrityError`, `httpx.TimeoutException`) **MUST** be converted to domain or application exceptions so the domain never sees vendor types.
- **MUST NOT** use exceptions for normal control flow.
- **MUST NOT** use `assert` for runtime validation, because asserts are stripped under `-O`. Raise explicitly.
- Use `ExceptionGroup` / `except*` to handle failures from concurrent tasks.
- **Fail fast and explicitly.** Do not return sentinel values (`-1`, `""`, `False`) to signal errors.

### 12.2 Logging exceptions — "log once, with context"

- **Exceptions MUST be logged with context** (operation, relevant IDs, correlation ID) **exactly once**: at the boundary where the error is handled or converted into a response.
- When re-raising or converting, **add context to the new exception** (message, attributes, `from` chaining) rather than logging at every layer. Logging *and* re-raising at each layer produces duplicate, noisy logs.
- Use `logger.exception(...)` inside `except` blocks so the traceback is captured.
- Error messages returned to external callers **MUST NOT** leak secrets, PII, stack traces, SQL, or internal topology.

---

## 13. Logging & Observability

### 13.1 Logging

- **MUST** use the standard `logging` module or an approved structured wrapper (`structlog`). **MUST NOT** use `print()` in production code (ruff `T20`).
- **MUST** obtain one logger per module: `logger = logging.getLogger(__name__)`.
- **Structured JSON logging is required in production services.** Mandatory fields: `timestamp` (UTC ISO-8601), `level`, `logger`, `message`, `service`, `environment`, `version`, `trace_id`, `span_id`, and **`correlation_id` / `request_id`**.
- **Correlation/request IDs MUST be present in all log records.** Propagate them through `contextvars` so they flow across async tasks and threads.
- **MUST** use lazy formatting in log calls: `logger.info("Order %s created", order_id)`, not f-strings (ruff `G` rules).
- **MUST NOT** log sensitive data: PII, credentials, tokens, session IDs, full card numbers, or full request/response bodies that may contain secrets. Apply a central redaction filter (§16).
- Libraries **MUST NOT** configure logging handlers (only add a `NullHandler` if needed). Only applications configure logging, at the entry point.

| Level      | Use for                                                                    |
|------------|----------------------------------------------------------------------------|
| `DEBUG`    | Development diagnostics. Off in production by default.                     |
| `INFO`     | Normal operational and business events (order placed, job completed)       |
| `WARNING`  | Recoverable issues (retry succeeded, fallback used, deprecated usage)      |
| `ERROR`    | Failures that affect functionality for a request or operation              |
| `CRITICAL` | System-level failures; service unusable; page on-call                      |

### 13.2 Metrics, tracing & health

- Services **MUST** be instrumented with **OpenTelemetry** for traces and metrics.
- **MUST** propagate W3C trace context across HTTP, gRPC, messaging, and async boundaries.
- **MUST** emit **RED metrics** (Rate, Errors, Duration) for every inbound endpoint and outbound dependency. Queue consumers also emit lag and DLQ depth.
- **MUST** expose `/health/live` (process alive) and `/health/ready` (dependencies reachable) endpoints.
- **MUST** define **SLOs** (availability, p95/p99 latency, error rate) with alerting on error-budget burn.
- Metric label/attribute cardinality **MUST** be bounded. Never use user IDs or raw URLs as labels.

### 13.3 Audit logging

- Security-relevant events (authentication, authorization failures, privilege changes, access to sensitive records, admin actions) **MUST** be written to a dedicated audit log stream: tamper-evident, with the actor, action, target, timestamp, and outcome.

---

## 14. Configuration & Secrets

- **MUST** follow [12-Factor](https://12factor.net/config) configuration: config comes from the environment, never from code. **Hardcoded configuration is an anti-pattern** (§33).
- **MUST** load configuration through a single typed settings object (`pydantic-settings`), validated at startup. Fail fast on missing or invalid config.

```python
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BILLING_", frozen=True)

    database_url: SecretStr
    request_timeout_seconds: float = 5.0
    feature_new_pricing: bool = False
```

- **Never hardcode secrets**, credentials, connection strings, or environment-specific URLs.
- **MUST** source secrets from the enterprise secret manager (AWS Secrets Manager, HashiCorp Vault, Azure Key Vault, GCP Secret Manager), injected at runtime. Prefer short-lived, workload-identity-based credentials over static keys.
- **MUST** use `SecretStr` or an equivalent wrapper so secrets are never accidentally printed or logged.
- Secrets **MUST** be rotatable without a code change; applications **SHOULD** reload rotated secrets without a restart.
- `.env` files are for **local development only**. They **MUST** be git-ignored, and a `.env.example` with dummy values **MUST** be committed.
- User-facing feature flags **MUST** go through the enterprise feature-flag service. Flags **MUST** have an owner and a removal date.

---

## 15. Security Standards

Aligned with **OWASP Top 10**, **OWASP ASVS**, and the enterprise secure SDLC.

### 15.1 Prohibited constructs

| Prohibited                                              | Use instead                                         |
|---------------------------------------------------------|-----------------------------------------------------|
| `eval()`, `exec()`, `compile()` on external input       | Explicit parsing; `ast.literal_eval` for literals   |
| `pickle`, `marshal`, `shelve`, `dill` on untrusted data | JSON / validated Pydantic models                    |
| `yaml.load()`                                           | `yaml.safe_load()`                                  |
| `subprocess(..., shell=True)`, `os.system()`, `os.popen()` | `subprocess.run([...], shell=False, check=True, timeout=...)` |
| String-built or concatenated SQL                        | Parameterized queries / ORM exclusively             |
| `random` for tokens, IDs, nonces                        | `secrets` module                                    |
| `hashlib.md5`/`sha1` for security                       | SHA-256+; `argon2-cffi`/`bcrypt` for passwords      |
| Custom/home-grown cryptography                          | `cryptography` library, high-level recipes (Fernet, AES-GCM) |
| `verify=False` on HTTP clients                          | Verified TLS with the corporate CA bundle           |
| `xml.etree`/`lxml` on untrusted XML                     | `defusedxml`                                        |
| `tempfile.mktemp()`                                     | `NamedTemporaryFile` / `mkstemp` / `TemporaryDirectory` |
| `assert` for auth or validation                         | Explicit checks that raise                          |
| `jinja2` without autoescape for HTML                    | `autoescape=True` / `select_autoescape()`           |

### 15.2 Input validation

- **MUST** validate and sanitize all external input at the boundary (HTTP, messages, files, env, CLI args, third-party API responses) against an explicit schema. Use allow-lists, not deny-lists.
- **MUST** set size limits on request bodies, uploads, archives (zip-bomb protection), and parsed payloads.
- **MUST** guard file paths against traversal: resolve the path and confirm it stays within an allowed root.
- Regular expressions applied to untrusted input **MUST** avoid catastrophic backtracking (ReDoS). Bound the input length and review nested quantifiers.
- Output **MUST** be encoded for its context (HTML, SQL, shell, logs) to prevent injection.

### 15.3 Network & outbound calls

- **MUST** set explicit timeouts on every outbound call (§20).
- **MUST** protect against SSRF when fetching user-supplied URLs: allow-list the hosts and block private, link-local, and metadata IP ranges.
- **MUST** use TLS 1.2+ for all external communication, and mTLS where the platform mandates it for service-to-service traffic.

### 15.4 Authentication & authorization

- **MUST** integrate with the enterprise identity provider (OIDC/OAuth2). **MUST NOT** build custom authentication schemes.
- **MUST** validate JWTs fully: signature, `iss`, `aud`, `exp`, `nbf`, and an allowed algorithm list (never `none`).
- **MUST** enforce authorization server-side on every request, deny by default, at the object level (prevents IDOR/BOLA).
- **MUST** compare secrets and tokens with `hmac.compare_digest`.

### 15.5 Least privilege

- Apply the **principle of least privilege** to all external systems, service accounts, IAM roles, database users, API keys, and container runtimes.
- Each service **MUST** have its own identity. Shared credentials across services are prohibited.

### 15.6 Supply chain

- All dependencies **MUST** be pinned (lock file with hashes for applications) and **scanned for vulnerabilities** in CI (`pip-audit` or the enterprise SCA tool).
- **MUST** generate an **SBOM** (CycloneDX) for every release artifact.
- **SHOULD** sign build artifacts and container images, and verify provenance (SLSA-aligned).
- **MUST** check new package names for typosquatting before adding them.

### 15.7 Vulnerability remediation SLAs

| Severity | Fix deadline (from disclosure/detection) |
|----------|------------------------------------------|
| Critical | 7 days                                   |
| High     | 30 days                                  |
| Medium   | 90 days                                  |
| Low      | Next scheduled maintenance               |

Regular dependency updates and security scanning are **mandatory**. Missing an SLA requires a waiver (§34).

### 15.8 Licensing

- Permitted without review: MIT, BSD, Apache-2.0, ISC, PSF, MPL-2.0.
- Requires Legal review: LGPL, EPL, CDDL.
- **Prohibited** in distributed software without Legal approval: GPL, AGPL, SSPL, and code with no license.

---

## 16. Data Privacy & Sensitive Data Handling

- All data **MUST** be classified per the enterprise data classification policy (e.g. Public / Internal / Confidential / Restricted). Code handling Confidential or Restricted data **MUST** be identified in the README.
- **Data minimisation:** collect, process, and store only the fields required for the purpose.
- PII and Restricted fields **MUST** be:
  - encrypted in transit (TLS) and at rest (platform encryption, plus field-level encryption for Restricted data);
  - masked or redacted in logs, traces, error messages, and analytics events;
  - excluded from cache keys, metric labels, and URLs/query strings.
- **MUST** implement retention and deletion rules (right to erasure where regulations such as GDPR/CCPA apply). Deletion **MUST** propagate to derived stores, caches, and search indexes.
- **MUST NOT** use production data in development or test environments unless it has been anonymised or synthesised through an approved process.
- Use dedicated types or wrappers (e.g. `SecretStr`, an `Email` value object with a masked `__repr__`) so sensitive values are not exposed by default.

---

## 17. Data Validation & Serialization

- **MUST** use **Pydantic v2** models (or approved alternatives such as `msgspec`/`attrs`) for all data crossing a boundary: API requests/responses, messages, config, files, and third-party responses.
- **MUST** keep transport models (DTOs), domain entities, and persistence models separate, with explicit mapping between them.
- External-boundary models **SHOULD** be immutable (`frozen=True`) and **SHOULD** reject unknown fields (`extra="forbid"`) for inbound requests. Be tolerant when reading third-party responses if their schema evolves.
- **MUST** serialize datetimes as ISO-8601 with an offset, money as a string-encoded decimal plus a currency code, and enums as their stable string values.
- External message/event schemas **MUST** be versioned and backward-compatible within a major version (additive changes only).

---

## 18. Database & Persistence

- **MUST** access databases only through the repository/adapter layer. Business logic **MUST NOT** issue queries directly.
- **MUST** use parameterized queries or the ORM (SQLAlchemy 2.x style) **exclusively**. Raw SQL requires bound parameters, never string concatenation or interpolation.
- **MUST** manage schema changes with versioned migrations (Alembic), reviewed like code and reversible where feasible.
- Migrations **MUST** be backward-compatible with the previous application version (**expand → migrate → contract**) to allow zero-downtime deploys.
- **MUST** use connection pooling with explicit pool size, overflow, and timeouts.
- **MUST** scope transactions explicitly (unit of work / context manager). No implicit autocommit in business flows.
- **MUST** watch for **N+1 query problems**: use eager loading and add query-count assertions in tests for critical paths.
- **MUST** use least-privilege DB credentials per service. DDL rights belong only to the migration role.
- Large reads **SHOULD** use server-side cursors, streaming, or pagination, never unbounded `SELECT *` into memory.

---

## 19. Concurrency & Asynchronous Code

### 19.1 Choosing the model

| Workload            | Approach                                                       |
|---------------------|----------------------------------------------------------------|
| I/O-bound, high concurrency | `asyncio` (async services)                             |
| CPU-bound           | `ProcessPoolExecutor`, task queue workers, or native extensions |
| Blocking I/O in sync code | `ThreadPoolExecutor` (bounded)                          |
| Long/background work | Task queue (Celery, Dramatiq, Arq, or the platform queue)     |

### 19.2 Async rules

- In async services, **I/O-bound public APIs SHOULD be `async def`**.
- **MUST NOT** call blocking I/O (sync HTTP clients, file I/O, sync DB drivers, `time.sleep`) inside coroutines. Use async libraries (`httpx.AsyncClient`, `asyncpg`, `aiofiles`) or offload with `asyncio.to_thread()`.
- **MUST** use **structured concurrency** with `asyncio.TaskGroup`. **MUST NOT** fire and forget `create_task()` without keeping a reference and handling its result.
- **MUST** apply timeouts with `asyncio.timeout()`.
- **MUST** handle cancellation properly: never swallow `asyncio.CancelledError`, and always release resources in `finally` / `async with`.
- **MUST** bound concurrency with `asyncio.Semaphore` or similar when fanning out to external systems.
- **MUST NOT** mix event loops or call `asyncio.run()` from inside running async code.

### 19.3 Shared state

- Avoid shared mutable state. Where it is unavoidable, protect it with locks (`threading.Lock` / `asyncio.Lock`) and document the invariant.
- Use `contextvars` (not thread-locals) for request-scoped context in async code.
- Background jobs **MUST** be idempotent and safe to retry.

---

## 20. Resilience & External Integrations

- Every outbound call (HTTP, gRPC, DB, cache, queue, cloud SDK) **MUST** have an explicit **timeout** (connect and read). No call may block indefinitely.
- **Retries** **MUST**:
  - apply only to transient failures (timeouts, 429, 502/503/504, connection resets) on **idempotent** operations;
  - use exponential backoff with jitter (e.g. `tenacity`);
  - have a maximum number of attempts and a total time budget;
  - respect `Retry-After` headers.
- **SHOULD** apply **circuit breakers** and **bulkheads** to critical dependencies, and degrade gracefully with fallbacks where the business allows.
- **MUST** reuse HTTP clients and connection pools (one client per dependency per process). Do not create a client per request.
- Third-party SDKs **MUST** be wrapped behind an adapter implementing a domain port. Vendor types **MUST NOT** leak into the domain or application layers.
- Outbound requests **MUST** carry the correlation ID and trace context.
- Rate limits of external APIs **MUST** be respected with client-side throttling.

---

## 21. Messaging & Event-Driven Systems

- Consumers **MUST** be **idempotent**: deduplicate by message ID or business key, because delivery is at-least-once.
- **MUST** use the **transactional outbox** pattern (or an equivalent) when a DB change and an event publish must be atomic. **MUST NOT** perform dual writes.
- **MUST** configure **dead-letter queues** with alerting. Poison messages **MUST NOT** block a partition or queue.
- Messages **MUST** have a versioned schema (JSON Schema, Avro, or Protobuf via the schema registry) and carry metadata: `message_id`, `type`, `version`, `occurred_at`, `correlation_id`, `trace context`.
- Producers **MUST** treat schemas as public contracts (§32).
- Consumers **MUST** ack only after processing succeeds, and **MUST** handle graceful shutdown without losing in-flight messages.
- Ordering assumptions **MUST** be explicit (partition keys) and documented.

---

## 22. API Design (REST/HTTP/gRPC)

- Standard frameworks: **FastAPI** for new HTTP services; Django/DRF in existing Django estates; `grpcio` for gRPC. Others require ARB approval.
- **MUST** publish an OpenAPI specification (HTTP) or `.proto` contract (gRPC). The contract is versioned and reviewed.
- **MUST** version APIs (`/v1/...` or package versioning for gRPC) and never break a published version.
- **MUST** use correct HTTP semantics: methods, status codes, and idempotency. `PUT`/`DELETE` are idempotent; support an `Idempotency-Key` header on `POST` where retries are expected.
- **MUST** return errors as **RFC 9457 Problem Details** (`application/problem+json`) with a stable error `type`/code.
- **MUST** paginate list endpoints (cursor-based preferred) with a maximum page size.
- Resource paths: plural nouns, `kebab-case`. JSON fields: `snake_case`, consistent within an API.
- **MUST** accept and propagate `X-Request-ID` and W3C `traceparent` headers.
- **MUST** apply authentication, authorization, rate limiting, request size limits, and CORS policy explicitly.
- Contract tests (§24) **MUST** cover every public API.

---

## 23. CLI Tools, Scripts & Automation

Applies to CLIs, operational scripts, and infrastructure-as-code written in Python (e.g. Pulumi, AWS CDK, Ansible modules).

- **MUST** use `typer` or `click` for CLIs (or `argparse` for zero-dependency scripts). **MUST NOT** parse `sys.argv` manually.
- Every executable module **MUST** use an entry point function and the `if __name__ == "__main__":` guard. Packaged CLIs **MUST** be declared in `[project.scripts]`.
- **MUST** return meaningful exit codes: `0` for success, non-zero for failure. Errors go to `stderr`, data to `stdout`.
- Scripts that change state **MUST** be **idempotent** and **SHOULD** support `--dry-run`.
- Destructive operations **MUST** require explicit confirmation or a `--yes` flag, and **MUST** log what was changed.
- Scripts **MUST** follow the same standards as application code: typing, linting, secrets handling, logging, and tests for non-trivial logic.
- IaC code **MUST** keep environment-specific values in configuration or stacks, not in code. It **MUST** pass policy-as-code checks and **MUST** be reviewed with the generated plan/diff attached to the PR.

---

## 24. Testing Standards

### 24.1 Framework & structure

- **`pytest` is the standard test runner**, with `pytest-cov` for coverage. `unittest`-style classes are allowed only in legacy code.
- The test directory mirrors the `src/` structure. Files are named `test_<module>.py`.
- **Test names MUST clearly describe the scenario and expected outcome** (`test_<unit>_<scenario>_<expected>`).
- Follow **Arrange–Act–Assert**, with one logical behaviour per test.
- **Use fixtures** (`conftest.py`) and factories (`factory_boy`/`polyfactory`) for setup. Avoid heavy `setUp` methods and duplicated setup.
- **SHOULD** use `pytest.mark.parametrize` for input variations and `hypothesis` for property-based tests of core domain logic.

### 24.2 Test pyramid

| Type         | Scope                                      | Share        | Speed     | External dependencies                     |
|--------------|--------------------------------------------|--------------|-----------|-------------------------------------------|
| Unit         | Single function or class                   | Majority     | ms        | None (fakes/mocks, no I/O)                |
| Integration  | Service + real DB, queue, cache            | Moderate     | seconds   | `testcontainers` or test doubles          |
| Contract     | API and event schemas vs. consumers        | Per contract | seconds   | Pact / schema validation                  |
| End-to-end   | Critical user journeys only                | Few          | minutes   | Deployed environment                      |

### 24.3 Rules

- **Coverage:** at least **80% line and branch coverage on new and changed code** (diff coverage, enforced in CI). **Critical paths** (payments, auth, pricing, data integrity, security controls) **MUST** reach ≥ 90%. Coverage is a floor, not a goal; assertions matter.
- **Mock external dependencies; never call real external systems in unit tests.** Unit tests **MUST NOT** touch real networks, databases, or the file system outside `tmp_path`.
- **SHOULD** prefer fakes (in-memory implementations of ports) to mocks. Mock only at boundaries you own, with `autospec=True`.
- Tests **MUST** be deterministic: freeze time (`time-machine`), seed randomness, and avoid any dependence on test order.
- **All bug fixes MUST include a regression test** that fails before the fix.
- Flaky tests **MUST** be fixed or quarantined with a ticket within 2 business days. They **MUST NOT** be silently retried.
- Test data **MUST** be synthetic. No production PII (§16).
- The unit test suite **SHOULD** run in under 2 minutes locally.
- **MAY** use mutation testing (`mutmut`) to assess test strength on critical modules.

```python
@pytest.mark.parametrize(
    ("subtotal", "discount_pct", "expected"),
    [
        (Decimal("100.00"), 10, Decimal("90.00")),
        (Decimal("0.00"), 50, Decimal("0.00")),
    ],
)
def test_apply_discount_with_valid_percentage_returns_net_amount(
    subtotal: Decimal, discount_pct: int, expected: Decimal
) -> None:
    # Arrange / Act
    result = apply_discount(subtotal, discount_pct)

    # Assert
    assert result == expected
```

---

## 25. Performance & Resource Management

- **Profile before optimizing** (`cProfile`, `py-spy`, `scalene`, `memray`). **Avoid premature optimization** that costs readability.
- **Prefer generators and iterators for large datasets.** Never load unbounded data into memory.
- **Use context managers (`with`) for all resource acquisition**: files, connections, locks, sessions.
- Choose data structures deliberately: `set`/`dict` for membership tests, `collections.deque` for queues, `bisect`/`heapq` where appropriate.
- Build strings with `"".join(...)`, not repeated `+=` in loops.
- **Be aware of N+1 query problems** (§18).
- **Use async/await for I/O-bound workloads. Do not mix blocking calls into async code** (§19).
- Cache deliberately: `functools.cache`/`lru_cache` with bounded size for pure functions, and Redis for shared caches with explicit TTLs and invalidation. Never cache sensitive data without classification review.
- Performance-critical paths **SHOULD** have benchmarks (`pytest-benchmark`) in CI to catch regressions.
- Services **MUST** have defined memory and CPU budgets matching their container limits (§31).

---

## 26. Data Pipelines & Notebooks

### 26.1 Data pipelines

- Pipelines **MUST** be **idempotent and re-runnable** for a given partition or time window, and **SHOULD** support backfills.
- **MUST** validate input and output schemas and data quality (`pandera`, Great Expectations, or Pydantic) and fail loudly on contract violations.
- **MUST** pin data, model, and code versions (DVC, MLflow, or the enterprise model registry) for reproducibility, and seed randomness.
- **SHOULD** prefer vectorised operations (pandas/Polars/Arrow) to Python loops on large frames. **SHOULD** process data in chunks or lazily for large datasets.
- Orchestrated tasks (Airflow, Dagster, Prefect) **MUST** keep business logic in tested modules. DAG files contain orchestration only.
- Lineage and ownership **MUST** be registered in the enterprise data catalogue.

### 26.2 Notebooks

- Notebooks are for **exploration only**. Code going to production **MUST** be refactored into modules under `src/` with tests.
- Committed notebooks **MUST** have outputs stripped (`nbstripout`) and **MUST NOT** contain credentials or sensitive data.

---

## 27. AI-Assisted Development & GenAI Integration

### 27.1 AI coding assistants

- Only **enterprise-approved** AI coding tools may be used, under the enterprise data-handling agreement.
- AI-generated code is held to **exactly the same standards** as human-written code. The committing engineer is accountable for its correctness, security, and licensing.
- **MUST NOT** paste secrets, credentials, customer data, or Restricted information into prompts.
- AI-suggested dependencies **MUST** be verified to exist and be legitimate (to guard against hallucinated or "slopsquatted" packages) and go through §5 evaluation.
- Generated tests **MUST** be reviewed to confirm they assert meaningful behaviour, not just current output.

### 27.2 Applications that call LLMs

- LLM provider SDKs **MUST** be wrapped behind an adapter port (§20). Prompts **SHOULD** be versioned as code or configuration.
- **Treat model output as untrusted input:** validate it against a schema before use, and never pass it to `eval`, shells, SQL, or file paths.
- **MUST** defend against prompt injection: separate system instructions from untrusted content, restrict tool/function permissions to least privilege, and require human confirmation for high-impact actions.
- **MUST NOT** send Restricted data or PII to a model unless the provider and use case are approved for that data classification.
- **MUST** set timeouts, retries, token/cost budgets, and rate limits. Log usage metrics, never full prompts that contain sensitive data.
- **SHOULD** maintain an evaluation suite (golden datasets) and run it in CI when prompts or models change.

---

## 28. Version Control & Code Review

### 28.1 Git

- **Trunk-based development** with short-lived feature branches (ideally < 3 days).
- Branch names: `<type>/<ticket>-<short-description>`, e.g. `feat/PAY-142-refund-endpoint`.
- Commits **MUST** follow **Conventional Commits** (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `perf:`, `ci:`, `chore:`). Mark breaking changes with `!` or a `BREAKING CHANGE:` footer.
- **MUST NOT** commit secrets, large binaries, generated files, or local environment artefacts.
- `main` is protected: no direct pushes, linear history (squash or rebase merge), signed commits where mandated.

### 28.2 Code review requirements

All code **MUST** pass, before merge:

1. Automated formatting and linting (`ruff format`/`black`, `ruff check`, import sorting).
2. Type checking (`mypy` strict or `pyright` strict).
3. Security scanning (SAST, SCA, secrets).
4. Unit tests (and integration/contract tests where applicable), with coverage gates.
5. **Peer review by at least one other engineer**, including a **CODEOWNERS** member. **Two** approvals are required for security-sensitive code, shared libraries, infrastructure/IaC, and database migrations.

Pull requests:

- **SHOULD** be under 400 changed lines of logic; split larger changes.
- Description **MUST** include: what and why, ticket link, testing evidence, risk and rollback notes.
- Reviewers focus on design, correctness, security, operability, and test quality. Style is the tools' job.
- Authors **MUST** resolve or explicitly respond to every review comment before merge.

---

## 29. CI/CD Quality Gates

Every pipeline **MUST** run these gates. Any failure blocks merge or release.

| #  | Gate                                          | Threshold                                |
|----|-----------------------------------------------|------------------------------------------|
| 1  | Format check (`ruff format --check`/`black --check`) | No diffs                          |
| 2  | Lint (`ruff check`)                           | Zero violations                          |
| 3  | Type check (`mypy --strict`/`pyright`)        | Zero errors                              |
| 4  | Architecture contracts (`import-linter`)      | No violations                            |
| 5  | Unit tests                                    | 100% pass                                |
| 6  | Diff coverage                                 | ≥ 80% line + branch (≥ 90% critical paths) |
| 7  | Integration & contract tests                  | 100% pass                                |
| 8  | SAST (`bandit`, Semgrep, enterprise tool)     | No High/Critical findings                |
| 9  | SCA (`pip-audit`, enterprise tool)            | No unwaived High/Critical CVEs           |
| 10 | Secrets scan (`gitleaks`)                     | Zero findings                            |
| 11 | License check                                 | No prohibited licenses                   |
| 12 | Container image scan (Trivy, enterprise tool) | No unwaived High/Critical                |
| 13 | SBOM generation & artifact signing            | Produced, signed, archived               |

- **Pre-commit hooks are mandatory** and mirror gates 1–3 and 10 for fast local feedback.
- Artifacts **MUST** be built once, be immutable, and be promoted across environments.
- Production deployments **MUST** be automated, auditable, and reversible: blue/green, canary, or rolling with automated rollback on failed health checks.

---

## 30. Packaging, Versioning & Release

- **MUST** follow **Semantic Versioning** (`MAJOR.MINOR.PATCH`).
- The version **MUST** have a single source of truth (`pyproject.toml`, or the VCS tag via `hatch-vcs`/`setuptools-scm`).
- Build backend: `hatchling` (default) or `setuptools` with PEP 621 metadata.
- Internal libraries **MUST** be published as wheels to the enterprise registry. They **MUST NOT** be consumed via Git URLs in production.
- Releases **MUST** be automated from CI on tag, with `CHANGELOG.md` updated (it may be generated from Conventional Commits).
- Library public APIs **MUST** be declared via `__all__`. Everything else is private and may change without notice.

---

## 31. Containerization & Deployment

- **MUST** use enterprise-approved base images (slim or distroless), pinned by version **and digest**.
- **MUST** use multi-stage builds. The final image contains no compilers, build tools, or test dependencies.
- **MUST** run as a **non-root** user, with a read-only root filesystem where possible and dropped Linux capabilities.
- **MUST** set `PYTHONDONTWRITEBYTECODE=1` and `PYTHONUNBUFFERED=1`.
- **MUST** handle `SIGTERM` for graceful shutdown (drain in-flight requests and messages, close pools) within the orchestrator grace period.
- **MUST** run a production-grade server (`uvicorn`/`gunicorn` with workers sized to the CPU limit). Never run a framework development server.
- **MUST** define resource requests and limits, plus liveness, readiness, and (if needed) startup probes.
- The same image runs in every environment. Configuration comes only from the environment and secret mounts.

---

## 32. Deprecation & Backward Compatibility

- Public contracts (library APIs, HTTP/gRPC endpoints, event schemas, CLI flags) **MUST** go through a deprecation period of at least **one minor release or 90 days** (whichever is longer) before removal.
- **MUST** emit a `DeprecationWarning` (or use `@warnings.deprecated` on 3.13+ / `typing_extensions.deprecated`) naming the replacement and the removal version:

```python
warnings.warn(
    "get_customer() is deprecated; use CustomerRepository.get(). Removal in 3.0.",
    DeprecationWarning,
    stacklevel=2,
)
```

- HTTP APIs **SHOULD** signal deprecation with `Deprecation` and `Sunset` response headers.
- Breaking changes **MUST** bump the MAJOR version and be documented in `CHANGELOG.md` with a migration guide.

---

## 33. Anti-Patterns Catalogue

The following are prohibited or strongly discouraged. Most are caught by tooling.

| Anti-pattern                                   | Why it is harmful                              | Do instead                                     | Ref    |
|------------------------------------------------|------------------------------------------------|------------------------------------------------|--------|
| Mutable default arguments                      | Shared state across calls                      | `None` default + create inside                 | §11.1  |
| Broad exception catching / bare `except`       | Hides bugs, swallows `KeyboardInterrupt`       | Catch specific exceptions; boundary handlers   | §12    |
| Silently swallowed exceptions                  | Failures go unnoticed                          | Handle, log once, or re-raise                  | §12    |
| Global mutable state                           | Hidden coupling, race conditions, test bleed   | Dependency injection, immutable config         | §11.2  |
| God classes / god modules                      | Low cohesion, hard to test and change          | Split by responsibility / bounded context      | §11.2  |
| Copy-paste code                                | Bugs fixed in one place only                   | Composition and shared abstractions            | §11.3  |
| Ignoring linter/type-checker warnings without justification | Erodes guarantees silently        | Fix, or a rule-specific justified suppression  | §6.6   |
| Premature optimization                         | Complexity without measured benefit            | Profile first                                  | §25    |
| Hardcoded configuration or secrets             | Environment coupling, credential leaks         | Typed settings + secret manager                | §14    |
| Logging and re-raising at every layer          | Duplicate, noisy logs                          | Log once at the boundary; chain exceptions     | §12.2  |
| Blocking calls in async code                   | Stalls the event loop, latency spikes          | Async libraries or `asyncio.to_thread`         | §19    |
| Fire-and-forget tasks                          | Lost exceptions, leaked tasks                  | `TaskGroup`                                    | §19    |
| Outbound calls without timeouts                | Thread/connection exhaustion, cascading failure | Explicit timeouts, retries, circuit breakers  | §20    |
| String-built SQL / shell commands              | Injection vulnerabilities                      | Parameterized queries, argument lists          | §15    |
| Naive datetimes / float money                  | Timezone bugs, rounding errors                 | Aware UTC datetimes, `Decimal`                 | §8     |
| Business logic in routes, DAGs, or ORM models  | Untestable, framework-coupled                  | Application/domain layers                      | §4     |
| `print()` debugging left in code               | Unstructured, unredacted output                | `logging`                                      | §13    |
| Wildcard imports                               | Namespace pollution, unclear origins           | Explicit imports                               | §6.5   |
| Import-time side effects                       | Slow startup, hidden I/O, test fragility       | Explicit initialisation in composition root    | §6.5   |
| Commented-out code / TODOs without tickets     | Rot and confusion                              | Delete; track work in tickets                  | §10.3  |
| Boolean flag parameters that switch behaviour  | Hidden branching, unclear call sites           | Separate functions                             | §11.1  |
| Vendor types leaking into the domain           | Lock-in, hard to test                          | Adapters implementing ports                    | §20    |

---

## 34. Exceptions & Waivers

Deviations from a **MUST** rule require:

1. **Written justification:** the rule, the reason, the risk, and compensating controls.
2. **Approval** from the architecture team (ARB) or, for project-local low-risk deviations, the tech lead.
3. **Documentation in the code:** a comment at the point of deviation referencing the waiver, e.g. `# WAIVER(ARB-2026-014): sync driver required by vendor SDK`.
4. **An ADR** in `docs/adr/` recording the waiver, its owner, and an **expiry date** (maximum 6 months, renewable).

**SHOULD**-level deviations are justified in the PR description and approved by a CODEOWNER.

Legacy codebases may adopt a **ratchet**: rules are enforced on new and changed code, and legacy allow-lists may only shrink. Progress is reviewed quarterly.

---

## Appendix A — Reference Tool Configuration

### `pyproject.toml` (excerpt)

```toml
[project]
name = "my-service"
version = "0.1.0"
requires-python = ">=3.12"   # minimum allowed by policy is 3.11
dependencies = [
    "fastapi>=0.115,<1",
    "pydantic>=2.7,<3",
    "pydantic-settings>=2.3,<3",
]

[project.scripts]
my-service = "package_name.main:cli"

[dependency-groups]
dev = ["ruff", "mypy", "pre-commit", "pip-audit", "bandit", "import-linter"]
test = ["pytest", "pytest-cov", "pytest-asyncio", "hypothesis", "testcontainers", "time-machine"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

# ---------------- Ruff ----------------
[tool.ruff]
line-length = 100            # formatter target
target-version = "py312"
src = ["src", "tests"]

[tool.ruff.lint]
select = [
    "E", "W",    # pycodestyle
    "F",         # pyflakes
    "I",         # isort
    "N",         # pep8-naming
    "D",         # pydocstyle
    "UP",        # pyupgrade
    "B",         # bugbear (incl. mutable defaults)
    "A",         # builtin shadowing
    "S",         # bandit (security)
    "C4",        # comprehensions
    "C90",       # mccabe complexity
    "SIM",       # simplify
    "RET",       # return
    "PTH",       # use pathlib
    "DTZ",       # timezone-aware datetimes
    "T20",       # no print
    "G",         # logging format
    "LOG",       # logging misuse
    "ERA",       # commented-out code
    "TD", "FIX", # TODO hygiene (ticket required)
    "PL",        # pylint
    "RUF",       # ruff-specific
    "ANN",       # annotations
    "BLE",       # blind except
    "TRY",       # exception anti-patterns
    "ASYNC",     # async pitfalls
    "PT",        # pytest style
    "PIE", "PERF",
]
ignore = ["D107", "TRY003", "TD003"]

[tool.ruff.lint.pycodestyle]
max-line-length = 120        # hard limit for E501

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "D", "ANN", "PLR2004"]

[tool.ruff.lint.pydocstyle]
convention = "google"

[tool.ruff.lint.mccabe]
max-complexity = 10

[tool.ruff.lint.pylint]
max-args = 5
max-branches = 12
max-returns = 6

# ---------------- Mypy ----------------
[tool.mypy]
python_version = "3.12"
strict = true
warn_unreachable = true
plugins = ["pydantic.mypy"]

[[tool.mypy.overrides]]
module = "tests.*"
disallow_untyped_defs = false

# ---------------- Import Linter ----------------
[tool.importlinter]
root_package = "package_name"

[[tool.importlinter.contracts]]
name = "Layered architecture"
type = "layers"
layers = [
    "package_name.api",
    "package_name.application",
    "package_name.domain",
]

[[tool.importlinter.contracts]]
name = "Domain is independent of infrastructure"
type = "forbidden"
source_modules = ["package_name.domain"]
forbidden_modules = ["package_name.infrastructure", "package_name.api", "sqlalchemy", "fastapi", "httpx"]

# ---------------- Pytest ----------------
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra --strict-markers --strict-config --cov=src --cov-branch --cov-report=term-missing"
markers = [
    "integration: requires external services (testcontainers)",
    "slow: long-running tests",
]
filterwarnings = ["error"]

[tool.coverage.report]
fail_under = 80
show_missing = true
exclude_also = ["if TYPE_CHECKING:", "raise NotImplementedError", "\\.\\.\\."]
```

### `.pre-commit-config.yaml`

```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-toml
      - id: check-added-large-files
      - id: detect-private-key
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.8.0   # pin to the enterprise-approved version
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.13.0  # pin to the enterprise-approved version
    hooks:
      - id: mypy
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.21.0  # pin to the enterprise-approved version
    hooks:
      - id: gitleaks
  - repo: https://github.com/kynan/nbstripout
    rev: 0.8.0
    hooks:
      - id: nbstripout
```

> Hook versions are illustrative. The platform team publishes the approved pinned versions centrally.

---

## Appendix B — Pull Request Checklist

**Code quality**
- [ ] `pre-commit run --all-files` passes (format, lint, types, secrets)
- [ ] No bare `except`, mutable defaults, `print()`, wildcard imports, or commented-out code
- [ ] Public functions/classes/attributes typed; module and public API docstrings present
- [ ] Functions small and single-purpose; complexity ≤ 10
- [ ] TODOs reference tickets; suppressions are rule-specific and justified

**Architecture**
- [ ] Layering respected; domain free of infrastructure imports
- [ ] Dependencies injected; vendor SDKs wrapped behind adapters
- [ ] New dependencies evaluated (license, security, maintenance) and critical ones documented
- [ ] ADR added for significant decisions or waivers

**Security & privacy**
- [ ] All external input validated at the boundary
- [ ] No secrets, PII, or tokens in code, logs, errors, or test data
- [ ] Outbound calls have timeouts; SQL parameterized; no prohibited constructs (§15.1)
- [ ] Authorization enforced server-side; least privilege applied

**Testing**
- [ ] Unit tests for new logic; regression test for each bug fix
- [ ] Diff coverage ≥ 80% (≥ 90% on critical paths); tests deterministic
- [ ] Integration/contract tests updated if interfaces or schemas changed

**Operations**
- [ ] Structured logs with correlation IDs; exceptions logged once with context
- [ ] Metrics/traces for new endpoints, consumers, or dependencies
- [ ] Config added to the settings model and `.env.example`; README updated
- [ ] DB migrations backward-compatible (expand/contract) and reversible
- [ ] Rollback plan documented for risky changes

---

## Appendix C — References

- PEP 8 — Style Guide for Python Code
- PEP 20 — The Zen of Python
- PEP 257 — Docstring Conventions
- PEP 484 — Type Hints; PEP 585 — Generic aliases in standard collections; PEP 604 — Union operator `X | Y`
- PEP 544 — Protocols; PEP 621 — Project metadata in `pyproject.toml`; PEP 695 — Type parameter syntax; PEP 698 — `@override`
- RFC 2119 — Requirement levels; RFC 9457 — Problem Details for HTTP APIs
- OWASP Top 10, OWASP ASVS, OWASP Top 10 for LLM Applications
- The Twelve-Factor App
- Clean Architecture (R. C. Martin); Hexagonal Architecture / Ports & Adapters (A. Cockburn)
- Conventional Commits; Semantic Versioning; Keep a Changelog
- OpenTelemetry specification; SLSA supply-chain framework; CycloneDX SBOM standard

---

## Appendix D — Revision History & Consolidation Notes

| Version | Date      | Summary |
|---------|-----------|---------|
| 1.0     | Nov 2026  | Initial standards (two independent drafts). |
| 2.0     | Nov 2026  | Consolidated both drafts into a single standard; added missing areas. |

### Conflict resolutions in v2.0

| Topic                 | Draft positions                                 | Resolved standard |
|-----------------------|-------------------------------------------------|-------------------|
| Minimum Python        | 3.11 vs 3.12                                    | Minimum **3.11**; **new projects 3.12+** (§3) |
| Line length           | 100 soft / 120 hard vs 100 formatter-enforced   | **100 formatter target, 120 hard lint limit** (§6.2) |
| Quotes                | Double preferred, single allowed per file vs double enforced | **Double, formatter-enforced**; single only to avoid escaping (§6.4) |
| Formatter             | `black` or `ruff format`                        | **`ruff format` standard**; `black` permitted for existing projects (§6.1) |
| Dependency tool       | `uv`/`poetry`/`pip-tools`                       | **`uv` default** for new projects; others permitted for existing ones (§5) |
| Project layout        | `domain/application/infrastructure/api` vs `domain/services/repositories/clients` | **Hexagonal naming** with infrastructure sub-packages (§4) |
| Exception logging     | "Always log before re-raising"                  | **Log once, with context, at the handling boundary**; chain exceptions when converting (§12.2) |
| Docstring style       | Google preferred / NumPy allowed                | **Google default**; NumPy allowed if used project-wide (§10.2) |
| Peer review           | ≥ 1 reviewer                                    | ≥ 1, plus CODEOWNER; **2 for sensitive areas** (§28.2) |
| Review cadence        | Annual vs 6-monthly                             | **Annually and on every Python minor upgrade** |

### New areas added in v2.0

Pythonic idioms (§8), class-attribute typing and `None` handling (§9), module docstrings and examples (§10), fail-fast principle (§11.3), audit logging (§13.3), vulnerability SLAs (§15.7), data privacy and PII (§16), resilience and external integrations (§20), messaging and event-driven systems (§21), gRPC (§22), CLI tools, scripts and IaC (§23), data pipelines (§26), AI-assisted development and GenAI integration (§27), anti-patterns catalogue (§33), in-code waiver references (§34), import-linter architecture contracts (Appendix A), and references (Appendix C).
