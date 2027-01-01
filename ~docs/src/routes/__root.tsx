import { createRootRoute, HeadContent, Outlet, Scripts } from "@tanstack/react-router";

import { SmoothScroll } from "@/components/smooth-scroll";
import { appName } from "@/lib/shared";

import appCss from "@/styles/app.css?url";
import fontsCss from "@/styles/fonts.css?url";

export const Route = createRootRoute({
    head: () => ({
        meta: [
            { charSet: "utf-8" },
            { name: "viewport", content: "width=device-width, initial-scale=1" },
            { title: appName },
            {
                name: "description",
                content: "VRChat 向けフレネルレンズシェーダーと光学ガラス研究のドキュメント",
            },
        ],
        links: [
            { rel: "icon", href: `${import.meta.env.BASE_URL}favicon.ico`, sizes: "any" },
            { rel: "stylesheet", href: appCss },
            { rel: "stylesheet", href: fontsCss },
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
            <body>
                <SmoothScroll />
                <Outlet />
                <Scripts />
            </body>
        </html>
    );
}
