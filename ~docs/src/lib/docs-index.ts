import type { SerializedPageTree } from "fumadocs-core/source/client";

import { docsIndexUrl } from "./shared";
import { source } from "./source";

export interface DocsIndexPage {
    path: string;
    title?: string;
    description?: string;
}

export interface DocsIndex {
    tree: SerializedPageTree;
    pages: Record<string, DocsIndexPage>;
}

let built: Promise<DocsIndex> | undefined;
let fetched: Promise<DocsIndex> | undefined;

export function buildDocsIndex(): Promise<DocsIndex> {
    built ??= (async () => ({
        tree: await source.serializePageTree(source.getPageTree()),
        pages: Object.fromEntries(
            source
                .getPages()
                .map((page) => [
                    page.slugs.join("/"),
                    { path: page.path, title: page.data.title, description: page.data.description },
                ]),
        ),
    }))();
    return built;
}

export function loadDocsIndex(): Promise<DocsIndex> {
    if (import.meta.env.SSR) return buildDocsIndex();

    fetched ??= fetch(docsIndexUrl)
        .then((res) => {
            if (!res.ok) throw new Error(`failed to fetch ${docsIndexUrl}: ${res.status}`);
            return res.json() as Promise<DocsIndex>;
        })
        .catch((error: unknown) => {
            fetched = undefined;
            throw error;
        });
    return fetched;
}
