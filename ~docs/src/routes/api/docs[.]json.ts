import { createFileRoute } from "@tanstack/react-router";

import { buildDocsIndex } from "@/lib/docs-index";

export const Route = createFileRoute("/api/docs.json")({
    server: {
        handlers: {
            GET: async () => Response.json(await buildDocsIndex()),
        },
    },
});
