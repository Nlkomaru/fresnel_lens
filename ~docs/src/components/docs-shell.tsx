import { Link, useRouterState } from "@tanstack/react-router";
import { ChevronRight, Search, X } from "lucide-react";
import { type ReactNode, useEffect, useId, useState } from "react";

import icon from "@/assets/icon.png";
import { Modal } from "@/components/modal";
import { SearchDialog } from "@/components/search";
import type { NavFolder, NavItem } from "@/lib/docs-index";
import { appName, docsRoute, githubUrl, reportUrl } from "@/lib/shared";

function normalize(path: string): string {
    if (path === "/") return "/";
    return `${path.replace(/\/+$/, "")}/`;
}

function containsPage(items: NavItem[], current: string): boolean {
    return items.some(
        (item) =>
            item.type !== "separator" &&
            ((item.url !== undefined && normalize(item.url) === current) ||
                (item.type === "folder" && containsPage(item.children, current))),
    );
}

function NavLink({
    url,
    title,
    active,
    onNavigate,
}: {
    url: string;
    title: string;
    active: boolean;
    onNavigate?: () => void;
}) {
    return (
        <Link to={url} className="docs-nav-link" data-active={active ? "true" : undefined} onClick={onNavigate}>
            {title}
        </Link>
    );
}

function NavFolderItem({
    folder,
    pathname,
    onNavigate,
}: {
    folder: NavFolder;
    pathname: string;
    onNavigate?: () => void;
}) {
    const current = normalize(pathname);
    const hasCurrent = containsPage([folder], current);
    const [open, setOpen] = useState(hasCurrent);
    const childrenId = useId();

    // Open the folder when navigation lands inside it, without overriding later manual toggles.
    const [hadCurrent, setHadCurrent] = useState(hasCurrent);
    if (hadCurrent !== hasCurrent) {
        setHadCurrent(hasCurrent);
        if (hasCurrent) setOpen(true);
    }

    const toggleProps = {
        type: "button" as const,
        "aria-expanded": open,
        "aria-controls": childrenId,
        onClick: () => setOpen(!open),
    };
    const chevron = <ChevronRight size={15} className="docs-nav-chevron" aria-hidden="true" />;

    return (
        <li className="docs-nav-folder">
            {folder.url ? (
                <>
                    <NavLink
                        url={folder.url}
                        title={folder.title}
                        active={current === normalize(folder.url)}
                        onNavigate={onNavigate}
                    />
                    <button {...toggleProps} className="docs-nav-toggle" aria-label={`${folder.title}の下位ページ`}>
                        {chevron}
                    </button>
                </>
            ) : (
                <button {...toggleProps} className="docs-nav-link">
                    {folder.title}
                    {chevron}
                </button>
            )}
            <div id={childrenId} className="docs-nav-children" inert={!open}>
                <NavList items={folder.children} pathname={pathname} onNavigate={onNavigate} />
            </div>
        </li>
    );
}

function NavList({ items, pathname, onNavigate }: { items: NavItem[]; pathname: string; onNavigate?: () => void }) {
    const current = normalize(pathname);

    return (
        <ul className="docs-nav-list">
            {items.map((item, idx) => {
                if (item.type === "separator") {
                    return (
                        <li key={`sep-${item.title}-${idx}`} className="docs-nav-separator">
                            {item.title}
                        </li>
                    );
                }

                if (item.type === "folder") {
                    return (
                        <NavFolderItem
                            key={`folder-${item.title}-${idx}`}
                            folder={item}
                            pathname={pathname}
                            onNavigate={onNavigate}
                        />
                    );
                }

                return (
                    <li key={item.url}>
                        <NavLink
                            url={item.url}
                            title={item.title}
                            active={current === normalize(item.url)}
                            onNavigate={onNavigate}
                        />
                    </li>
                );
            })}
        </ul>
    );
}

function NavFooter() {
    return (
        <div className="docs-nav-footer">
            <a
                href={githubUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="docs-icon-link"
                aria-label="GitHub"
            >
                {/* lucide has no brand icons */}
                <svg viewBox="0 0 24 24" width={20} height={20} fill="currentColor" aria-hidden="true">
                    <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
                </svg>
            </a>
            <a
                href={reportUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="docs-icon-link"
                aria-label="技術レポート (PDF)"
                title="技術レポート (PDF)"
            >
                <svg viewBox="0 0 24 24" width={20} height={20} fill="currentColor" aria-hidden="true">
                    <path d="M12.654 17.846c0 1.114.16 1.861.479 2.242.32.381.901.572 1.743.572.872 0 1.99-.44 3.356-1.319l.871 1.45C16.547 22.931 14.44 24 12.785 24c-1.656 0-2.964-.395-3.922-1.187-.959-.82-1.438-2.256-1.438-4.307V6.989H5.246l-.349-1.626 2.528-.791V2.418L12.654 0v4.835l5.142-.395-.48 2.857-4.662-.176v10.725Z" />
                </svg>
            </a>
        </div>
    );
}

function Brand() {
    return (
        <>
            <img src={icon} alt="" width={28} height={28} />
            {appName}
        </>
    );
}

export function DocsHeader({ onOpenSearch, onOpenMenu }: { onOpenSearch?: () => void; onOpenMenu?: () => void }) {
    return (
        // With a menu button the sidebar takes over on wide screens, so the header is hidden there.
        <header className="docs-header" data-has-menu={onOpenMenu ? "true" : undefined}>
            <div className="docs-header-inner">
                <Link to={docsRoute} className="docs-brand">
                    <Brand />
                </Link>

                <div className="docs-header-actions">
                    {onOpenSearch && (
                        <button
                            type="button"
                            className="docs-header-action docs-search-trigger-mobile"
                            onClick={onOpenSearch}
                            aria-label="検索"
                        >
                            <Search size={15} aria-hidden="true" />
                            <span>検索</span>
                        </button>
                    )}
                    {onOpenMenu && (
                        <button type="button" className="docs-header-action docs-menu-trigger" onClick={onOpenMenu}>
                            メニュー
                        </button>
                    )}
                </div>
            </div>
        </header>
    );
}

export function DocsShell({ nav, children }: { nav: NavItem[]; children: ReactNode }) {
    const pathname = useRouterState({ select: (state) => state.location.pathname });
    const [searchOpen, setSearchOpen] = useState(false);
    const [menuOpen, setMenuOpen] = useState(false);

    useEffect(() => {
        const onKeyDown = (event: KeyboardEvent) => {
            if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
                event.preventDefault();
                setSearchOpen(true);
            } else if (
                event.key === "/" &&
                !(event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement)
            ) {
                event.preventDefault();
                setSearchOpen(true);
            }
        };
        window.addEventListener("keydown", onKeyDown);
        return () => window.removeEventListener("keydown", onKeyDown);
    }, []);

    return (
        <>
            <DocsHeader onOpenSearch={() => setSearchOpen(true)} onOpenMenu={() => setMenuOpen(true)} />

            <div className="docs-frame">
                <nav className="docs-nav" aria-label="ドキュメント">
                    <Link to={docsRoute} className="docs-brand">
                        <Brand />
                    </Link>
                    <button type="button" className="docs-search-trigger" onClick={() => setSearchOpen(true)}>
                        <Search size={15} aria-hidden="true" />
                        <span>検索</span>
                    </button>
                    <div className="docs-nav-scroll">
                        <NavList items={nav} pathname={pathname} />
                    </div>
                    <NavFooter />
                </nav>
                {children}
            </div>

            <Modal open={menuOpen} onClose={() => setMenuOpen(false)} label="メニュー" className="docs-drawer-backdrop">
                <div className="docs-drawer-panel">
                    <div className="docs-drawer-head">
                        <span className="docs-brand">
                            <Brand />
                        </span>
                        <button
                            type="button"
                            className="docs-search-close"
                            onClick={() => setMenuOpen(false)}
                            aria-label="メニューを閉じる"
                        >
                            <X size={16} aria-hidden="true" />
                        </button>
                    </div>
                    <NavList items={nav} pathname={pathname} onNavigate={() => setMenuOpen(false)} />
                    <NavFooter />
                </div>
            </Modal>

            <SearchDialog open={searchOpen} onClose={() => setSearchOpen(false)} />
        </>
    );
}
