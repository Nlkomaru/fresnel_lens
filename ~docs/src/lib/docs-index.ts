import type { Node, Root } from "fumadocs-core/page-tree";

import { toPhrases } from "./phrases";
import { docsIndexUrl } from "./shared";
import { source } from "./source";

export interface NavPage {
    type: "page";
    title: string;
    url: string;
}

export interface NavFolder {
    type: "folder";
    title: string;
    url?: string;
    children: NavItem[];
}

export interface NavSeparator {
    type: "separator";
    title: string;
}

export type NavItem = NavPage | NavFolder | NavSeparator;

export interface DocsPagerLink {
    title: string;
    url: string;
}

export interface DocsIndexPage {
    path: string;
    url: string;
    title?: string;
    description?: string;
    titlePhrases: string[];
    descriptionPhrases: string[];
    prev?: DocsPagerLink;
    next?: DocsPagerLink;
}

export interface DocsIndex {
    nav: NavItem[];
    pages: Record<string, DocsIndexPage>;
}

function toNavItems(nodes: Node[]): NavItem[] {
    const items: NavItem[] = [];
    for (const node of nodes) {
        if (node.type === "page" && !node.external) {
            items.push({ type: "page", title: String(node.name ?? node.url), url: node.url });
        } else if (node.type === "folder") {
            items.push({
                type: "folder",
                title: String(node.name ?? ""),
                url: node.index && !node.index.external ? node.index.url : undefined,
                children: toNavItems(node.children),
            });
        } else if (node.type === "separator" && node.name) {
            items.push({ type: "separator", title: String(node.name) });
        }
    }
    return items;
}

function flattenPages(items: NavItem[]): DocsPagerLink[] {
    const list: DocsPagerLink[] = [];
    for (const item of items) {
        if (item.type === "page") {
            list.push({ title: item.title, url: item.url });
        } else if (item.type === "folder") {
            if (item.url) list.push({ title: item.title, url: item.url });
            list.push(...flattenPages(item.children));
        }
    }
    return list;
}

function normalizeUrl(url: string): string {
    return url === "/" ? "/" : `${url.replace(/\/+$/, "")}/`;
}

let built: Promise<DocsIndex> | undefined;
let fetched: Promise<DocsIndex> | undefined;

export function buildDocsIndex(): Promise<DocsIndex> {
    built ??= Promise.resolve().then(() => {
        const tree: Root = source.getPageTree();
        const nav = toNavItems(tree.children);
        const ordered = flattenPages(nav);
        const pagerByUrl = new Map<string, { prev?: DocsPagerLink; next?: DocsPagerLink }>();

        for (let i = 0; i < ordered.length; i += 1) {
            const current = ordered[i];
            pagerByUrl.set(normalizeUrl(current.url), {
                prev: ordered[i - 1],
                next: ordered[i + 1],
            });
        }

        const pages: Record<string, DocsIndexPage> = {};
        for (const page of source.getPages()) {
            const url = normalizeUrl(page.url);
            const pager = pagerByUrl.get(url);
            pages[page.slugs.join("/")] = {
                path: page.path,
                url,
                title: page.data.title,
                description: page.data.description,
                titlePhrases: toPhrases(page.data.title ?? ""),
                descriptionPhrases: toPhrases(page.data.description ?? ""),
                prev: pager?.prev,
                next: pager?.next,
            };
        }

        return { nav, pages };
    });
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
