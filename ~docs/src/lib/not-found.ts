export const notFoundMeta = { name: "docs-page", content: "not-found" } as const;

export function notFoundPathname(): string | undefined {
    if (typeof document === "undefined") return undefined;
    const meta = document.querySelector(`meta[name="${notFoundMeta.name}"]`);
    if (meta?.getAttribute("content") !== notFoundMeta.content) return undefined;

    const base = import.meta.env.BASE_URL.replace(/\/+$/, "");
    const { pathname } = window.location;
    return base && pathname.toLowerCase().startsWith(`${base.toLowerCase()}/`) ? pathname.slice(base.length) : pathname;
}
