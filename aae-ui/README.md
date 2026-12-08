# aae-ui

React front end for **AAE — Agentic Architecture Evolution**: project selection and onboarding, organizational standards management, and requirements / architecture assurance.

## Stack

- React 19 + TypeScript (strict) + Vite 7
- React Router 7 (route-level code splitting with `lazy` + `Suspense`)
- CSS Modules with design tokens in `src/styles/global.css` (no UI framework)
- Vitest + Testing Library, ESLint (typescript-eslint, react-hooks, jsx-a11y), Prettier

## Getting started

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # type-check + production build
npm test           # unit tests
npm run lint
```

## Screens

| Route | Screen |
| --- | --- |
| `/projects` | Project selector — search, status filter, sort, pagination |
| `/projects/new` | 3-step onboarding wizard: details → connect repository (confidence preview, scan options) → apply standards (with live project summary). Validation per step, Save & Exit keeps a draft |
| `/standards` | Organizational standards: version history, section tree, rules editor, publish / unpublish |
| `/requirements` | Prioritized MoSCoW backlog: sortable, filterable, expandable rows with Wiegers score, CSV export, quality summary |
| `/requirements/:id` | Requirement detail (try `REQ-AAE-12`): statement, architect inputs, linked diagrams, quality evaluation, checklist |

Other nav items render a placeholder page.

## Project structure

```
src/
  app/            App root, router, session context (current user / project)
  components/
    icons/        Inline SVG icon set (no icon dependency)
    layout/       AppLayout, Sidebar (collapsible, mobile drawer), Topbar, ErrorBoundary
    ui/           Reusable primitives: Button, Card, Badge, Stepper, Tabs, DonutChart, form fields…
  features/       One folder per feature: page + feature components + styles + tests
  services/       API layer (currently mock, async, with simulated latency)
  data/           Mock fixtures used only by services
  hooks/          useAsync, useDebouncedValue, useDocumentTitle
  types/          Shared domain types
  utils/          Formatting, CSV export, className helper
```

## Conventions

- **Feature-first folders**; pages are default exports so they can be lazy-loaded.
- **Components never import mock data** — they call `services/*`. Swap service internals for real `fetch` calls when the backend exists (consider TanStack Query for caching).
- **State**: local `useState` for UI state, `useReducer` + pure validators for the wizard (`onboardingReducer.ts`, unit-tested), context only for genuinely global state.
- **Accessibility**: semantic landmarks, skip link, labelled controls, `aria-invalid` + described-by errors, focus moved to the first invalid field, keyboard-navigable tabs, `aria-sort` on sortable columns.
- **Styling**: CSS Modules scoped per component; colours, radii and shadows come from CSS custom properties.
