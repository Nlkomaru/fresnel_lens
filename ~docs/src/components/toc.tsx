import { type TOCItemType, useActiveAnchors } from "fumadocs-core/toc";

const INDENT = 12;
const BEND = 12;

const lineX = (item: TOCItemType) => 1 + Math.max(0, item.depth - 2) * INDENT;

function TocList({ items }: { items: TOCItemType[] }) {
    const active = useActiveAnchors();

    return (
        <ul className="docs-toc-list">
            {items.map((item, idx) => {
                const x = lineX(item);
                const prevX = lineX(items[idx - 1] ?? item);

                return (
                    <li key={item.url}>
                        <a
                            href={item.url}
                            className="docs-toc-link"
                            data-active={active.includes(item.url.slice(1)) ? "true" : undefined}
                            style={{ paddingLeft: x + 13 }}
                        >
                            {/* Each row draws its own stretch of the line, bending where the heading depth changes. */}
                            <svg className="docs-toc-line" aria-hidden="true">
                                <line x1={prevX} y1={0} x2={x} y2={BEND} />
                                <line x1={x} y1={BEND} x2={x} y2="100%" />
                            </svg>
                            {item.title}
                        </a>
                    </li>
                );
            })}
        </ul>
    );
}

export function DesktopToc({ items, className }: { items: TOCItemType[]; className: string }) {
    if (items.length === 0) return null;

    return (
        <aside className={`docs-toc-desktop${className}`} aria-label="目次">
            <p className="docs-toc-label">目次</p>
            <TocList items={items} />
        </aside>
    );
}

export function MobileToc({ items }: { items: TOCItemType[] }) {
    if (items.length === 0) return null;

    return (
        <details className="docs-toc-mobile">
            <summary>目次</summary>
            <TocList items={items} />
        </details>
    );
}
