import { Link } from "@tanstack/react-router";

import { DocsHeader } from "@/components/docs-shell";
import { docsRoute } from "@/lib/shared";

export function NotFound() {
    return (
        <>
            <DocsHeader />
            <main className="docs-not-found docs-prose">
                <h1 className="docs-not-found-title">ページが見つかりません</h1>
                <p className="docs-not-found-copy">URL が移動または削除された可能性があります。</p>
                <Link to={docsRoute}>ドキュメントのトップへ戻る</Link>
            </main>
        </>
    );
}
