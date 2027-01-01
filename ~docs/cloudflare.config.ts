import { defineConfig } from "cf/config";

export default defineConfig({
    worker: {
        name: "fresnel-lens-docs",
        compatibilityDate: "2026-12-01",
        workersDev: true,
        previewUrls: true,
        domains: ["glass.vrc.nikomaru.dev"],
        assets: {
            notFoundHandling: "404-page",
        },
    },
});
