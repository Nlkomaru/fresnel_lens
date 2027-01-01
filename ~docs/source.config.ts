import { remarkDirectiveAdmonition } from "fumadocs-core/mdx-plugins";
import { defineConfig } from "fumadocs-mdx/config";
import remarkDirective from "remark-directive";

import { rehypePhrases } from "./src/lib/phrases";

export default defineConfig({
    mdxOptions: {
        remarkPlugins: [remarkDirective, remarkDirectiveAdmonition],
        rehypePlugins: [rehypePhrases],
    },
});
