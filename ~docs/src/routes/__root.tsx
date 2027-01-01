import { createRootRoute, HeadContent, Outlet, Scripts } from "@tanstack/react-router";
import { RootProvider } from "fumadocs-ui/provider/tanstack";

import SearchDialog from "@/components/search";
import { appName } from "@/lib/shared";
import { translations } from "@/lib/translations";

import appCss from "@/styles/app.css?url";

export const Route = createRootRoute({
    head: () => ({
        meta: [
            { charSet: "utf-8" },
            { name: "viewport", content: "width=device-width, initial-scale=1" },
            { title: appName },
            { name: "description", content: "Fresnel lens shader & optical glass research notes for VRChat." },
        ],
        links: [
            { rel: "icon", href: `${import.meta.env.BASE_URL}favicon.svg`, type: "image/svg+xml" },
            { rel: "stylesheet", href: appCss },
        ],
    }),
    component: RootComponent,
});

function RootComponent() {
    return (
        <html lang="ja" suppressHydrationWarning>
            <head>
                <HeadContent />
            </head>
            <body className="flex flex-col min-h-screen">
                <RootProvider search={{ SearchDialog }} i18n={{ translations }}>
                    <Outlet />
                </RootProvider>
                <Scripts />
            </body>
        </html>
    );
}
