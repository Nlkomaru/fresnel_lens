import { useRouterState } from "@tanstack/react-router";
import Lenis from "lenis";
import { useEffect, useRef } from "react";

const PREVENT_SELECTOR = "dialog, [data-lenis-prevent]";

export function SmoothScroll() {
    const lenisRef = useRef<Lenis | null>(null);
    const pathname = useRouterState({ select: (state) => state.location.pathname });

    useEffect(() => {
        const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

        const destroyLenis = () => {
            lenisRef.current?.destroy();
            lenisRef.current = null;
        };

        const syncLenis = () => {
            if (reducedMotion.matches) {
                destroyLenis();
                return;
            }
            if (lenisRef.current) return;

            lenisRef.current = new Lenis({
                autoRaf: true,
                lerp: 0.12,
                smoothWheel: true,
                // Code blocks and tables scroll sideways on their own while vertical wheeling still moves the page
                allowNestedScroll: true,
                prevent: (node) => Boolean(node.closest(PREVENT_SELECTOR)),
            });
        };

        // Lenis' own `anchors` option also catches router links with a hash and undoes the router's hash scroll,
        // so only plain in-page anchors are handled here.
        const onClick = (event: MouseEvent) => {
            const anchor = event.target instanceof Element && event.target.closest('a[href^="#"]');
            const heading =
                anchor && document.getElementById(decodeURIComponent(anchor.getAttribute("href")!.slice(1)));
            if (heading) lenisRef.current?.scrollTo(heading);
        };

        syncLenis();
        reducedMotion.addEventListener("change", syncLenis);
        window.addEventListener("click", onClick);

        return () => {
            reducedMotion.removeEventListener("change", syncLenis);
            window.removeEventListener("click", onClick);
            destroyLenis();
        };
    }, []);

    useEffect(() => {
        const lenis = lenisRef.current;
        if (!lenis) return;

        lenis.scrollTo(window.scrollY, { immediate: true });
        lenis.resize();
    }, [pathname]);

    return null;
}
