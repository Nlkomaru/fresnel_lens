import { loadDefaultJapaneseParser } from "budoux";
import type { Element, Root, RootContent, Text } from "hast";

const parser = loadDefaultJapaneseParser();

const inlineTags = new Set(["a", "code", "del", "em", "s", "span", "strong", "sub", "sup"]);

// <wbr> allows a break regardless of the usual Japanese line-breaking rules, so they are applied here.
const noBreakBefore = /^[\s、。，．・：；？！ー）」』】〉》〕,.:;?!)\]}%/]/u;
const noBreakAfter = /[（「『【〈《〔([{/]$/u;
const wordEnd = /[\w-]$/;
const wordStart = /^[\w-]/;

/** Split Japanese text into phrases that should stay on one line. */
export function toPhrases(text: string): string[] {
    const phrases: string[] = [];
    for (const phrase of parser.parse(text)) {
        const previous = phrases.at(-1);
        const joined =
            previous !== undefined &&
            (noBreakBefore.test(phrase) ||
                noBreakAfter.test(previous) ||
                (wordEnd.test(previous) && wordStart.test(phrase)));
        if (joined) phrases[phrases.length - 1] += phrase;
        else phrases.push(phrase);
    }
    return phrases;
}

type Parent = Root | Element;
type Leaf = { node: Text | Element; parent: Parent; text: string };

const wbr = (): Element => ({ type: "element", tagName: "wbr", properties: {}, children: [] });

function textOf(node: RootContent): string {
    if (node.type === "text") return node.value;
    return "children" in node ? node.children.map((child) => textOf(child as RootContent)).join("") : "";
}

/** Phrases can span inline elements, so a whole run of inline content is split at once. */
function breakRun(run: Leaf[]) {
    const breaks = new Set<number>();
    let end = 0;
    for (const phrase of toPhrases(run.map((leaf) => leaf.text).join(""))) {
        if (end > 0) breaks.add(end);
        end += phrase.length;
    }

    let start = 0;
    for (const { node, parent, text } of run) {
        const replacement: RootContent[] = breaks.has(start) ? [wbr()] : [];
        if (node.type === "text") {
            let from = 0;
            for (let at = 1; at < text.length; at += 1) {
                if (!breaks.has(start + at)) continue;
                replacement.push({ type: "text", value: text.slice(from, at) }, wbr());
                from = at;
            }
            replacement.push({ type: "text", value: text.slice(from) });
        } else {
            replacement.push(node);
        }
        (parent.children as RootContent[]).splice((parent.children as RootContent[]).indexOf(node), 1, ...replacement);
        start += text.length;
    }
}

function visit(parent: Parent, run: Leaf[]) {
    for (const node of [...parent.children] as RootContent[]) {
        if (node.type === "text") {
            run.push({ node, parent, text: node.value });
        } else if (node.type === "element" && inlineTags.has(node.tagName)) {
            if (node.tagName === "code") run.push({ node, parent, text: textOf(node) });
            else visit(node, run);
        } else if ("children" in node) {
            breakRun(run.splice(0));
            if (node.type === "element" && node.tagName === "pre") continue;
            const inner: Leaf[] = [];
            visit(node as Element, inner);
            breakRun(inner);
        }
    }
}

/** Insert <wbr> between Japanese phrases; CSS `word-break: keep-all` prevents breaks elsewhere. */
export function rehypePhrases() {
    return (tree: Root) => {
        const run: Leaf[] = [];
        visit(tree, run);
        breakRun(run);
    };
}
