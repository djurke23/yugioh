(() => {
  'use strict';

  const DATA = window.YGO_DATA;
  if (!DATA) {
    console.error('YGO_DATA missing!');
    return;
  }

  const STORAGE_KEYS = {
    wish: 'ygo_rs_wishlist_v1',
    owned: 'ygo_rs_owned_v1',
    theme: 'ygo_rs_theme_v1',
  };

  // --- Helpers ---
  const fmtRSD = (n) => {
    const num = Number(n);
    if (!Number.isFinite(num)) return '—';
    return num % 1 === 0
      ? num.toLocaleString('sr-RS')
      : num.toLocaleString('sr-RS', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  };

  const escapeHtml = (str) =>
    String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');

  const TIER_ORDER = { S: 1, A: 2, B: 3, C: 4, K: 5, null: 6, undefined: 6 };
  const TIER_LABELS = {
    S: 'S Tier • Top Meta',
    A: 'A Tier • Jak Meta',
    B: 'B Tier • Rogue / Locals',
    C: 'C Tier • Casual / Fun',
    K: 'K • Kolekcionarski',
  };

  const shopById = new Map(DATA.shops.map((s) => [s.id, s]));
  const catById = new Map(DATA.categories.map((c) => [c.id, c]));
  const metaById = new Map(DATA.metaTiers.map((m) => [m.id, m]));

  // Group offers by canonical productKey
  const productsMap = new Map();
  for (const offer of DATA.offers) {
    if (!productsMap.has(offer.productKey)) {
      productsMap.set(offer.productKey, {
        key: offer.productKey,
        title: offer.title,
        category: offer.category,
        image: offer.image,
        metaId: offer.metaId,
        tier: offer.tier,
        offers: [],
        tags: new Set(),
      });
    }
    const p = productsMap.get(offer.productKey);
    p.offers.push(offer);
    for (const t of offer.tags || []) p.tags.add(t);
  }

  const PRODUCTS = [];
  const cheapestByKey = new Map();

  for (const p of productsMap.values()) {
    // Sort offers cheapest first (out-of-stock last unless only offer)
    p.offers.sort((a, b) => {
      if (a.outOfStock !== b.outOfStock) return a.outOfStock ? 1 : -1;
      return a.price - b.price;
    });
    const inStockOffers = p.offers.filter((o) => !o.outOfStock);
    const activeOffers = inStockOffers.length ? inStockOffers : p.offers;

    p.inStockCount = inStockOffers.length;
    p.allOutOfStock = inStockOffers.length === 0;
    p.cheapest = activeOffers[0];
    p.mostExpensive = activeOffers[activeOffers.length - 1];
    p.saving = Math.max(0, Math.round(p.mostExpensive.price - p.cheapest.price));
    p.savingPct =
      p.mostExpensive.price > p.cheapest.price
        ? Math.round((p.saving / p.mostExpensive.price) * 100)
        : 0;
    p.maxDiscount = activeOffers.reduce((acc, o) => Math.max(acc, o.discount || 0), 0);
    p.hasDiscount = p.maxDiscount > 0;
    p.shopIds = new Set(p.offers.map((o) => o.shop));
    p.inStockShopIds = new Set(inStockOffers.map((o) => o.shop));
    p.hasOfficialShop = activeOffers.some((o) => shopById.get(o.shop)?.type !== 'KP Prodavac');
    p.tagsArr = Array.from(p.tags).filter((t) => !(t === 'RASPRODATO' && inStockOffers.length > 0));

    cheapestByKey.set(p.key, p.cheapest.price);
    PRODUCTS.push(p);
  }

  // Enrich raw offers with diff vs cheapest
  const ALL_OFFERS = DATA.offers.map((o) => {
    const best = cheapestByKey.get(o.productKey) ?? o.price;
    const diff = Math.round((o.price - best) * 100) / 100;
    return {
      ...o,
      diff,
      isCheapest: !o.outOfStock && diff <= 0.01,
    };
  });

  // Compute shop wins (#1 cheapest per unique product — only in-stock offers!)
  const shopStats = new Map();
  for (const s of DATA.shops) {
    shopStats.set(s.id, { count: 0, inStock: 0, wins: 0, minPrice: Infinity, totalPrice: 0 });
  }
  for (const o of ALL_OFFERS) {
    const st = shopStats.get(o.shop);
    if (!st) continue;
    st.count += 1;
    if (!o.outOfStock) {
      st.inStock += 1;
      st.totalPrice += o.price;
      if (o.price < st.minPrice) st.minPrice = o.price;
      if (o.isCheapest) st.wins += 1;
    }
  }

  // --- App State ---
  const loadSet = (key) => {
    try {
      const parsed = JSON.parse(localStorage.getItem(key) || '[]');
      return new Set(Array.isArray(parsed) ? parsed : []);
    } catch {
      return new Set();
    }
  };
  const saveSet = (key, set) => {
    try {
      localStorage.setItem(key, JSON.stringify(Array.from(set)));
    } catch {}
  };

  const state = {
    view: 'compare',
    search: '',
    category: 'all',
    tier: 'all',
    shop: 'all',
    sort: 'popular',
    maxPrice: 20000,
    inStockOnly: true,
    multiOnly: false,
    discountOnly: false,
    officialOnly: false,
    metaFilterTier: 'all',
    tableCat: 'all',
    tableShop: 'all',
    tableInStockOnly: true,
    tableBestOnly: false,
    tableSortCol: 'price',
    tableSortDir: 'asc',
    mylistSub: 'wish',
    wishlist: loadSet(STORAGE_KEYS.wish),
    owned: loadSet(STORAGE_KEYS.owned),
  };

  // --- DOM Refs ---
  const el = {
    search: document.getElementById('global-search'),
    clearSearch: document.getElementById('clear-search-btn'),
    themeToggle: document.getElementById('theme-toggle'),
    themeIcon: document.getElementById('theme-icon'),
    wishlistShortcut: document.getElementById('wishlist-shortcut'),
    wishlistBadge: document.getElementById('wishlist-badge'),
    tabs: Array.from(document.querySelectorAll('[role="tab"]')),
    panels: {
      compare: document.getElementById('panel-compare'),
      meta: document.getElementById('panel-meta'),
      all: document.getElementById('panel-all'),
      shops: document.getElementById('panel-shops'),
      mylist: document.getElementById('panel-mylist'),
    },
    spotlightBar: document.getElementById('spotlight-bar'),
    categoryBar: document.getElementById('category-bar'),
    filterTier: document.getElementById('filter-tier'),
    filterShop: document.getElementById('filter-shop'),
    filterSort: document.getElementById('filter-sort'),
    filterMaxPrice: document.getElementById('filter-max-price'),
    maxPriceLabel: document.getElementById('max-price-label'),
    filterInStockOnly: document.getElementById('filter-instock-only'),
    filterMultiOnly: document.getElementById('filter-multi-only'),
    filterDiscountOnly: document.getElementById('filter-discount-only'),
    filterOfficialOnly: document.getElementById('filter-official-only'),
    resetFiltersBtn: document.getElementById('reset-filters-btn'),
    emptyResetBtn: document.getElementById('empty-reset-btn'),
    compareResultsCount: document.getElementById('compare-results-count'),
    productGrid: document.getElementById('product-grid'),
    compareEmpty: document.getElementById('compare-empty'),
    metaTierFilter: document.getElementById('meta-tier-filter'),
    tierBoard: document.getElementById('tier-board'),
    sdCalcTbody: document.getElementById('sd-calc-tbody'),
    metaCardsGrid: document.getElementById('meta-cards-grid'),
    tableCatFilter: document.getElementById('table-cat-filter'),
    tableShopFilter: document.getElementById('table-shop-filter'),
    tableInStockOnly: document.getElementById('table-instock-only'),
    tableBestOnly: document.getElementById('table-best-only'),
    tableResultsCount: document.getElementById('table-results-count'),
    offersTbody: document.getElementById('offers-tbody'),
    offersTableHeaders: Array.from(document.querySelectorAll('#offers-table th.sortable')),
    shopsGrid: document.getElementById('shops-grid'),
    mylistSummary: document.getElementById('mylist-summary'),
    mylistGrid: document.getElementById('mylist-grid'),
    mylistEmpty: document.getElementById('mylist-empty'),
    mylistEmptyTitle: document.getElementById('mylist-empty-title'),
    mylistEmptyDesc: document.getElementById('mylist-empty-desc'),
    mylistBrowseBtn: document.getElementById('mylist-browse-btn'),
    mylistTabWish: document.getElementById('mylist-tab-wish'),
    mylistTabOwned: document.getElementById('mylist-tab-owned'),
    wishCountInner: document.getElementById('wish-count-inner'),
    ownedCountInner: document.getElementById('owned-count-inner'),
    modal: document.getElementById('product-modal'),
    modalBody: document.getElementById('modal-body'),
  };

  // --- Theme Handling ---
  function initTheme() {
    const saved = localStorage.getItem(STORAGE_KEYS.theme);
    const theme = saved || 'dark';
    document.documentElement.dataset.theme = theme;
    el.themeIcon.textContent = theme === 'dark' ? '☀' : '☾';
  }
  el.themeToggle.addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    localStorage.setItem(STORAGE_KEYS.theme, next);
    el.themeIcon.textContent = next === 'dark' ? '☀' : '☾';
  });

  // --- Dialog Light-Dismiss Fallback (Modern Web Guidance for Safari) ---
  if (!('closedBy' in HTMLDialogElement.prototype)) {
    const outside = (e, dialog) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    let pressedOutside = false;
    el.modal.addEventListener('pointerdown', (e) => {
      pressedOutside = outside(e, el.modal);
    });
    el.modal.addEventListener('pointerup', (e) => {
      if (pressedOutside && outside(e, el.modal)) el.modal.close();
    });
  }

  // --- Shop URL builder (prefers exact direct product URL!) ---
  function getShopLink(shopId, productName, directUrl) {
    if (directUrl) return directUrl;
    const shop = shopById.get(shopId);
    if (!shop) return '#';
    const q = encodeURIComponent(productName.replace(/—.*$/, '').replace(/\(.*?\)/g, '').trim().slice(0, 48));
    return shop.searchUrl ? shop.searchUrl.replace('{q}', q) : shop.url;
  }

  // --- KPIs & Spotlight ---
  function initStaticKPIs() {
    const inStockOffersCount = ALL_OFFERS.filter((o) => !o.outOfStock).length;
    const inStockProdsCount = PRODUCTS.filter((p) => !p.allOutOfStock).length;
    document.getElementById('header-subtitle').textContent = `Cenovnik • ${DATA.shops.length} prodavnica • Meta Tier Lista`;
    document.getElementById('kpi-offers').textContent = inStockOffersCount;
    document.getElementById('kpi-offers').nextElementSibling.textContent = `dostupnih (${ALL_OFFERS.length} ukupno) • ${DATA.shops.length} sajtova`;
    document.getElementById('kpi-products').textContent = inStockProdsCount;
    document.getElementById('tab-count-compare').textContent = inStockProdsCount;
    document.getElementById('tab-count-all').textContent = inStockOffersCount;
    document.getElementById('tab-count-shops').textContent = DATA.shops.length;
    document.getElementById('all-offers-heading').textContent = `Sve Ponude iz Svih ${DATA.shops.length} Prodavnica`;
    document.getElementById('shops-heading').textContent = `Svih ${DATA.shops.length} Yu-Gi-Oh! Prodavnica & KP Prodavaca`;
    document.getElementById('footer-stats').innerHTML = `<span>${inStockOffersCount} dostupnih (${ALL_OFFERS.length} ukupno)</span> • <span>${PRODUCTS.length} proizvoda</span> • <span>${DATA.shops.length} prodavnica</span>`;
    const multiCount = PRODUCTS.filter((p) => p.inStockCount >= 2).length;
    document.getElementById('kpi-multi-sub').textContent = `${multiCount} proizvoda dostupno na 2+ sajta`;

    const topSaving = [...PRODUCTS].filter((p) => !p.allOutOfStock).sort((a, b) => b.saving - a.saving)[0];
    if (topSaving) {
      document.getElementById('kpi-max-saving').textContent = `-${fmtRSD(topSaving.saving)} RSD`;
      document.getElementById('kpi-max-saving-name').textContent = `${topSaving.title} (-${topSaving.savingPct}%)`;
    }

    const bewd = productsMap.get('sd-blue-eyes-white-destiny');
    if (bewd) {
      document.getElementById('kpi-best-deck').textContent = `${fmtRSD(bewd.cheapest.price * 3)} RSD`;
    }

    // Populate shop selects
    const shopOpts = DATA.shops
      .map((s) => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.name)} (${shopStats.get(s.id)?.inStock || 0} na stanju)</option>`)
      .join('');
    el.filterShop.innerHTML = `<option value="all">Sve prodavnice (${DATA.shops.length})</option>` + shopOpts;
    el.tableShopFilter.innerHTML = `<option value="all">Sve prodavnice (${DATA.shops.length})</option>` + shopOpts;
    el.tableCatFilter.innerHTML = DATA.categories
      .map((c) => `<option value="${c.id}">${escapeHtml(c.label)}</option>`)
      .join('');

    // Spotlight highlights
    const picks = [
      { key: 'sd-blue-eyes-white-destiny', badge: '🔥 S-TIER BEST BUY', suffix: '3x ≈ 3.600 RSD' },
      { key: 'chronicles-spirit-charmers', badge: '💥 -50% POPUST', suffix: '8 sajtova' },
      { key: 'box-legendary-modern-2026', badge: '👑 MITSURUGI + STRIKER', suffix: '6 sajtova' },
      { key: 'sd-realm-of-light', badge: '⚡ NAJJEFTINIJI DECK', suffix: '7 sajtova' },
    ];
    el.spotlightBar.innerHTML = picks
      .map((pk) => {
        const p = productsMap.get(pk.key);
        if (!p) return '';
        return `
          <button type="button" class="spotlight-card" data-open-modal="${escapeHtml(p.key)}">
            <img class="spotlight-thumb" src="${escapeHtml(p.image)}" alt="${escapeHtml(p.title)}" width="52" height="52" fetchpriority="high">
            <div class="spotlight-info">
              <div class="spotlight-tag">${pk.badge}</div>
              <div class="spotlight-title">${escapeHtml(p.title)}</div>
              <div class="spotlight-price">${fmtRSD(p.cheapest.price)} RSD <span style="color:var(--text-muted);font-weight:500">• ${escapeHtml(p.cheapest.shop)}</span></div>
            </div>
          </button>`;
      })
      .join('');
  }

  // --- Category Bar ---
  function renderCategoryBar() {
    const visiblePool = state.inStockOnly ? PRODUCTS.filter((p) => !p.allOutOfStock) : PRODUCTS;
    const counts = new Map();
    counts.set('all', visiblePool.length);
    for (const p of visiblePool) {
      counts.set(p.category, (counts.get(p.category) || 0) + 1);
    }
    el.categoryBar.innerHTML = DATA.categories
      .map((c) => {
        const active = state.category === c.id;
        return `
          <button type="button" class="cat-chip" data-cat="${c.id}" aria-pressed="${active}">
            <span>${escapeHtml(c.short)}</span>
            <span class="cat-chip-cnt">${counts.get(c.id) || 0}</span>
          </button>`;
      })
      .join('');
  }

  // --- Render Product Card HTML ---
  function productCardHtml(p, index = 99) {
    const cat = catById.get(p.category);
    const shopObj = shopById.get(p.cheapest.shop);
    const isWish = state.wishlist.has(p.key);
    const isOwned = state.owned.has(p.key);
    const imgAttrs = index < 2 ? 'fetchpriority="high"' : 'loading="lazy"';
    const show3x = p.category === 'structure-deck' && !p.cheapest.outOfStock;

    return `
      <article class="product-card ${isOwned ? 'is-owned' : ''}">
        <div class="card-media" data-open-modal="${escapeHtml(p.key)}">
          <div class="card-badges-tl">
            ${p.tier ? `<span class="tier-badge tier-${p.tier}" title="${TIER_LABELS[p.tier]}">${p.tier === 'K' ? 'K • KOLEKCIJA' : p.tier + ' TIER'}</span>` : ''}
            ${p.maxDiscount > 0 ? `<span class="discount-pill">-${p.maxDiscount}%</span>` : ''}
          </div>
          <div class="card-badges-tr">
            <button type="button" class="mini-icon-btn ${isWish ? 'active-wish' : ''}" data-toggle-wish="${escapeHtml(p.key)}" title="Dodaj u Listu želja" aria-label="Dodaj ${escapeHtml(p.title)} u listu želja">★</button>
            <button type="button" class="mini-icon-btn ${isOwned ? 'active-owned' : ''}" data-toggle-owned="${escapeHtml(p.key)}" title="Označi da imam" aria-label="Označi ${escapeHtml(p.title)} kao kupljeno">✓</button>
          </div>
          <img src="${escapeHtml(p.image)}" alt="${escapeHtml(p.title)}" ${imgAttrs} decoding="async" onerror="this.style.opacity='0.2'">
          ${p.inStockCount > 1 ? `<span class="offer-count-pill">${p.inStockCount} prodavnica</span>` : p.allOutOfStock ? `<span class="offer-count-pill" style="border-color:rgba(244,63,94,0.6);color:var(--rose)">RASPRODATO</span>` : ''}
        </div>

        <div class="card-body">
          <div class="card-cat-row">
            <span>${escapeHtml(cat ? cat.short : p.category)}</span>
            ${p.cheapest.stock ? `<span class="emerald-text">Na stanju: ${p.cheapest.stock}</span>` : ''}
          </div>

          <h3 class="card-title" data-open-modal="${escapeHtml(p.key)}">${escapeHtml(p.title)}</h3>

          ${
            p.tagsArr.length
              ? `<div class="tag-row">${p.tagsArr
                  .slice(0, 4)
                  .map((t) => {
                    const cls = t === 'PRE-ORDER' ? 'tag-preorder' : t === 'RASPRODATO' ? 'tag-soldout' : '';
                    return `<span class="micro-tag ${cls}">${escapeHtml(t)}</span>`;
                  })
                  .join('')}</div>`
              : ''
          }

          <div class="card-price-block">
            <div class="price-main-row">
              <div class="price-now">${fmtRSD(p.cheapest.price)} <small>RSD</small></div>
              ${
                p.offers.length > 1 && p.mostExpensive.price > p.cheapest.price
                  ? `<span class="price-range">do ${fmtRSD(p.mostExpensive.price)} RSD</span>`
                  : p.cheapest.oldPrice
                  ? `<span class="price-range" style="text-decoration:line-through">${fmtRSD(p.cheapest.oldPrice)} RSD</span>`
                  : ''
              }
            </div>

            <div class="price-shop-row">
              <span class="best-shop-label">
                <span class="shop-dot" style="background:${shopObj?.color || '#d4af37'}"></span>
                ${escapeHtml(shopObj?.name || p.cheapest.shop)}
              </span>
              ${p.saving > 0 ? `<span class="saving-badge">Ušteda ${fmtRSD(p.saving)} RSD</span>` : ''}
            </div>

            ${
              show3x
                ? `<div class="sd-3x-hint"><span>3x Turnirski špil:</span><strong class="mono">${fmtRSD(p.cheapest.price * 3)} RSD</strong></div>`
                : ''
            }

            <div class="card-footer-actions">
              <button type="button" class="btn-gold btn-sm" data-open-modal="${escapeHtml(p.key)}">
                ${p.offers.length > 1 ? `Uporedi (${p.offers.length})` : 'Detalji &amp; Kupovina'}
              </button>
              <a class="btn-ghost btn-sm" href="${escapeHtml(getShopLink(p.cheapest.shop, p.title, p.cheapest.url))}" target="_blank" rel="noopener noreferrer" title="${p.cheapest.url ? 'Otvori tačan proizvod na sajtu' : 'Pretraži na sajtu'}">Sajt ↗</a>
            </div>
          </div>
        </div>
      </article>`;
  }

  // --- View 1: Compare Grid ---
  function renderCompareView() {
    const q = state.search.trim().toLowerCase();
    let list = PRODUCTS.filter((p) => {
      if (state.inStockOnly && p.allOutOfStock) return false;
      if (state.category !== 'all' && p.category !== state.category) return false;
      if (state.tier !== 'all' && p.tier !== state.tier) return false;
      if (state.shop !== 'all') {
        const setToCheck = state.inStockOnly ? p.inStockShopIds : p.shopIds;
        if (!setToCheck.has(state.shop)) return false;
      }
      if (state.maxPrice < 20000 && p.cheapest.price > state.maxPrice) return false;
      if (state.multiOnly && (state.inStockOnly ? p.inStockCount < 2 : p.offers.length < 2)) return false;
      if (state.discountOnly && !p.hasDiscount) return false;
      if (state.officialOnly && !p.hasOfficialShop) return false;
      if (q) {
        const hay = [
          p.title,
          p.category,
          ...p.tagsArr,
          ...p.offers.map((o) => `${o.rawName} ${o.shop}`),
          p.metaId ? metaById.get(p.metaId)?.name || '' : '',
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      switch (state.sort) {
        case 'price-asc':
          return a.cheapest.price - b.cheapest.price;
        case 'price-desc':
          return b.cheapest.price - a.cheapest.price;
        case 'saving-desc':
          return b.saving - a.saving || b.offers.length - a.offers.length;
        case 'meta':
          return (TIER_ORDER[a.tier] || 9) - (TIER_ORDER[b.tier] || 9) || a.cheapest.price - b.cheapest.price;
        case 'name':
          return a.title.localeCompare(b.title, 'sr');
        case 'popular':
        default:
          return b.inStockCount - a.inStockCount || (TIER_ORDER[a.tier] || 9) - (TIER_ORDER[b.tier] || 9) || a.cheapest.price - b.cheapest.price;
      }
    });

    el.compareResultsCount.textContent = `Prikazano ${list.length} od ${PRODUCTS.length} proizvoda`;
    el.compareEmpty.hidden = list.length > 0;
    el.productGrid.innerHTML = list.map((p, idx) => productCardHtml(p, idx)).join('');
  }

  // --- View 2: Meta Tier List ---
  function renderMetaView() {
    const q = state.search.trim().toLowerCase();
    const tiers = [
      { id: 'S', sub: 'Top Meta' },
      { id: 'A', sub: 'Jak Meta' },
      { id: 'B', sub: 'Rogue' },
      { id: 'C', sub: 'Casual' },
      { id: 'K', sub: 'Kolekcija' },
    ];

    const filteredMeta = DATA.metaTiers.filter((m) => {
      if (state.metaFilterTier !== 'all' && m.tier !== state.metaFilterTier) return false;
      if (q) {
        const hay = `${m.name} ${m.playstyle} ${m.summary} ${m.keyCards.join(' ')}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    // Visual Tier Board
    el.tierBoard.innerHTML = tiers
      .filter((t) => state.metaFilterTier === 'all' || state.metaFilterTier === t.id)
      .map((t) => {
        const items = filteredMeta.filter((m) => m.tier === t.id);
        if (!items.length) return '';
        return `
          <div class="tier-row">
            <div class="tier-row-label tier-${t.id}">
              <strong>${t.id}</strong>
              <span>${t.sub}</span>
            </div>
            <div class="tier-row-items">
              ${items
                .map((m) => {
                  const relatedProds = m.relatedKeys.map((k) => productsMap.get(k)).filter(Boolean);
                  const minP = relatedProds.length ? Math.min(...relatedProds.map((x) => x.cheapest.price)) : null;
                  return `
                    <button type="button" class="tier-tile" data-scroll-meta="${escapeHtml(m.id)}">
                      <img src="${escapeHtml(m.image)}" alt="${escapeHtml(m.name)}" loading="lazy" width="46" height="46">
                      <div>
                        <div class="tier-tile-name">${escapeHtml(m.name)}</div>
                        <div class="tier-tile-meta">Snaga ${m.power}/10 ${minP ? `• od ${fmtRSD(minP)} RSD` : ''}</div>
                      </div>
                    </button>`;
                })
                .join('')}
            </div>
          </div>`;
      })
      .join('');

    // 3x Structure Deck Calculator Table
    const sdStaples = {
      'sd-blue-eyes-white-destiny': 'Ash Blossom, Infinite Impermanence, Effect Veiler, Nibiru',
      'sd-fire-kings': 'Infinite Impermanence, Droll & Lock Bird, Solemn Judgment',
      'sd-albaz-strike': 'Super Polymerization, Pot of Extravagance, Called by the Grave',
      'sd-crimson-king': 'Resonator engine + Red Supernova Dragon (lak Synchro kombo)',
      'sd-beware-of-traptrix': 'Ash Blossom, Evenly Matched, Harpie\'s Feather Duster, Raigeki',
      'sd-dark-world': 'Skill Drain, Danger! sinergija, ultra jeftin 3x kombo',
      'sd-realm-of-light': 'Najjeftiniji SD (903 RSD) — odlična baza za LEDE Lightsworn',
      'sd-cyber-strike': 'Infinite Impermanence u svakoj kutiji + Going 2nd OTK',
      'sd-crystal-beasts': 'Ash Blossom, Dimension Shifter, Ghost Belle, Cosmic Cyclone',
      'sd-shaddoll-showdown': 'El Shaddoll Winda / Construct + Super Polymerization',
      'sd-freezing-chains': 'Ice Barrier Synchro baza (jaka uz Terminal Revenge podršku)',
      'sd-pendulum-domination': 'D/D/D Pendulum / Synchro / Xyz / Fusion combo',
    };

    const sds = PRODUCTS.filter((p) => p.category === 'structure-deck' && !p.cheapest.outOfStock)
      .sort((a, b) => (TIER_ORDER[a.tier] || 9) - (TIER_ORDER[b.tier] || 9) || a.cheapest.price - b.cheapest.price);

    el.sdCalcTbody.innerHTML = sds
      .map((p) => {
        const shopObj = shopById.get(p.cheapest.shop);
        return `
          <tr>
            <td data-label="Structure Deck">
              <div class="table-prod-cell">
                <img class="table-thumb" src="${escapeHtml(p.image)}" alt="" loading="lazy" width="40" height="40">
                <button type="button" class="table-prod-btn" data-open-modal="${escapeHtml(p.key)}">${escapeHtml(p.title)}</button>
              </div>
            </td>
            <td data-label="Meta Tier"><span class="tier-badge tier-${p.tier || 'C'}">${p.tier || 'C'} TIER</span></td>
            <td data-label="1x Cena" class="num mono"><strong>${fmtRSD(p.cheapest.price)} RSD</strong></td>
            <td data-label="3x Ukupno" class="num mono gold-text"><strong>${fmtRSD(p.cheapest.price * 3)} RSD</strong></td>
            <td data-label="Najjeftiniji Sajt">${escapeHtml(shopObj?.name || p.cheapest.shop)}</td>
            <td data-label="Staples / Napomena" style="color:var(--text-dim);font-size:12px">${escapeHtml(sdStaples[p.key] || 'Kolekcionarski / Casual Structure Deck')}</td>
            <td data-label="Akcija"><button type="button" class="btn-gold btn-sm" data-open-modal="${escapeHtml(p.key)}">Uporedi (${p.offers.length})</button></td>
          </tr>`;
      })
      .join('');

    // Detailed Meta Cards
    el.metaCardsGrid.innerHTML = filteredMeta
      .map((m) => {
        const relatedProds = m.relatedKeys.map((k) => productsMap.get(k)).filter(Boolean);
        return `
          <article class="meta-detail-card" id="meta-card-${escapeHtml(m.id)}">
            <div class="meta-detail-head">
              <img class="meta-detail-img" src="${escapeHtml(m.image)}" alt="${escapeHtml(m.name)}" loading="lazy" width="78" height="78">
              <div>
                <span class="tier-badge tier-${m.tier}">${TIER_LABELS[m.tier]}</span>
                <h4 class="meta-detail-title">${escapeHtml(m.name)}</h4>
                <div class="meta-playstyle">${escapeHtml(m.playstyle)} • Težina: <strong>${escapeHtml(m.difficulty)}</strong></div>
              </div>
            </div>

            <div class="power-bar-wrap">
              <span class="mono" style="font-size:12px;color:var(--text-dim)">SNAGA</span>
              <div class="power-track"><div class="power-fill tier-${m.tier}" style="width:${Math.min(100, m.power * 10)}%"></div></div>
              <strong class="mono" style="font-size:13px">${m.power}/10</strong>
            </div>

            <p class="meta-summary">${escapeHtml(m.summary)}</p>

            <div style="font-size:12px;color:var(--gold-bright);background:var(--gold-soft);padding:8px 10px;border-radius:9px;border:1px solid rgba(212,175,55,0.28)">
              <strong>Šta kupiti:</strong> ${escapeHtml(m.copiesNeeded)}
            </div>

            <div class="pros-cons">
              <div class="pros-box">
                <h4>Prednosti</h4>
                <ul>${m.strengths.map((s) => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
              </div>
              <div class="cons-box">
                <h4>Slabosti</h4>
                <ul>${m.weaknesses.map((w) => `<li>${escapeHtml(w)}</li>`).join('')}</ul>
              </div>
            </div>

            <div>
              <div class="meta-buy-label" style="margin-bottom:5px">Ključne karte &amp; Staples</div>
              <div class="key-cards-row">
                ${m.keyCards.map((kc) => `<span class="key-card-chip">${escapeHtml(kc)}</span>`).join('')}
              </div>
            </div>

            ${
              relatedProds.length
                ? `<div class="meta-buy-box">
                    <div class="meta-buy-label">Najjeftinije ponude u Srbiji (${relatedProds.length})</div>
                    ${relatedProds
                      .slice(0, 4)
                      .map(
                        (rp) => `
                        <button type="button" class="meta-product-link" data-open-modal="${escapeHtml(rp.key)}">
                          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(rp.title)}</span>
                          <span class="mono emerald-text" style="flex-shrink:0;font-weight:700">${fmtRSD(rp.cheapest.price)} RSD <small style="color:var(--text-muted)">(${escapeHtml(shopById.get(rp.cheapest.shop)?.name || rp.cheapest.shop)})</small></span>
                        </button>`
                      )
                      .join('')}
                  </div>`
                : ''
            }
          </article>`;
      })
      .join('');
  }

  // --- View 3: All Offers Table ---
  function renderAllOffersTable() {
    const q = state.search.trim().toLowerCase();
    let rows = ALL_OFFERS.filter((o) => {
      if (state.tableInStockOnly && o.outOfStock) return false;
      if (state.tableCat !== 'all' && o.category !== state.tableCat) return false;
      if (state.tableShop !== 'all' && o.shop !== state.tableShop) return false;
      if (state.tableBestOnly && !o.isCheapest) return false;
      if (q) {
        const hay = `${o.title} ${o.rawName} ${o.shop} ${o.rawCategory}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const dir = state.tableSortDir === 'asc' ? 1 : -1;
    rows.sort((a, b) => {
      switch (state.tableSortCol) {
        case 'title':
          return dir * a.title.localeCompare(b.title, 'sr');
        case 'category':
          return dir * a.category.localeCompare(b.category);
        case 'tier':
          return dir * ((TIER_ORDER[a.tier] || 9) - (TIER_ORDER[b.tier] || 9));
        case 'shop':
          return dir * a.shop.localeCompare(b.shop, 'sr');
        case 'diff':
          return dir * (a.diff - b.diff);
        case 'price':
        default:
          return dir * (a.price - b.price);
      }
    });

    el.tableResultsCount.textContent = `Prikazano ${rows.length} od ${ALL_OFFERS.length} ponuda`;
    el.offersTbody.innerHTML = rows
      .map((o) => {
        const shopObj = shopById.get(o.shop);
        const catObj = catById.get(o.category);
        let statusHtml = '<span style="color:var(--emerald);font-weight:600">Dostupno</span>';
        if (o.outOfStock) statusHtml = '<span style="color:var(--rose);font-weight:700">RASPRODATO</span>';
        else if (o.tags.includes('PRE-ORDER')) statusHtml = '<span style="color:var(--sky);font-weight:700">PRE-ORDER</span>';
        else if (o.stock) statusHtml = `<span style="color:var(--emerald);font-weight:700">Lager: ${o.stock} kom</span>`;
        if (o.discount) statusHtml += ` <span class="discount-pill" style="margin-left:4px">-${o.discount}%</span>`;

        return `
          <tr class="${o.isCheapest ? 'is-best-row' : ''}">
            <td data-label="Proizvod">
              <div class="table-prod-cell">
                <img class="table-thumb" src="${escapeHtml(o.image)}" alt="" loading="lazy" width="40" height="40">
                <div>
                  <button type="button" class="table-prod-btn" data-open-modal="${escapeHtml(o.productKey)}">${escapeHtml(o.title)}</button>
                  <div class="table-raw-sub">${escapeHtml(o.rawName)}</div>
                </div>
              </div>
            </td>
            <td data-label="Kategorija">${escapeHtml(catObj?.short || o.category)}</td>
            <td data-label="Tier">${o.tier ? `<span class="tier-badge tier-${o.tier}">${o.tier}</span>` : '<span style="color:var(--text-muted)">—</span>'}</td>
            <td data-label="Prodavnica">
              <span class="best-shop-label">
                <span class="shop-dot" style="background:${shopObj?.color || '#d4af37'}"></span>
                ${escapeHtml(shopObj?.name || o.shop)}
              </span>
            </td>
            <td data-label="Cena" class="num mono">
              <strong style="color:${o.isCheapest ? 'var(--emerald)' : 'var(--text)'}">${fmtRSD(o.price)} RSD</strong>
              ${o.oldPrice ? `<div style="font-size:11px;color:var(--text-muted);text-decoration:line-through">${fmtRSD(o.oldPrice)}</div>` : ''}
            </td>
            <td data-label="Vs. Najjeftinije" class="num mono">
              ${
                o.isCheapest
                  ? '<span class="saving-badge">★ NAJJEFTINIJE</span>'
                  : `<span style="color:var(--text-muted)">+${fmtRSD(o.diff)} RSD</span>`
              }
            </td>
            <td data-label="Status">${statusHtml}</td>
            <td data-label="Link">
              <a class="btn-ghost btn-sm" href="${escapeHtml(getShopLink(o.shop, o.rawName, o.url))}" target="_blank" rel="noopener noreferrer">${o.url ? 'Proizvod ↗' : 'Traži ↗'}</a>
            </td>
          </tr>`;
      })
      .join('');
  }

  // --- View 4: Shops Directory ---
  function renderShopsView() {
    const sorted = [...DATA.shops].sort((a, b) => (shopStats.get(b.id)?.wins || 0) - (shopStats.get(a.id)?.wins || 0));
    el.shopsGrid.innerHTML = sorted
      .map((s) => {
        const st = shopStats.get(s.id) || { count: 0, wins: 0, minPrice: 0 };
        return `
          <article class="shop-card">
            <div class="shop-card-top">
              <div>
                <h3 class="shop-name">
                  <span class="shop-dot" style="width:11px;height:11px;background:${s.color}"></span>
                  ${escapeHtml(s.name)}
                </h3>
                <div style="font-size:12px;color:var(--text-muted);margin-top:2px">${escapeHtml(s.city)}</div>
              </div>
              <span class="shop-type-pill">${escapeHtml(s.type)}</span>
            </div>
            <div class="shop-stats">
              <div>
                <div class="shop-stat-val">${st.inStock}</div>
                <div class="shop-stat-lbl">Na stanju</div>
              </div>
              <div>
                <div class="shop-stat-val emerald-text">${st.wins}</div>
                <div class="shop-stat-lbl">#1 Najjeftinije</div>
              </div>
              <div>
                <div class="shop-stat-val gold-text">${st.minPrice < Infinity ? fmtRSD(st.minPrice) : '—'}</div>
                <div class="shop-stat-lbl">Od (RSD)</div>
              </div>
            </div>
            <p class="shop-note">${escapeHtml(s.note)}</p>
            <div class="shop-actions">
              <button type="button" class="btn-gold btn-sm" data-filter-by-shop="${escapeHtml(s.id)}">Prikaži proizvode (${st.inStock})</button>
              <a class="btn-ghost btn-sm" href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">Sajt ↗</a>
            </div>
          </article>`;
      })
      .join('');
  }

  // --- View 5: My Wishlist & Collection ---
  function updateListBadges() {
    const total = state.wishlist.size;
    el.wishlistBadge.textContent = total;
    document.getElementById('tab-count-mylist').textContent = state.wishlist.size + state.owned.size;
    el.wishCountInner.textContent = state.wishlist.size;
    el.ownedCountInner.textContent = state.owned.size;
  }

  function renderMyListView() {
    updateListBadges();
    const isWish = state.mylistSub === 'wish';
    el.mylistTabWish.className = isWish ? 'btn-gold btn-sm' : 'btn-ghost btn-sm';
    el.mylistTabOwned.className = !isWish ? 'btn-gold btn-sm' : 'btn-ghost btn-sm';

    const keySet = isWish ? state.wishlist : state.owned;
    const items = Array.from(keySet).map((k) => productsMap.get(k)).filter(Boolean);

    if (!items.length) {
      el.mylistSummary.innerHTML = '';
      el.mylistGrid.innerHTML = '';
      el.mylistEmpty.hidden = false;
      el.mylistEmptyTitle.textContent = isWish ? 'Tvoja lista želja je prazna' : 'Još nemaš označenih proizvoda u kolekciji';
      el.mylistEmptyDesc.textContent = isWish
        ? 'Klikni na ★ na bilo kom proizvodu da ga ubaciš u plan kupovine i vidiš gde je najjeftinije.'
        : 'Klikni na ✓ na bilo kom proizvodu koji već poseduješ da pratiš vrednost svoje kolekcije.';
      return;
    }

    el.mylistEmpty.hidden = true;
    const totalMin = items.reduce((sum, p) => sum + p.cheapest.price, 0);
    const totalMax = items.reduce((sum, p) => sum + p.mostExpensive.price, 0);
    const totalSaved = Math.max(0, Math.round(totalMax - totalMin));

    // Group cheapest buys by shop
    const byShop = new Map();
    for (const p of items) {
      const sh = p.cheapest.shop;
      if (!byShop.has(sh)) byShop.set(sh, { count: 0, total: 0 });
      const entry = byShop.get(sh);
      entry.count += 1;
      entry.total += p.cheapest.price;
    }

    el.mylistSummary.innerHTML = `
      <div class="plan-card">
        <div>
          <div class="kpi-label">${isWish ? 'Najjeftiniji plan kupovine' : 'Procenjena vrednost kolekcije'}</div>
          <div class="kpi-value emerald-text">${fmtRSD(totalMin)} RSD <span style="font-size:13px;color:var(--text-dim);font-weight:500">(${items.length} proizvoda)</span></div>
          ${totalSaved > 0 ? `<div style="font-size:12.5px;color:var(--gold-bright);margin-top:2px">Ušteda u odnosu na najskuplje sajtove: <strong>${fmtRSD(totalSaved)} RSD</strong></div>` : ''}
          <div class="plan-shops">
            ${Array.from(byShop.entries())
              .map(
                ([sh, info]) =>
                  `<span class="plan-shop-chip"><strong>${escapeHtml(shopById.get(sh)?.name || sh)}</strong>: ${info.count} kom (${fmtRSD(info.total)} RSD)</span>`
              )
              .join('')}
          </div>
        </div>
        <button type="button" class="btn-ghost btn-sm" id="clear-current-list-btn">Isprazni listu</button>
      </div>`;

    document.getElementById('clear-current-list-btn')?.addEventListener('click', () => {
      keySet.clear();
      saveSet(isWish ? STORAGE_KEYS.wish : STORAGE_KEYS.owned, keySet);
      renderAllActive();
    });

    el.mylistGrid.innerHTML = items.map((p, idx) => productCardHtml(p, idx)).join('');
  }

  // --- Modal: Product Comparison & Meta Details ---
  function openProductModal(productKey) {
    const p = productsMap.get(productKey);
    if (!p) return;
    const cat = catById.get(p.category);
    const meta = p.metaId ? metaById.get(p.metaId) : null;
    const isWish = state.wishlist.has(p.key);
    const isOwned = state.owned.has(p.key);

    el.modalBody.innerHTML = `
      <div class="dialog-header">
        <img class="dialog-img" src="${escapeHtml(p.image)}" alt="${escapeHtml(p.title)}" width="96" height="96">
        <div style="min-width:0;flex:1">
          <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">
            <span class="shop-type-pill">${escapeHtml(cat?.label || p.category)}</span>
            ${p.tier ? `<span class="tier-badge tier-${p.tier}">${TIER_LABELS[p.tier]}</span>` : ''}
            ${p.tagsArr.map((t) => `<span class="micro-tag">${escapeHtml(t)}</span>`).join('')}
          </div>
          <h1 id="modal-title" class="dialog-title">${escapeHtml(p.title)}</h1>
          <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:8px">
            <button type="button" class="btn-ghost btn-sm" data-modal-wish="${escapeHtml(p.key)}">${isWish ? '★ Na listi želja' : '☆ Dodaj u listu želja'}</button>
            <button type="button" class="btn-ghost btn-sm" data-modal-owned="${escapeHtml(p.key)}">${isOwned ? '✓ U kolekciji' : '+ Označi da imam'}</button>
          </div>
        </div>
        <button type="button" class="dialog-close-btn" id="modal-x-close" aria-label="Zatvori prozor">×</button>
      </div>

      <div class="dialog-content">
        <div class="modal-kpi-row">
          <div class="modal-kpi">
            <span>Najniža cena</span>
            <strong class="emerald-text">${fmtRSD(p.cheapest.price)} RSD</strong>
            <div style="font-size:11.5px;color:var(--text-dim)">${escapeHtml(shopById.get(p.cheapest.shop)?.name || p.cheapest.shop)}</div>
          </div>
          <div class="modal-kpi">
            <span>Najskuplje</span>
            <strong>${fmtRSD(p.mostExpensive.price)} RSD</strong>
            <div style="font-size:11.5px;color:var(--text-dim)">${escapeHtml(shopById.get(p.mostExpensive.shop)?.name || p.mostExpensive.shop)}</div>
          </div>
          <div class="modal-kpi">
            <span>Ušteda kupovinom najjeftinije</span>
            <strong class="gold-text">${fmtRSD(p.saving)} RSD ${p.savingPct > 0 ? `(-${p.savingPct}%)` : ''}</strong>
            <div style="font-size:11.5px;color:var(--text-dim)">Upoređeno ${p.offers.length} ponuda</div>
          </div>
          ${
            p.category === 'structure-deck'
              ? `<div class="modal-kpi">
                  <span>3x Turnirski špil</span>
                  <strong class="gold-text">${fmtRSD(p.cheapest.price * 3)} RSD</strong>
                  <div style="font-size:11.5px;color:var(--text-dim)">3 kopije po najnižoj ceni</div>
                </div>`
              : ''
          }
        </div>

        ${
          meta
            ? `<div class="modal-meta-box">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px">
                  <strong style="font-size:14px">🏆 Meta Ocena: ${escapeHtml(meta.name)} (${meta.power}/10)</strong>
                  <button type="button" class="btn-ghost btn-sm" data-jump-meta="${escapeHtml(meta.id)}">Otvori u Meta Tier Listi →</button>
                </div>
                <p style="margin:0 0 8px;font-size:13px;color:var(--text-dim)">${escapeHtml(meta.summary)}</p>
                <div class="key-cards-row">
                  ${meta.keyCards.map((kc) => `<span class="key-card-chip">${escapeHtml(kc)}</span>`).join('')}
                </div>
              </div>`
            : ''
        }

        <div>
          <h2 style="margin:0 0 10px;font-size:14px;text-transform:uppercase;letter-spacing:0.06em;color:var(--text-dim)">Sve ponude sortirane od najjeftinije (${p.offers.length})</h2>
          <div class="offer-list">
            ${p.offers
              .map((o, idx) => {
                const shopObj = shopById.get(o.shop);
                const diff = Math.round((o.price - p.cheapest.price) * 100) / 100;
                const isBest = !o.outOfStock && idx === 0;
                return `
                  <div class="offer-row ${isBest ? 'is-cheapest' : ''}">
                    <span class="offer-rank">${isBest ? '#1 NAJJEFTINIJE' : `#${idx + 1}`}</span>
                    <div class="offer-shop-main">
                      <div class="offer-shop-name">
                        <span class="shop-dot" style="background:${shopObj?.color || '#d4af37'}"></span>
                        <span>${escapeHtml(shopObj?.name || o.shop)}</span>
                        <span class="micro-tag">${escapeHtml(shopObj?.type || '')}</span>
                        ${o.discount ? `<span class="discount-pill">-${o.discount}%</span>` : ''}
                        ${o.stock ? `<span class="micro-tag" style="color:var(--emerald);border-color:rgba(34,197,94,0.4)">Lager: ${o.stock} kom</span>` : ''}
                        ${o.outOfStock ? `<span class="micro-tag tag-soldout">RASPRODATO</span>` : ''}
                      </div>
                      <div class="offer-raw-name">${escapeHtml(o.rawName)}${o.note ? ` • ${escapeHtml(o.note)}` : ''}</div>
                    </div>
                    <div class="offer-price-col">
                      <div>
                        <div class="offer-price-val" style="color:${isBest ? 'var(--emerald)' : 'var(--text)'}">${fmtRSD(o.price)} RSD</div>
                        <div class="offer-diff">${isBest ? 'Najbolja cena' : `+${fmtRSD(diff)} RSD`}</div>
                      </div>
                      <a class="btn-gold btn-sm" href="${escapeHtml(getShopLink(o.shop, o.rawName, o.url))}" target="_blank" rel="noopener noreferrer">${o.url ? 'Kupi direktno ↗' : 'Traži na sajtu ↗'}</a>
                    </div>
                  </div>`;
              })
              .join('')}
          </div>
        </div>
      </div>

      <div class="dialog-footer">
        <span class="mono" style="font-size:11.5px;color:var(--text-muted)">${p.offers.length} prodavnica • klikni van prozora ili Esc za zatvaranje</span>
        <form method="dialog">
          <button type="submit" class="btn-gold btn-sm" autofocus>Zatvori</button>
        </form>
      </div>`;

    document.getElementById('modal-x-close')?.addEventListener('click', () => el.modal.close());
    if (!el.modal.open) el.modal.showModal();
  }

  // --- View Switching ---
  function switchView(nextView) {
    state.view = nextView;
    for (const tab of el.tabs) {
      const selected = tab.dataset.view === nextView;
      tab.setAttribute('aria-selected', String(selected));
      if (selected) {
        tab.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      }
    }
    for (const [k, panel] of Object.entries(el.panels)) {
      panel.hidden = k !== nextView;
    }
    renderAllActive();
  }

  function renderAllActive() {
    updateListBadges();
    renderCategoryBar();
    if (state.view === 'compare') renderCompareView();
    else if (state.view === 'meta') renderMetaView();
    else if (state.view === 'all') renderAllOffersTable();
    else if (state.view === 'shops') renderShopsView();
    else if (state.view === 'mylist') renderMyListView();
  }

  // --- Event Listeners ---
  el.tabs.forEach((tab) => {
    tab.addEventListener('click', () => switchView(tab.dataset.view));
  });

  el.wishlistShortcut.addEventListener('click', () => switchView('mylist'));
  el.mylistBrowseBtn.addEventListener('click', () => switchView('compare'));
  el.mylistTabWish.addEventListener('click', () => {
    state.mylistSub = 'wish';
    renderMyListView();
  });
  el.mylistTabOwned.addEventListener('click', () => {
    state.mylistSub = 'owned';
    renderMyListView();
  });

  el.search.addEventListener('input', () => {
    state.search = el.search.value;
    el.clearSearch.hidden = !state.search;
    renderAllActive();
  });
  el.clearSearch.addEventListener('click', () => {
    state.search = '';
    el.search.value = '';
    el.clearSearch.hidden = true;
    el.search.focus();
    renderAllActive();
  });

  el.categoryBar.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-cat]');
    if (!btn) return;
    state.category = btn.dataset.cat;
    renderCategoryBar();
    renderCompareView();
  });

  el.filterTier.addEventListener('change', () => {
    state.tier = el.filterTier.value;
    renderCompareView();
  });
  el.filterShop.addEventListener('change', () => {
    state.shop = el.filterShop.value;
    renderCompareView();
  });
  el.filterSort.addEventListener('change', () => {
    state.sort = el.filterSort.value;
    renderCompareView();
  });
  el.filterMaxPrice.addEventListener('input', () => {
    state.maxPrice = Number(el.filterMaxPrice.value);
    el.maxPriceLabel.textContent = state.maxPrice >= 20000 ? 'Sve' : `do ${fmtRSD(state.maxPrice)} RSD`;
    renderCompareView();
  });
  el.filterInStockOnly.addEventListener('change', () => {
    state.inStockOnly = el.filterInStockOnly.checked;
    renderCategoryBar();
    renderCompareView();
  });
  el.filterMultiOnly.addEventListener('change', () => {
    state.multiOnly = el.filterMultiOnly.checked;
    renderCompareView();
  });
  el.filterDiscountOnly.addEventListener('change', () => {
    state.discountOnly = el.filterDiscountOnly.checked;
    renderCompareView();
  });
  el.filterOfficialOnly.addEventListener('change', () => {
    state.officialOnly = el.filterOfficialOnly.checked;
    renderCompareView();
  });

  function resetFilters() {
    state.search = '';
    state.category = 'all';
    state.tier = 'all';
    state.shop = 'all';
    state.sort = 'popular';
    state.maxPrice = 20000;
    state.inStockOnly = true;
    state.multiOnly = false;
    state.discountOnly = false;
    state.officialOnly = false;
    el.search.value = '';
    el.clearSearch.hidden = true;
    el.filterTier.value = 'all';
    el.filterShop.value = 'all';
    el.filterSort.value = 'popular';
    el.filterMaxPrice.value = '20000';
    el.maxPriceLabel.textContent = 'Sve';
    el.filterInStockOnly.checked = true;
    el.filterMultiOnly.checked = false;
    el.filterDiscountOnly.checked = false;
    el.filterOfficialOnly.checked = false;
    renderCategoryBar();
    renderCompareView();
  }
  el.resetFiltersBtn.addEventListener('click', resetFilters);
  el.emptyResetBtn.addEventListener('click', resetFilters);

  // Meta Tier filter pills
  el.metaTierFilter.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-tier]');
    if (!btn) return;
    state.metaFilterTier = btn.dataset.tier;
    el.metaTierFilter.querySelectorAll('.tier-pill').forEach((b) => b.classList.toggle('active', b === btn));
    renderMetaView();
  });

  // All Offers Table filters & sorting
  el.tableCatFilter.addEventListener('change', () => {
    state.tableCat = el.tableCatFilter.value;
    renderAllOffersTable();
  });
  el.tableShopFilter.addEventListener('change', () => {
    state.tableShop = el.tableShopFilter.value;
    renderAllOffersTable();
  });
  el.tableInStockOnly.addEventListener('change', () => {
    state.tableInStockOnly = el.tableInStockOnly.checked;
    renderAllOffersTable();
  });
  el.tableBestOnly.addEventListener('change', () => {
    state.tableBestOnly = el.tableBestOnly.checked;
    renderAllOffersTable();
  });
  el.offersTableHeaders.forEach((th) => {
    th.addEventListener('click', () => {
      const col = th.dataset.sort;
      if (state.tableSortCol === col) {
        state.tableSortDir = state.tableSortDir === 'asc' ? 'desc' : 'asc';
      } else {
        state.tableSortCol = col;
        state.tableSortDir = 'asc';
      }
      renderAllOffersTable();
    });
  });

  // Global delegated click handling (modals, wishlist/owned toggles, shop jump, meta scroll)
  document.addEventListener('click', (e) => {
    const wishBtn = e.target.closest('[data-toggle-wish]');
    if (wishBtn) {
      e.stopPropagation();
      const k = wishBtn.dataset.toggleWish;
      if (state.wishlist.has(k)) state.wishlist.delete(k);
      else state.wishlist.add(k);
      saveSet(STORAGE_KEYS.wish, state.wishlist);
      renderAllActive();
      return;
    }

    const ownedBtn = e.target.closest('[data-toggle-owned]');
    if (ownedBtn) {
      e.stopPropagation();
      const k = ownedBtn.dataset.toggleOwned;
      if (state.owned.has(k)) state.owned.delete(k);
      else state.owned.add(k);
      saveSet(STORAGE_KEYS.owned, state.owned);
      renderAllActive();
      return;
    }

    const modalWish = e.target.closest('[data-modal-wish]');
    if (modalWish) {
      const k = modalWish.dataset.modalWish;
      if (state.wishlist.has(k)) state.wishlist.delete(k);
      else state.wishlist.add(k);
      saveSet(STORAGE_KEYS.wish, state.wishlist);
      openProductModal(k);
      renderAllActive();
      return;
    }

    const modalOwned = e.target.closest('[data-modal-owned]');
    if (modalOwned) {
      const k = modalOwned.dataset.modalOwned;
      if (state.owned.has(k)) state.owned.delete(k);
      else state.owned.add(k);
      saveSet(STORAGE_KEYS.owned, state.owned);
      openProductModal(k);
      renderAllActive();
      return;
    }

    const jumpMeta = e.target.closest('[data-jump-meta]');
    if (jumpMeta) {
      const mid = jumpMeta.dataset.jumpMeta;
      el.modal.close();
      state.metaFilterTier = 'all';
      el.metaTierFilter.querySelectorAll('.tier-pill').forEach((b) => b.classList.toggle('active', b.dataset.tier === 'all'));
      switchView('meta');
      requestAnimationFrame(() => {
        document.getElementById(`meta-card-${mid}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      });
      return;
    }

    const scrollMeta = e.target.closest('[data-scroll-meta]');
    if (scrollMeta) {
      const mid = scrollMeta.dataset.scrollMeta;
      document.getElementById(`meta-card-${mid}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }

    const filterShopBtn = e.target.closest('[data-filter-by-shop]');
    if (filterShopBtn) {
      const sh = filterShopBtn.dataset.filterByShop;
      state.shop = sh;
      el.filterShop.value = sh;
      switchView('compare');
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }

    const openBtn = e.target.closest('[data-open-modal]');
    if (openBtn) {
      openProductModal(openBtn.dataset.openModal);
    }
  });

  // --- Boot ---
  initTheme();
  initStaticKPIs();
  renderAllActive();
})();
