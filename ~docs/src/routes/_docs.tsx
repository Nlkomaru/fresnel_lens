import { createFileRoute, Outlet } from "@tanstack/react-router";
import { useFumadocsLoader } from "fumadocs-core/source/client";
import { DocsLayout } from "fumadocs-ui/layouts/docs";

import { loadDocsIndex } from "@/lib/docs-index";
import { baseOptions } from "@/lib/layout.shared";

export const Route = createFileRoute("/_docs")({
    component: Layout,
    loader: async () => ({ tree: (await loadDocsIndex()).tree }),
    staleTime: Infinity,
});

function Layout() {
    const { tree } = useFumadocsLoader(Route.useLoaderData());

    return (
        <DocsLayout {...baseOptions()} tree={tree}>
            <Outlet />
        </DocsLayout>
    );
}
