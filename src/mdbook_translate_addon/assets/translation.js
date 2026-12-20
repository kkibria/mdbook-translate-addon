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
