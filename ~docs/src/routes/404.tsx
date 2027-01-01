import { createFileRoute } from "@tanstack/react-router";

import { NotFound } from "@/components/not-found";
import { notFoundMeta } from "@/lib/not-found";
import { appName } from "@/lib/shared";

export const Route = createFileRoute("/404")({
    component: NotFound,
    head: () => ({
        meta: [{ title: `Not Found | ${appName}` }, { name: "robots", content: "noindex" }, notFoundMeta],
    }),
});
