import { Outlet } from "react-router";
import { Sidebar } from "@/components/navigation/Sidebar";

export function AppLayout() {
  return (
    <div className="flex h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:z-10 focus:m-2 focus:rounded focus:bg-elevated focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <Sidebar />
      <main id="main" tabIndex={-1} className="min-w-0 grow overflow-y-auto outline-none">
        <Outlet />
      </main>
    </div>
  );
}
