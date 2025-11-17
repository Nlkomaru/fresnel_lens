import type * as Preset from "@docusaurus/preset-classic";
import type { Config } from "@docusaurus/types";
import { themes as prismThemes } from "prism-react-renderer";

// This runs in Node.js - Don't use client-side code here (browser APIs, JSX...)

const config: Config = {
    title: "Grass Shader Documentation",
    // favicon: "img/favicon.svg",
    staticDirectories: ["static"],
    trailingSlash: true,

    url: "https://fresnel-lens.vrc.nikomaru.dev",
    baseUrl: "/",

    organizationName: "nikomaru",
    projectName: "Fresnel Lens",

    onBrokenLinks: "throw",
    onBrokenMarkdownLinks: "warn",

    i18n: {
        defaultLocale: "ja",
        locales: ["ja"],
    },
    markdown: {
        mermaid: true,
    },
    themes: ["@docusaurus/theme-mermaid"],
    presets: [
        [
            "classic",
            {
                docs: {
                    sidebarPath: "./sidebars.ts",
                    sidebarCollapsed: true,
                    routeBasePath: "",
                    editUrl:
                        "https://github.com/nlkomaru/fresnel_lens/tree/main/docs/",
                },
                theme: {
                    customCss: "./src/css/custom.css",
                },
            } satisfies Preset.Options,
        ],
    ],
    plugins: [
        ["./src/plugins/tailwind-config.js", {}],
        ["./src/plugins/llms-txt.ts", {}],
        [
            require.resolve("@easyops-cn/docusaurus-search-local"),
            {
                indexDocs: true,
                language: "ja",
                docsRouteBasePath: "/",
            },
        ],
    ],
    themeConfig: {
        image: "img/docusaurus-social-card.jpg",
        mermaid: {
            theme: { light: "forest", dark: "dark" },
        },
        navbar: {
            title: "Fresnel Lens",
            // logo: {
            //     alt: "MoripaFishing Logo",
            //     src: "img/favicon.svg",
            // },
            items: [
                {
                    href: "https://github.com/nlkomaru/fresnel_lens",
                    label: "GitHub",
                    position: "right",
                },
            ],
        },
        footer: {
            style: "dark",
            links: [
                {
                    title: "Documentation",
                    items: [
                        {
                            label: "Introduction",
                            to: "/intro",
                        },
                    ],
                },
                {
                    title: "Community",
                    items: [
                        {
                            label: "Homepage",
                            href: "https://vrc.nikomaru.dev",
                        },
                        {
                            label: "GitHub",
                            href: "https://github.com/nlkomaru",
                        },
                    ],
                },
                {
                    title: "Other",
                    items: [
                        {
                            label: "GitHub",
                            href: "https://github.com/nlkomaru/fresnel_lens",
                        },
                    ],
                },
            ],
            copyright: `No right reserved. This docs under CC0. Built with Docusaurus.`,
        },
        prism: {
            additionalLanguages: [
                "java",
                "groovy",
                "diff",
                "toml",
                "yaml",
                "kotlin",
            ],
            theme: prismThemes.github,
            darkTheme: prismThemes.dracula,
        },
    } satisfies Preset.ThemeConfig,
    future: {
        experimental_faster: true,
    },
};

export default config;
