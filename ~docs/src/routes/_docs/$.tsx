import { createFileRoute, Link, notFound, useHydrated } from "@tanstack/react-router";
import { AnchorProvider } from "fumadocs-core/toc";
import { Fragment, Suspense, use, useState } from "react";

import { useMDXComponents } from "@/components/mdx";
import { DesktopToc, MobileToc } from "@/components/toc";
import { type DocsIndexPage, type DocsPagerLink, loadDocsIndex } from "@/lib/docs-index";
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

function Phrases({ phrases }: { phrases: string[] }) {
    return phrases.map((phrase, idx) => (
        <Fragment key={idx}>
            {idx > 0 && <wbr />}
            {phrase}
        </Fragment>
    ));
}

function PagerLink({ page, hint, align }: { page: DocsPagerLink; hint: string; align?: "end" }) {
    return (
        <Link to={page.url} className="docs-pager-link" data-align={align}>
            <span className="docs-pager-hint">{hint}</span>
            <span className="docs-pager-title">{page.title}</span>
        </Link>
    );
}

function Content({ info }: { info: DocsIndexPage }) {
    // Captured on mount: false for the server-rendered first page, true for every page navigated to.
    const [entered] = useState(useHydrated());
    const enterClass = entered ? " docs-enter" : "";
    const page = docs.getPage(info.path);
    if (!page) throw new Error(`unknown page: ${info.path}`);

    const { toc } = use(page.load());
    const MDX = page.body;

    return (
        <AnchorProvider toc={toc}>
            <main className={`docs-main${enterClass}`}>
                <article>
                    <header className="docs-article-header">
                        <h1 className="docs-title">
                            <Phrases phrases={info.titlePhrases} />
                        </h1>
                        {info.description && (
                            <p className="docs-lead">
                                <Phrases phrases={info.descriptionPhrases} />
                            </p>
                        )}
                    </header>

                    <MobileToc items={toc} />

                    <div className="docs-prose">
                        <MDX components={useMDXComponents()} />
                    </div>

                    {(info.prev || info.next) && (
                        <nav className="docs-pager" aria-label="前後のページ">
                            {info.prev && <PagerLink page={info.prev} hint="前へ" />}
                            {info.next && <PagerLink page={info.next} hint="次へ" align="end" />}
                        </nav>
                    )}
                </article>
            </main>

            <DesktopToc items={toc} className={enterClass} />
        </AnchorProvider>
    );
}

function Page() {
    const info = Route.useLoaderData();

    return (
        <Suspense>
            <Content key={info.url} info={info} />
        </Suspense>
    );
}
