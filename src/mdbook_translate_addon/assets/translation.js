// mdbook-translate-addon: self-contained browser asset
(() => {
    const updateLinks = () => {
        const hostname = window.location.hostname.toLowerCase();
        const translated = hostname === "translate.goog"
            || hostname.endsWith(".translate.goog")
            || hostname === "translate.google.com"
            || document.querySelector('meta[http-equiv="X-Translated-By"]') !== null;

        document.querySelectorAll("[data-mdbook-translate]").forEach((link) => {
            link.hidden = translated;
            if (translated) {
                link.style.setProperty("display", "none", "important");
            } else {
                link.style.removeProperty("display");
            }
        });
        // Google can translate the current DOM without updating _x_tr_tl in
        // its address or already-rewritten links. Carry the live target forward.
        if (translated && window.location.href) {
            const syncLanguage = (clickedLink) => {
                const current = new URL(window.location.href);
                if (!(current.hostname === "translate.goog" || current.hostname.endsWith(".translate.goog"))) return;
                const language = document.documentElement.lang;
                if (!/^[a-z]{2,8}(?:-[a-z0-9]{2,8})*$/i.test(language)) return;
                const rootClasses = document.documentElement.classList;
                if (!rootClasses.contains("translated-ltr") && !rootClasses.contains("translated-rtl")) return;
                const config = document.querySelector("script[data-source-language]");
                const source = config?.dataset?.detectedSourceLanguage
                    || config?.dataset?.sourceLanguage || current.searchParams.get("_x_tr_sl");
                // Showing the original is not a request to replace the target.
                if (source && source.toLowerCase() === language.toLowerCase()) return;
                if (current.searchParams.get("_x_tr_tl") !== language) {
                    current.searchParams.set("_x_tr_tl", language);
                    try {
                        window.history.replaceState(window.history.state, "", current.href);
                    } catch (_) {
                        // Navigation links still work if history updates are blocked.
                    }
                }
                const links = clickedLink ? [clickedLink] : document.querySelectorAll("a[href]");
                links.forEach((link) => {
                    const raw = link.getAttribute("href");
                    if (!raw) return;
                    let destination;
                    try { destination = new URL(raw, document.baseURI); } catch (_) { return; }
                    if (destination.origin !== current.origin || !destination.searchParams.has("_x_tr_tl")) return;
                    if (destination.searchParams.get("_x_tr_tl") !== language) {
                        destination.searchParams.set("_x_tr_tl", language);
                        link.setAttribute("href", destination.href);
                    }
                });
            };
            syncLanguage();
            if (typeof MutationObserver !== "undefined") {
                new MutationObserver(() => syncLanguage()).observe(document.documentElement, {
                    attributes: true, attributeFilter: ["lang", "class"],
                });
            }
            document.addEventListener("click", (event) => {
                const link = event.target.closest?.("a[href]");
                if (link) syncLanguage(link);
            }, true);
            document.addEventListener("auxclick", (event) => {
                const link = event.target.closest?.("a[href]");
                if (link) syncLanguage(link);
            }, true);
        }

        document.querySelectorAll("[data-mdbook-translate-toc] .chapter-fold-toggle").forEach((toggle) => {
            toggle.addEventListener("click", (event) => {
                event.preventDefault();
                const item = toggle.closest(".chapter-item");
                if (item) item.classList.toggle("expanded");
            });
        });
    };

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", updateLinks, { once: true });
    } else {
        updateLinks();
    }
})();
