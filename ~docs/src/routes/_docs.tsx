import { createFileRoute, Outlet } from "@tanstack/react-router";

import { DocsShell } from "@/components/docs-shell";
import { loadDocsIndex } from "@/lib/docs-index";

export const Route = createFileRoute("/_docs")({
    component: Layout,
    loader: async () => ({ nav: (await loadDocsIndex()).nav }),
    staleTime: Infinity,
});

function Layout() {
    const { nav } = Route.useLoaderData();

    return (
        <DocsShell nav={nav}>
            <Outlet />
        </DocsShell>
    );
}
