import { lazy, Suspense, type ReactNode } from 'react';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { AppLayout } from '@/components/layout/AppLayout';
import { ErrorBoundary } from '@/components/layout/ErrorBoundary';
import { Spinner } from '@/components/ui';

// Route-level code splitting: each page ships in its own chunk.
const ProjectSelectorPage = lazy(() => import('@/features/projects/ProjectSelectorPage'));
const OnboardingWizardPage = lazy(() => import('@/features/onboarding/OnboardingWizardPage'));
const RepositoriesPage = lazy(() => import('@/features/repositories/RepositoriesPage'));
const ArchitecturePage = lazy(() => import('@/features/architecture/ArchitecturePage'));
const OverviewPage = lazy(() => import('@/features/overview/OverviewPage'));
const StandardsPage = lazy(() => import('@/features/standards/StandardsPage'));
const RequirementsPage = lazy(() => import('@/features/requirements/RequirementsPage'));
const AnalyzeRequirementsPage = lazy(() => import('@/features/requirements/AnalyzeRequirementsPage'));
const AddRequirementPage = lazy(() => import('@/features/requirements/AddRequirementPage'));
const ImportRequirementsPage = lazy(() => import('@/features/requirements/ImportRequirementsPage'));
const RequirementDetailPage = lazy(() => import('@/features/requirements/RequirementDetailPage'));
const TicketsPage = lazy(() => import('@/features/tickets/TicketsPage'));
const TicketDetailPage = lazy(() => import('@/features/tickets/TicketDetailPage'));
const SettingsPage = lazy(() => import('@/features/settings/SettingsPage'));
const NotFoundPage = lazy(() => import('@/features/misc/NotFoundPage'));

const page = (node: ReactNode) => (
  <ErrorBoundary>
    <Suspense fallback={<Spinner />}>{node}</Suspense>
  </ErrorBoundary>
);

export const router = createBrowserRouter([
  {
    element: <AppLayout />,
    children: [
      { index: true, element: <Navigate to="/projects" replace /> },
      { path: 'projects', element: page(<ProjectSelectorPage />) },
      { path: 'projects/new', element: page(<OnboardingWizardPage />) },
      { path: 'repositories', element: page(<RepositoriesPage />) },
      { path: 'architecture', element: page(<ArchitecturePage />) },
      { path: 'overview', element: page(<OverviewPage />) },
      { path: 'standards', element: page(<StandardsPage />) },
      { path: 'requirements', element: page(<RequirementsPage />) },
      { path: 'requirements/new', element: page(<AddRequirementPage />) },
      { path: 'requirements/analyze', element: page(<AnalyzeRequirementsPage />) },
      { path: 'requirements/import', element: page(<ImportRequirementsPage />) },
      { path: 'requirements/:id', element: page(<RequirementDetailPage />) },
      { path: 'settings', element: page(<SettingsPage />) },
      { path: 'tickets', element: page(<TicketsPage />) },
      { path: 'tickets/:key', element: page(<TicketDetailPage />) },
      { path: '*', element: page(<NotFoundPage />) },
    ],
  },
]);
