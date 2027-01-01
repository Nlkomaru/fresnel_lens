import { Link } from "@tanstack/react-router";
import { Search, X } from "lucide-react";

import { Modal } from "@/components/modal";
import { useDocsSearch } from "@/lib/search";

interface SearchDialogProps {
    open: boolean;
    onClose: () => void;
}

// Indexed content keeps its Markdown source; show links as their label and drop emphasis and code markers.
function toPlainText(markdown: string): string {
    return markdown.replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").replace(/`|\*\*/g, "");
}

export function SearchDialog({ open, onClose }: SearchDialogProps) {
    const { search, onSearchChange, data, isLoading, error } = useDocsSearch();
    const items = data?.items ?? [];

    return (
        <Modal open={open} onClose={onClose} label="検索" className="docs-search-backdrop">
            <div className="docs-search-dialog">
                <div className="docs-search-head">
                    <Search size={16} aria-hidden="true" />
                    <input
                        type="search"
                        value={search}
                        onChange={(event) => onSearchChange(event.target.value)}
                        placeholder="ドキュメントを検索…"
                        className="docs-search-input"
                        aria-label="検索キーワード"
                        autoComplete="off"
                    />
                    <button type="button" className="docs-search-close" onClick={onClose} aria-label="検索を閉じる">
                        <X size={16} aria-hidden="true" />
                    </button>
                </div>

                <div className="docs-search-results">
                    {error && <p className="docs-search-empty">検索に失敗しました。</p>}
                    {!error && isLoading && items.length === 0 && <p className="docs-search-empty">検索中…</p>}
                    {!error && !isLoading && search.trim() && items.length === 0 && (
                        <p className="docs-search-empty">該当する項目が見つかりませんでした。</p>
                    )}
                    {!error && !search.trim() && (
                        <p className="docs-search-empty">キーワードを入力すると全文検索できます。</p>
                    )}
                    {items.map((item) => {
                        if (item.type === "table" || typeof item.content !== "string") return null;
                        const [rawPath, hash] = item.url.split("#");
                        const path: string = `${rawPath.replace(/\/+$/, "")}/`;
                        return (
                            <Link
                                key={item.id}
                                to={path}
                                hash={hash}
                                className="docs-search-item"
                                data-type={item.type}
                                onClick={onClose}
                            >
                                {toPlainText(item.content)}
                            </Link>
                        );
                    })}
                </div>
            </div>
        </Modal>
    );
}
