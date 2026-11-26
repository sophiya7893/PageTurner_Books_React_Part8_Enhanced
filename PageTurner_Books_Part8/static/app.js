/* =========================================================
   PageTurner Books

   Main JavaScript
   File: static/app.js
   ========================================================= */


/* =========================================================
   1. BASIC HELPERS
   ========================================================= */

function showMessage(message, type = "info") {

    const container =
        document.querySelector(".flash-container");

    if (!container) {
        alert(message);
        return;
    }

    const messageBox =
        document.createElement("div");

    messageBox.className =
        `flash-message flash-${type}`;

    messageBox.textContent = message;

    container.appendChild(messageBox);

    setTimeout(() => {
        messageBox.remove();
    }, 4000);
}


/* =========================================================
   2. CART BADGE
   ========================================================= */

function updateCartBadge(count) {

    const badge =
        document.getElementById("cart-count");

    if (!badge) {
        return;
    }

    badge.textContent = count;
}


/* =========================================================
   3. API BOOK SEARCH
   ========================================================= */

async function searchBooksAPI(query) {

    try {

        const response = await fetch(
            `/api/books?q=${encodeURIComponent(query)}`
        );

        if (!response.ok) {
            throw new Error(
                "Book search failed"
            );
        }

        const books =
            await response.json();

        displayBookSearchResults(books);

    } catch (error) {

        console.error(
            "Search error:",
            error
        );

        showMessage(
            "Unable to search books.",
            "error"
        );
    }
}


/* =========================================================
   4. DISPLAY SEARCH RESULTS
   ========================================================= */

function displayBookSearchResults(books) {

    const resultsContainer =
        document.getElementById(
            "api-book-results"
        );

    if (!resultsContainer) {
        return;
    }

    resultsContainer.innerHTML = "";

    if (!books || books.length === 0) {

        resultsContainer.innerHTML = `
            <div class="empty-state">
                <h2>No books found</h2>

                <p>
                    Try another title or author.
                </p>
            </div>
        `;

        return;
    }

    books.forEach(book => {

        const card =
            document.createElement("article");

        card.className = "book-card";


        /* ---------------------------------------------
           Cover image
           --------------------------------------------- */

        const image =
            book.cover_image
                ? `
                    <img
                        src="/static/images/${escapeHTML(
                            book.cover_image
                        )}"
                        alt="${escapeHTML(
                            book.title
                        )}"
                        class="book-cover"
                    >
                  `
                : `
                    <div
                        class="book-cover placeholder-cover"
                    >
                        📖
                    </div>
                  `;


        /* ---------------------------------------------
           Stock display
           --------------------------------------------- */

        const stock =
            Number(book.stock) > 0
                ? `
                    <span class="stock available">
                        ${book.stock} available
                    </span>
                  `
                : `
                    <span class="stock sold-out">
                        Sold Out
                    </span>
                  `;


        /* ---------------------------------------------
           Book card HTML
           --------------------------------------------- */

        card.innerHTML = `

            ${image}

            <div class="book-card-body">

                <span class="book-category">
                    ${escapeHTML(
                        book.category || ""
                    )}
                </span>

                <h3>
                    <a href="/book/${book.id}">
                        ${escapeHTML(
                            book.title
                        )}
                    </a>
                </h3>

                <p class="book-author">
                    ${escapeHTML(
                        book.author || ""
                    )}
                </p>

                <div class="book-price-row">

                    <strong class="book-price">
                        ₹${Number(
                            book.price
                        ).toFixed(2)}
                    </strong>

                    ${stock}

                </div>

                <div class="book-actions">

                    <a
                        href="/book/${book.id}"
                        class="btn btn-secondary"
                    >
                        View
                    </a>

                </div>

            </div>
        `;

        resultsContainer.appendChild(
            card
        );
    });
}


/* =========================================================
   5. HTML ESCAPING
   ========================================================= */

function escapeHTML(value) {

    return String(value)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


/* =========================================================
   6. LIVE SEARCH
   ========================================================= */

function setupLiveSearch() {

    const searchInput =
        document.getElementById(
            "live-search"
        );

    if (!searchInput) {
        return;
    }

    let timer;

    searchInput.addEventListener(
        "input",
        function() {

            const query =
                this.value.trim();

            clearTimeout(timer);

            if (query.length === 0) {

                const results =
                    document.getElementById(
                        "api-book-results"
                    );

                if (results) {
                    results.innerHTML = "";
                }

                return;
            }

            timer = setTimeout(
                () => {

                    searchBooksAPI(
                        query
                    );

                },
                300
            );
        }
    );
}


/* =========================================================
   7. QUANTITY VALIDATION
   ========================================================= */

function setupQuantityValidation() {

    const quantityInputs =
        document.querySelectorAll(
            'input[type="number"]'
        );

    quantityInputs.forEach(input => {

        input.addEventListener(
            "change",
            function() {

                const min =
                    parseInt(
                        this.min || "0",
                        10
                    );

                const max =
                    parseInt(
                        this.max || "999999",
                        10
                    );

                let value =
                    parseInt(
                        this.value,
                        10
                    );

                if (Number.isNaN(value)) {
                    value = min;
                }

                if (value < min) {
                    value = min;
                }

                if (value > max) {
                    value = max;
                }

                this.value = value;
            }
        );
    });
}


/* =========================================================
   8. CONFIRM DELETE
   ========================================================= */

function setupDeleteConfirmation() {

    const deleteForms =
        document.querySelectorAll(
            ".delete-form"
        );

    deleteForms.forEach(form => {

        form.addEventListener(
            "submit",
            function(event) {

                const confirmed =
                    confirm(
                        "Are you sure you want to delete this item?"
                    );

                if (!confirmed) {
                    event.preventDefault();
                }
            }
        );
    });
}


/* =========================================================
   9. AUTO-HIDE FLASH MESSAGES
   ========================================================= */

function setupFlashMessages() {

    const messages =
        document.querySelectorAll(
            ".flash-message"
        );

    messages.forEach(message => {

        setTimeout(
            () => {

                message.style.transition =
                    "opacity 0.4s ease";

                message.style.opacity = "0";

                setTimeout(
                    () => {
                        message.remove();
                    },
                    400
                );

            },
            5000
        );
    });
}


/* =========================================================
   10. MOBILE MENU
   ========================================================= */

function setupMobileMenu() {

    const button =
        document.getElementById(
            "mobile-menu-button"
        );

    const menu =
        document.querySelector(
            ".main-nav"
        );

    if (!button || !menu) {
        return;
    }

    button.addEventListener(
        "click",
        function() {

            menu.classList.toggle(
                "mobile-open"
            );
        }
    );
}


/* =========================================================
   11. FORM DOUBLE-SUBMIT PROTECTION
   ========================================================= */

function setupFormProtection() {

    const forms =
        document.querySelectorAll(
            "form"
        );

    forms.forEach(form => {

        form.addEventListener(
            "submit",
            function() {

                const submitButton =
                    this.querySelector(
                        'button[type="submit"]'
                    );

                if (!submitButton) {
                    return;
                }

                /*
                 * Wait a few milliseconds before
                 * disabling the button.
                 *
                 * This allows the browser to perform
                 * the normal form submission first.
                 *
                 * The form will therefore submit:
                 *
                 *     _csrf_token
                 *     quantity
                 *     and other form fields
                 */

                setTimeout(
                    () => {

                        submitButton.disabled =
                            true;

                        submitButton.dataset.originalText =
                            submitButton.textContent;

                        submitButton.textContent =
                            submitButton.dataset.loadingText || "Processing...";

                    },
                    10
                );
            }
        );
    });
}


/* =========================================================
   12. INITIALIZE
   ========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    function() {

        setupLiveSearch();

        setupQuantityValidation();

        setupDeleteConfirmation();

        setupFlashMessages();

        setupMobileMenu();

        setupFormProtection();
    }
);
// Step 68: accessible live-search suggestions using the read-only books API.
(() => {
  const input = document.querySelector('input[name="q"]');
  if (!input) return;
  let wrapper = input.parentElement;
  if (!wrapper.classList.contains('search-input-wrap')) {
    wrapper = document.createElement('div');
    wrapper.className = 'search-input-wrap';
    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);
  }
  const list = document.createElement('div');
  list.className = 'search-suggestions';
  list.setAttribute('role', 'listbox');
  list.hidden = true;
  wrapper.appendChild(list);
  let timer;
  input.addEventListener('input', () => {
    clearTimeout(timer);
    const term = input.value.trim();
    if (term.length < 2) { list.replaceChildren(); list.hidden = true; return; }
    timer = setTimeout(async () => {
      try {
        const response = await fetch(`/api/books?q=${encodeURIComponent(term)}`, { headers: { Accept: 'application/json' } });
        if (!response.ok) throw new Error('Search unavailable');
        const books = await response.json();
        list.replaceChildren();
        books.slice(0, 5).forEach(book => {
          const link = document.createElement('a');
          link.href = `/book/${book.id}`;
          link.textContent = `${book.title} — ${book.author}`;
          link.setAttribute('role', 'option');
          list.appendChild(link);
        });
        list.hidden = list.childElementCount === 0;
      } catch (_) { list.replaceChildren(); list.hidden = true; }
    }, 220);
  });
  document.addEventListener('click', event => { if (!wrapper.contains(event.target)) list.hidden = true; });
})();


/* =========================================================
   PART 6: UI TINY TASKS 135, 139, 140
   ========================================================= */
function setupFlashCloseButtons() {
    document.querySelectorAll('.flash-close').forEach(button => {
        button.addEventListener('click', () => button.closest('.flash-message')?.remove());
    });
}

function setupPasswordVisibility() {
    document.querySelectorAll('.show-password-toggle').forEach(toggle => {
        toggle.addEventListener('change', function () {
            const input = document.getElementById(this.dataset.target);
            if (input) input.type = this.checked ? 'text' : 'password';
        });
    });
}

function showCoverPlaceholder(image) {
    const placeholder = document.createElement('div');
    placeholder.className = 'book-cover cover-placeholder';
    placeholder.textContent = image.dataset.bookTitle || image.alt || 'Book cover unavailable';
    image.replaceWith(placeholder);
}
window.showCoverPlaceholder = showCoverPlaceholder;

document.addEventListener('DOMContentLoaded', function () {
    setupFlashCloseButtons();
    setupPasswordVisibility();
});


/* Part 6 step 138: show loading state after a valid order form submit. */
document.addEventListener('DOMContentLoaded', function () {
    const form = document.getElementById('checkout-main-form');
    if (!form) return;
    form.addEventListener('submit', function (event) {
        if (!form.reportValidity()) { event.preventDefault(); return; }
        document.querySelectorAll('.checkout-v2-place-order').forEach(button => {
            button.disabled = true;
            button.textContent = button.dataset.loadingText || 'Please wait...';
        });
    });
});


/* =========================================================
   STEPS 141–180 — INTERACTIVE ENHANCEMENTS
   ========================================================= */
document.addEventListener("DOMContentLoaded", function () {
    document.documentElement.classList.add("js-ready");

    // Step 161: flash messages auto-hide after three seconds.
    document.querySelectorAll(".flash-message").forEach(function (message) {
        window.setTimeout(function () { message.classList.add("is-hiding"); message.remove(); }, 3000);
    });

    // Step 146: live title filter; Step 172: price cap; Step 173: client sort.
    const grid = document.getElementById("book-grid");
    const search = document.getElementById("live-book-search");
    const priceRange = document.getElementById("book-price-filter");
    const priceLabel = document.getElementById("price-filter-label");
    let sortMode = "";
    function formatPaise(value) { return "Rs " + (Number(value || 0) / 100).toLocaleString("en-IN", {minimumFractionDigits:2, maximumFractionDigits:2}); }
    function applyCatalogFilters() {
        if (!grid) return;
        const term = (search ? search.value : "").trim().toLowerCase();
        const cap = priceRange ? Number(priceRange.value) : Infinity;
        if (priceLabel && priceRange) priceLabel.textContent = "Up to " + formatPaise(cap);
        const cards = Array.from(grid.querySelectorAll("[data-book-card]"));
        cards.forEach(card => { const matchesText = (card.dataset.title || "").includes(term); const matchesPrice = Number(card.dataset.price || 0) <= cap; card.hidden = !(matchesText && matchesPrice); });
        if (sortMode) {
            cards.sort((a,b) => sortMode === "title" ? a.dataset.title.localeCompare(b.dataset.title) : sortMode === "price-asc" ? Number(a.dataset.price)-Number(b.dataset.price) : Number(b.dataset.price)-Number(a.dataset.price));
            cards.forEach(card => grid.appendChild(card));
        }
    }
    if (search) search.addEventListener("input", applyCatalogFilters);
    if (priceRange) priceRange.addEventListener("input", applyCatalogFilters);
    document.querySelectorAll("[data-client-sort]").forEach(button => button.addEventListener("click", function () { sortMode = button.dataset.clientSort; document.querySelectorAll("[data-client-sort]").forEach(x => x.classList.toggle("is-active", x === button)); applyCatalogFilters(); }));

    // Step 167: grid/list preference.
    if (grid) {
        let view = "grid"; try { view = localStorage.getItem("pageturner-book-view") || "grid"; } catch (e) {}
        function setView(next) { view = next; grid.classList.toggle("is-list-view", view === "list"); document.querySelectorAll("[data-view-mode]").forEach(b => b.classList.toggle("is-active", b.dataset.viewMode === view)); try { localStorage.setItem("pageturner-book-view", view); } catch (e) {} }
        document.querySelectorAll("[data-view-mode]").forEach(button => button.addEventListener("click", () => setView(button.dataset.viewMode))); setView(view);
    }

    // Step 175: one shared quick-view dialog populated from card data.
    const quickDialog = document.getElementById("quick-view-dialog");
    if (quickDialog) {
        const close = quickDialog.querySelector(".quick-view-close");
        document.querySelectorAll("[data-quick-view]").forEach(button => button.addEventListener("click", function () {
            const card = button.closest("[data-book-card]"); if (!card) return;
            document.getElementById("quick-view-image").src = card.dataset.image || "";
            document.getElementById("quick-view-title").textContent = card.querySelector("h3")?.textContent.trim() || "Book";
            document.getElementById("quick-view-author").textContent = card.dataset.author || "";
            document.getElementById("quick-view-price").textContent = formatPaise(card.dataset.price);
            document.getElementById("quick-view-description").textContent = card.dataset.description || "";
            document.getElementById("quick-view-link").href = card.dataset.url || "#";
            quickDialog.showModal();
        }));
        if (close) close.addEventListener("click", () => quickDialog.close());
        quickDialog.addEventListener("click", e => { if (e.target === quickDialog) quickDialog.close(); });
    }

    // Step 163: shared delete confirmation; form submission stays server-side.
    const deleteDialog = document.getElementById("delete-confirm-dialog"); let pendingDeleteForm = null;
    document.querySelectorAll("form[data-delete-confirm]").forEach(form => form.addEventListener("submit", function (event) {
        if (!deleteDialog || typeof deleteDialog.showModal !== "function") { if (!window.confirm(form.dataset.confirmMessage || "Are you sure?")) event.preventDefault(); return; }
        if (form.dataset.confirmed === "yes") return; event.preventDefault(); pendingDeleteForm = form;
        const title = document.getElementById("confirm-dialog-title"); if (title) title.textContent = form.dataset.confirmMessage || "Delete this book?";
        deleteDialog.showModal();
    }));
    const confirmDelete = document.getElementById("confirm-delete-action");
    if (confirmDelete) confirmDelete.addEventListener("click", function () { if (pendingDeleteForm) { pendingDeleteForm.dataset.confirmed = "yes"; deleteDialog.close(); pendingDeleteForm.submit(); } });

    // Step 147 + 169: quantity stepper and live cart totals in integer paise.
    document.querySelectorAll("[data-cart-item]").forEach(item => {
        const input = item.querySelector("[data-cart-quantity]"); const line = item.querySelector("[data-line-total]"); if (!input) return;
        const update = () => { const qty = Math.max(1, Math.min(Number(input.max || 999), Number(input.value || 1))); input.value = qty; const total = qty * Number(item.dataset.price || 0); if (line) line.textContent = formatPaise(total); };
        input.addEventListener("input", update);
        item.querySelectorAll("[data-quantity-change]").forEach(button => button.addEventListener("click", () => { input.value = Math.max(1, Math.min(Number(input.max || 999), Number(input.value || 1) + Number(button.dataset.quantityChange))); update(); }));
    });
    const cartTotal = document.getElementById("cart-grand-total");
    if (cartTotal) { const updateGrand = () => { let sum = 0; document.querySelectorAll("[data-cart-item]").forEach(item => { sum += Number(item.dataset.price || 0) * Math.max(1, Number(item.querySelector("[data-cart-quantity]")?.value || 1)); }); sum += Number(cartTotal.dataset.fixedAdjustment || 0); cartTotal.textContent = formatPaise(Math.max(0, sum)); }; document.querySelectorAll("[data-cart-quantity]").forEach(i => i.addEventListener("input", updateGrand)); document.querySelectorAll("[data-quantity-change]").forEach(b => b.addEventListener("click", updateGrand)); }

    // Step 148: live character counters for 200-character review/address fields.
    document.querySelectorAll("textarea[maxlength='200']").forEach(area => { const counter = area.parentElement.querySelector("[data-character-counter]"); if (counter) { const refresh = () => counter.textContent = area.value.length + " / 200"; area.addEventListener("input", refresh); refresh(); } });

    // Step 149 + 178: registration password matching and strength.
    const password = document.getElementById("password"); const confirm = document.getElementById("confirm_password"); const hint = document.getElementById("password-match-hint"); const strengthBar = document.getElementById("password-strength-bar"); const strengthLabel = document.getElementById("password-strength-label");
    function updatePasswordHints() {
        if (password && confirm && hint) { const mismatch = confirm.value && password.value !== confirm.value; hint.textContent = mismatch ? "Passwords do not match" : (confirm.value ? "Passwords match" : ""); hint.classList.toggle("is-match", !!confirm.value && !mismatch); }
        if (password && strengthBar && strengthLabel) { const value = password.value; const hasLength = value.length >= 8; const hasNumber = /\d/.test(value); const hasCapital = /[A-Z]/.test(value); const score = [hasLength,hasNumber,hasCapital].filter(Boolean).length; strengthBar.className = score >= 3 ? "strong" : score === 2 ? "medium" : ""; strengthBar.style.width = score === 0 ? "0" : score === 1 ? "32%" : score === 2 ? "65%" : "100%"; strengthLabel.textContent = score >= 3 ? "Strong" : score === 2 ? "Medium" : "Weak"; }
    }
    if (password) password.addEventListener("input", updatePasswordHints); if (confirm) confirm.addEventListener("input", updatePasswordHints);

    // Step 166: book detail tabs hide inactive content without removing it.
    const tabButtons = document.querySelectorAll("[data-book-tab]");
    if (tabButtons.length) { const setTab = key => { tabButtons.forEach(b => b.classList.toggle("is-active", b.dataset.bookTab === key)); document.querySelectorAll("[data-book-tab-panel]").forEach(panel => panel.classList.toggle("is-tab-hidden", panel.dataset.bookTabPanel !== key)); }; tabButtons.forEach(b => b.addEventListener("click", () => setTab(b.dataset.bookTab))); setTab("description"); }

    // Step 174: only one FAQ item stays open.
    document.querySelectorAll(".faq-list details").forEach(detail => detail.addEventListener("toggle", function () { if (detail.open) document.querySelectorAll(".faq-list details").forEach(other => { if (other !== detail) other.open = false; }); }));

    // Step 180: copy order number, then restore button label after two seconds.
    document.querySelectorAll("[data-copy-order]").forEach(button => button.addEventListener("click", async function () { const original = "Copy"; try { await navigator.clipboard.writeText("#" + String(button.dataset.copyOrder)); button.textContent = "Copied!"; } catch (e) { button.textContent = "Copy failed"; } window.setTimeout(() => button.textContent = original, 2000); }));

    // Step 179: localStorage contains only book IDs; deleted IDs are ignored.
    const detailMatch = window.location.pathname.match(/^\/book\/(\d+)/);
    if (detailMatch) { try { let ids = JSON.parse(localStorage.getItem("pageturner-recent-books") || "[]"); if (!Array.isArray(ids)) ids = []; const id = Number(detailMatch[1]); ids = [id, ...ids.map(Number).filter(x => x !== id)].slice(0,4); localStorage.setItem("pageturner-recent-books", JSON.stringify(ids)); } catch (e) {} }
    const recentSection = document.getElementById("recently-viewed-section"); const recentGrid = document.getElementById("recently-viewed-grid");
    if (recentSection && recentGrid) { (async function () { let ids=[]; try { ids=JSON.parse(localStorage.getItem("pageturner-recent-books") || "[]"); } catch(e) {} const valid = Array.isArray(ids) ? ids.slice(0,4).map(Number).filter(Number.isFinite) : []; const books = await Promise.all(valid.map(async id => { try { const response=await fetch(`/api/book/${id}`); return response.ok ? await response.json() : null; } catch(e) { return null; } })); books.filter(Boolean).forEach(book => { const a=document.createElement("a"); a.className="recent-book-card"; a.href=book.url; const img=document.createElement("img"); img.src=book.image_url; img.alt=book.title; const info=document.createElement("span"); const title=document.createElement("strong"); title.textContent=book.title; const author=document.createElement("small"); author.textContent=book.author || ""; info.append(title,document.createElement("br"),author); a.append(img,info); recentGrid.append(a); }); if (books.some(Boolean)) recentSection.hidden=false; const kept=books.filter(Boolean).map(b=>b.id); try { localStorage.setItem("pageturner-recent-books",JSON.stringify(kept)); } catch(e) {} })(); }
});
function togglePassword() {
    const password = document.getElementById("password");
    const icon = document.getElementById("eyeIcon");

    password.type = password.type === "password" ? "text" : "password";

    icon.classList.toggle("fa-eye");
    icon.classList.toggle("fa-eye-slash");
}