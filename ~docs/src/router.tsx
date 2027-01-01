import { createRouter as createTanStackRouter } from "@tanstack/react-router";

import { NotFound } from "@/components/not-found";
import { notFoundPathname } from "@/lib/not-found";

import { routeTree } from "./routeTree.gen";

const trimSlash = (pathname: string) => pathname.replace(/\/+$/, "");

export function getRouter() {
    const notFound = notFoundPathname();

    return createTanStackRouter({
        routeTree,
        defaultPreload: "intent",
        scrollRestoration: true,
        defaultViewTransition: {
            types: ({ fromLocation, pathChanged }) => (fromLocation && pathChanged ? [] : false),
        },
        defaultNotFoundComponent: NotFound,
        trailingSlash: "always",
        rewrite: {
            input: ({ url }) => {
                if (notFound !== undefined && trimSlash(url.pathname) === trimSlash(notFound)) {
                    url.pathname = "/404/";
                    return url;
                }
                if (!url.pathname.endsWith("/index.html")) return undefined;
                url.pathname = url.pathname.slice(0, -"index.html".length);
                return url;
            },
            output: ({ url }) => {
                if (notFound === undefined || url.pathname !== "/404/") return undefined;
                url.pathname = notFound;
                return url;
            },
        },
    });
}
