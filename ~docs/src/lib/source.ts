import { loader } from "fumadocs-core/source";
import { defineDocs } from "fumadocs-mdx/macro";
import { BookOpen, FlaskConical, Wrench } from "lucide-react";
import { createElement } from "react";

import { docsRoute } from "./shared";

const icons = { BookOpen, FlaskConical, Wrench };

export const docs = defineDocs({
    dir: "content/docs",
    docs: {
        async: true,
    },
});

export const source = loader({
    source: docs.toFumadocsSource(),
    baseUrl: docsRoute,
    icon(icon) {
        if (icon && icon in icons) return createElement(icons[icon as keyof typeof icons]);
    },
});
