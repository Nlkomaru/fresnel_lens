import { createFileRoute, notFound } from "@tanstack/react-router";
import { DocsBody, DocsDescription, DocsPage, DocsTitle } from "fumadocs-ui/layouts/docs/page";
import { Suspense, use } from "react";

import { useMDXComponents } from "@/components/mdx";
import { loadDocsIndex } from "@/lib/docs-index";
import { appName } from "@/lib/shared";
import { docs } from "@/lib/source";

export const Route = createFileRoute("/_docs/$")({
    component: Page,
    loader: async ({ params }) => {
        const slugs = params._splat?.split("/").filter((v) => v.length > 0) ?? [];
        const index = await loadDocsIndex();
        const page = index.pages[slugs.join("/")];
        if (!page) throw notFound();

        await docs.getPage(page.path)?.preload();
        return page;
    },
    head: ({ loaderData }) => ({
        meta: loaderData
            ? [
                  { title: `${loaderData.title} | ${appName}` },
                  ...(loaderData.description ? [{ name: "description", content: loaderData.description }] : []),
              ]
            : [],
    }),
});

function Content({ path }: { path: string }) {
    const page = docs.getPage(path);
    if (!page) throw new Error(`unknown page: ${path}`);

    const { toc } = use(page.load());
    const MDX = page.body;

    return (
        <DocsPage toc={toc} tableOfContent={{ style: "clerk" }}>
            <DocsTitle>{page.title}</DocsTitle>
            <DocsDescription>{page.description}</DocsDescription>
            <DocsBody>
                <MDX components={useMDXComponents()} />
            </DocsBody>
        </DocsPage>
    );
}

function Page() {
    const { path } = Route.useLoaderData();

    return (
        <Suspense>
            <Content path={path} />
        </Suspense>
    );
}
