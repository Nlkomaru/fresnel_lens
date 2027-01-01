import tailwindcss from "@tailwindcss/vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import react from "@vitejs/plugin-react";
import { fumadocsMdx } from "fumadocs-mdx/vite";
import { defineConfig, lazyPlugins } from "vite-plus";

const basePath = (process.env.BASE_PATH ?? "").replace(/\/+$/, "");

const ignorePatterns = [
    "**/node_modules/**",
    "**/out/**",
    "**/dist/**",
    "**/public/**",
    "**/.source/**",
    "**/.tanstack/**",
    "**/routeTree.gen.ts",
];

export default defineConfig({
    base: `${basePath}/`,
    fmt: {
        tabWidth: 4,
        printWidth: 120,
        sortPackageJson: false,
        sortImports: {
            newlinesBetween: false,
            partitionByNewline: true,
            partitionByComment: true,
            customGroups: [
                { groupName: "protocol", elementNamePattern: ["*:*", "*:*/**"] },
                { groupName: "absolute", elementNamePattern: ["/**"] },
                { groupName: "parent-2", elementNamePattern: ["../../**"] },
            ],
            groups: [
                ["builtin", "protocol"],
                "external",
                ["internal", "subpath"],
                "absolute",
                "parent-2",
                "parent",
                ["sibling", "index"],
                "unknown",
            ],
        },
        ignorePatterns: [...ignorePatterns, "content/**", "**/*.md", "**/*.mdx", "**/*.yml", "**/*.yaml"],
    },
    lint: {
        plugins: ["eslint", "typescript", "unicorn", "oxc", "react"],
        categories: { correctness: "error" },
        options: { reportUnusedDisableDirectives: "warn" },
        ignorePatterns,
    },
    resolve: {
        tsconfigPaths: true,
    },
    build: {
        outDir: "dist",
    },
    environments: {
        client: { build: { outDir: "out" } },
    },
    server: {
        port: 3000,
    },
    plugins: lazyPlugins(() => [
        fumadocsMdx(),
        tailwindcss(),
        tanstackStart({
            prerender: {
                enabled: true,
                crawlLinks: true,
                filter: (page) => {
                    const path =
                        basePath && page.path.startsWith(`${basePath}/`) ? page.path.slice(basePath.length) : page.path;
                    return !/^\/typst(\/|$)/.test(path);
                },
            },
            pages: [
                { path: "/" },
                { path: "/api/search.json" },
                { path: "/api/docs.json" },
                { path: "/404", prerender: { autoSubfolderIndex: false } },
            ],
        }),
        react(),
    ]),
});
