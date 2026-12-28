import { Link, type RouteObject } from "react-router";
import { AppLayout } from "@/components/layout/AppLayout";
import { NotBuiltYet } from "@/components/common/NotBuiltYet";
import { PageHeader } from "@/components/common/PageHeader";
import { NAV_ITEMS } from "@/components/navigation/nav-items";
import { AiProviderPage } from "@/features/ai/AiProviderPage";
import { AlertsPage } from "@/features/alerts/AlertsPage";
import { ExercisePage } from "@/features/exercises/ExercisePage";
import { ExercisesPage } from "@/features/exercises/ExercisesPage";
import { IntegrationsPage } from "@/features/integrations/IntegrationsPage";
import { InvestigationsPage } from "@/features/investigations/InvestigationsPage";
import { OverviewPage } from "@/features/overview/OverviewPage";
import { ScenarioDetailPage } from "@/features/scenarios/ScenarioDetailPage";
import { ScenariosPage } from "@/features/scenarios/ScenariosPage";
import { SettingsPage } from "@/features/settings/SettingsPage";

const NOT_FOUND = (
  <>
    <PageHeader title="Page not found" />
    <p className="p-6">
      <Link to="/" className="underline underline-offset-2">
        Go to Overview
      </Link>
    </p>
  </>
);

const CRASHED = (
  <div role="alert" className="p-6">
    <h1 className="text-lg font-semibold">This page stopped working</h1>
    <p className="mt-1 text-muted">Reload the page. Details are in the browser console.</p>
  </div>
);

export const routes: RouteObject[] = [
  {
    element: <AppLayout />,
    errorElement: CRASHED,
    children: [
      { path: "/", element: <OverviewPage />, errorElement: CRASHED },
      { path: "/soc", element: <AlertsPage />, errorElement: CRASHED },
      { path: "/integrations", element: <IntegrationsPage />, errorElement: CRASHED },
      { path: "/scenarios", element: <ScenariosPage />, errorElement: CRASHED },
      { path: "/scenarios/:id", element: <ScenarioDetailPage />, errorElement: CRASHED },
      { path: "/exercises", element: <ExercisesPage />, errorElement: CRASHED },
      {
        path: "/exercises/:id",
        element: <ExercisePage />,
        errorElement: CRASHED,
      },
      { path: "/investigations", element: <InvestigationsPage />, errorElement: CRASHED },
      { path: "/ai-providers", element: <AiProviderPage />, errorElement: CRASHED },
      { path: "/settings", element: <SettingsPage />, errorElement: CRASHED },
      ...NAV_ITEMS.flatMap(({ path, label, planned }) =>
        planned ? [{ path, element: <NotBuiltYet title={label} {...planned} /> }] : [],
      ),
      { path: "*", element: NOT_FOUND },
    ],
  },
];
