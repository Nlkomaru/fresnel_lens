import { useStaticSearch } from "fumadocs-core/search/client";
import { useState } from "react";

import { searchIndexUrl } from "./shared";

const particles = new Set(["の", "を", "に", "は", "が", "で", "と", "も", "へ", "や"]);

export function toKeywords(query: string): string {
    if (typeof Intl.Segmenter !== "function") return query;

    const segments = new Intl.Segmenter("ja", { granularity: "word" }).segment(query);
    const keywords = Array.from(segments, ({ segment }) => (particles.has(segment) ? " " : segment))
        .join("")
        .trim();
    return keywords || query;
}

export function useDocsSearch() {
    const [search, setSearch] = useState("");
    const stages = [
        useStaticSearch({ from: searchIndexUrl, search: { threshold: 0 } }),
        useStaticSearch({ from: searchIndexUrl }),
        useStaticSearch({ from: searchIndexUrl, search: { threshold: 0, tolerance: 1 } }),
    ];
    const isLoading = stages.some((stage) => stage.isLoading);
    const found = stages.find((stage) => stage.data?.items.length);

    return {
        search,
        onSearchChange: (value: string) => {
            setSearch(value);
            const keywords = toKeywords(value);
            for (const stage of stages) stage.onSearchChange(keywords);
        },
        isLoading,
        data: (found ?? (isLoading ? undefined : stages[0]))?.data,
        error: stages.find((stage) => stage.error)?.error,
    };
}
