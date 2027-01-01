import { remarkDirectiveAdmonition } from "fumadocs-core/mdx-plugins";
import { defineConfig } from "fumadocs-mdx/config";
import remarkDirective from "remark-directive";

export default defineConfig({
    mdxOptions: {
        remarkPlugins: [remarkDirective, remarkDirectiveAdmonition],
    },
});
