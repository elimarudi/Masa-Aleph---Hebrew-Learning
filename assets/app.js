/* Friday Night Torah: page helpers + full-screen slideshow presenter. No dependencies. */
(() => {
  'use strict';

  const decksEl = document.getElementById('decks');
  const decks = decksEl ? JSON.parse(decksEl.textContent) : {};
  const pad = (n) => String(n).padStart(3, '0');
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
  };
  const progressKey = (slug) => `fnt:slide:${slug}`;

  const icon = {
    prev: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    next: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    close: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>',
    grid: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
    fsOn: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    fsOff: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    restart: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4h4" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  };

  /* ---------------------------------------------------------------- page toast */
  let pageToastEl, pageToastTimer;
  function pageToast(msg) {
    if (!pageToastEl) {
      pageToastEl = document.createElement('div');
      pageToastEl.className = 'toast';
      pageToastEl.setAttribute('role', 'status');
      document.body.appendChild(pageToastEl);
    }
    pageToastEl.textContent = msg;
    pageToastEl.classList.add('is-on');
    clearTimeout(pageToastTimer);
    pageToastTimer = setTimeout(() => pageToastEl.classList.remove('is-on'), 2400);
  }

  /* ---------------------------------------------------------------- "This Shabbat" labels */
  document.querySelectorAll('[data-shabbat]').forEach((el) => {
    const label = el.querySelector('.eyebrow-when');
    const d = new Date(`${el.dataset.shabbat}T12:00:00`);
    if (!label || isNaN(d)) return;
    const today = new Date();
    today.setHours(12, 0, 0, 0);
    const days = Math.round((d - today) / 86400000);
    if (days === 1) label.textContent = 'Tonight';
    else if (days >= 0 && days <= 6) label.textContent = 'This Shabbat';
    else if (days < 0 && days >= -6) label.textContent = 'Last Shabbat';
  });

  /* ---------------------------------------------------------------- presenter */
  const presenter = (() => {
    let el, stage, layers, nEl, totalEl, progressEl, gridEl, gridList, blackEl, toastEl, endEl, fsBtn;
    let deck = null, slug = null, n = 1, front = 0, token = 0;
    let idleTimer, toastTimer, typed = '', typedTimer, wakeLock = null, pushed = false, lastFocus = null;
    const cache = new Map();

    const fsElement = () => document.fullscreenElement || document.webkitFullscreenElement;
    const canFullscreen = () => !!(document.fullscreenEnabled || document.webkitFullscreenEnabled);

    function build() {
      el = document.createElement('div');
      el.className = 'presenter';
      el.hidden = true;
      el.tabIndex = -1;
      el.setAttribute('role', 'dialog');
      el.setAttribute('aria-modal', 'true');
      el.setAttribute('aria-label', 'Slideshow');
      el.innerHTML = `
        <div class="pr-stage"><img class="pr-layer" alt="" draggable="false"><img class="pr-layer" alt="" draggable="false"></div>
        <div class="pr-top">
          <div class="pr-title"><span class="pr-name"></span><span class="pr-story"></span></div>
          <button class="pr-btn" type="button" data-act="close" aria-label="Close (Esc)" title="Close (Esc)">${icon.close}</button>
        </div>
        <div class="pr-rotate">Turn your phone sideways for bigger pictures</div>
        <div class="pr-bottom">
          <button class="pr-btn pr-btn--lg" type="button" data-act="prev" aria-label="Previous slide" title="Previous (←)">${icon.prev}</button>
          <span class="pr-count"><b class="pr-n">1</b> / <span class="pr-total"></span></span>
          <button class="pr-btn pr-btn--lg" type="button" data-act="next" aria-label="Next slide" title="Next (→ or Space)">${icon.next}</button>
          <span class="pr-spacer"></span>
          <button class="pr-btn" type="button" data-act="grid" aria-label="All slides (G)" title="All slides (G)">${icon.grid}</button>
          <button class="pr-btn" type="button" data-act="fs" aria-label="Full screen (F)" title="Full screen (F)">${icon.fsOn}</button>
        </div>
        <div class="pr-progress" aria-hidden="true"><i></i></div>
        <div class="pr-end" hidden>
          <p class="pr-end-he" lang="he" dir="rtl">שַׁבָּת שָׁלוֹם</p>
          <p class="pr-end-title">Shabbat Shalom!</p>
          <p class="pr-end-sub"></p>
          <div class="pr-end-actions">
            <button class="btn btn-gold" type="button" data-act="restart">${icon.restart}<span>Start over</span></button>
            <button class="btn btn-ghost" type="button" data-act="grid">${icon.grid}<span>All slides</span></button>
            <button class="btn btn-ghost" type="button" data-act="close">${icon.close}<span>Close</span></button>
          </div>
        </div>
        <div class="pr-grid" hidden>
          <div class="pr-grid-head"><h2>All slides</h2><button class="pr-pill" type="button" data-act="grid">${icon.close}<span>Close</span></button></div>
          <ol class="pr-grid-list"></ol>
        </div>
        <div class="pr-black" hidden></div>
        <div class="pr-toast" role="status" aria-live="polite"></div>`;
      document.body.appendChild(el);

      stage = el.querySelector('.pr-stage');
      layers = [...el.querySelectorAll('.pr-layer')];
      nEl = el.querySelector('.pr-n');
      totalEl = el.querySelector('.pr-total');
      progressEl = el.querySelector('.pr-progress');
      gridEl = el.querySelector('.pr-grid');
      gridList = el.querySelector('.pr-grid-list');
      blackEl = el.querySelector('.pr-black');
      toastEl = el.querySelector('.pr-toast');
      endEl = el.querySelector('.pr-end');
      fsBtn = el.querySelector('[data-act="fs"]');
      if (!canFullscreen()) fsBtn.hidden = true;

      el.addEventListener('click', (ev) => {
        const btn = ev.target.closest('[data-act], [data-go]');
        if (!btn) return;
        ev.stopPropagation();
        if (btn.dataset.go) { showGrid(false); go(+btn.dataset.go); el.focus({ preventScroll: true }); return; }
        const act = btn.dataset.act;
        if (act === 'next') next();
        else if (act === 'prev') prev();
        else if (act === 'close') close();
        else if (act === 'grid') showGrid(gridEl.hidden);
        else if (act === 'fs') toggleFullscreen();
        else if (act === 'restart') go(1);
        if (act !== 'close') el.focus({ preventScroll: true });
        poke();
      });
      blackEl.addEventListener('click', () => setBlack(false));

      // Tap / click / swipe on the slide itself.
      let down = null;
      stage.addEventListener('pointerdown', (ev) => {
        if (ev.button !== 0) return;
        down = { x: ev.clientX, y: ev.clientY, type: ev.pointerType };
      });
      stage.addEventListener('pointerup', (ev) => {
        if (!down) return;
        const d = down;
        down = null;
        const dx = ev.clientX - d.x;
        const dy = ev.clientY - d.y;
        if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy) * 1.2) { (dx < 0 ? next : prev)(); return; }
        if (Math.abs(dx) > 12 || Math.abs(dy) > 12) return;
        const x = ev.clientX / window.innerWidth;
        if (d.type === 'mouse') { (x < 0.3 ? prev : next)(); poke(); return; }
        if (x < 0.3) prev();
        else if (x > 0.7) next();
        else if (el.classList.contains('is-idle')) poke();
        else { el.classList.add('is-idle'); clearTimeout(idleTimer); }
      });
      stage.addEventListener('pointercancel', () => { down = null; });

      el.addEventListener('pointermove', (ev) => { if (ev.pointerType === 'mouse') poke(); });
      document.addEventListener('keydown', onKey);
      document.addEventListener('fullscreenchange', syncFullscreen);
      document.addEventListener('webkitfullscreenchange', syncFullscreen);
      document.addEventListener('visibilitychange', () => {
        if (!el.hidden && document.visibilityState === 'visible') keepAwake();
      });
      window.addEventListener('popstate', () => {
        if (!el.hidden && !/^#slide=/.test(location.hash)) { pushed = false; close(true); }
      });
    }

    /* -------- images */
    const src = (i, kind = 'slides') => `${deck.base}${kind}/${pad(i)}.webp`;
    function load(i) {
      if (!cache.has(i)) {
        const im = new Image();
        im.decoding = 'async';
        im.src = src(i);
        cache.set(i, im);
      }
      return cache.get(i);
    }
    function preload(i) {
      [i + 1, i + 2, i + 3, i - 1].forEach((k) => { if (k >= 1 && k <= deck.count) load(k); });
      for (const k of cache.keys()) if (Math.abs(k - i) > 10) cache.delete(k);
    }
    function paint(i) {
      const my = ++token;
      const full = load(i);
      const ready = full.complete && full.naturalWidth > 0;
      const back = layers[1 - front];
      back.alt = (deck.alts && deck.alts[i - 1]) || `Slide ${i}`;
      // While the sharp slide downloads, the small thumbnail shows through as a placeholder.
      back.style.backgroundImage = ready ? '' : `url("${src(i, 'thumbs')}")`;
      back.src = full.src;
      const swap = () => {
        if (my !== token) return;
        back.classList.add('on');
        layers[front].classList.remove('on');
        front = 1 - front;
      };
      if (ready && back.decode) back.decode().then(swap, swap);
      else swap();
    }

    /* -------- navigation */
    function go(target) {
      if (!deck) return;
      n = Math.max(1, Math.min(deck.count + 1, target | 0 || 1));
      const atEnd = n > deck.count;
      const shown = Math.min(n, deck.count);
      endEl.hidden = !atEnd;
      if (!atEnd) paint(n);
      nEl.textContent = shown;
      progressEl.style.setProperty('--p', atEnd ? 1 : (shown - 1) / Math.max(1, deck.count - 1));
      store.set(progressKey(slug), String(shown));
      history.replaceState(history.state, '', `#slide=${shown}`);
      preload(shown);
      const cur = gridList.querySelector('[aria-current="true"]');
      if (cur) cur.removeAttribute('aria-current');
      const mine = gridList.querySelector(`[data-go="${shown}"]`);
      if (mine) mine.setAttribute('aria-current', 'true');
    }
    const next = () => { if (n <= deck.count) go(n + 1); };
    const prev = () => go(n > deck.count ? deck.count : n - 1);

    /* -------- grid, black screen, toast */
    function showGrid(on) {
      if (on && !gridList.childElementCount) {
        gridList.innerHTML = Array.from({ length: deck.count }, (_, k) => {
          const i = k + 1;
          return `<li><button type="button" data-go="${i}" aria-label="Slide ${i}"><img src="${src(i, 'thumbs')}" alt="" loading="lazy"><span>${i}</span></button></li>`;
        }).join('');
      }
      gridEl.hidden = !on;
      if (on) {
        const cur = gridList.querySelector(`[data-go="${Math.min(n, deck.count)}"]`);
        if (cur) {
          gridList.querySelectorAll('[aria-current]').forEach((b) => b.removeAttribute('aria-current'));
          cur.setAttribute('aria-current', 'true');
          cur.scrollIntoView({ block: 'center' });
          cur.focus({ preventScroll: true });
        }
        el.classList.remove('is-idle');
        clearTimeout(idleTimer);
      } else {
        el.focus({ preventScroll: true });
        poke();
      }
    }
    function setBlack(on) {
      blackEl.hidden = !on;
      if (!on) poke();
    }
    function toast(msg, ms = 1800) {
      toastEl.textContent = msg;
      toastEl.classList.add('is-on');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => toastEl.classList.remove('is-on'), ms);
    }
    function poke() {
      el.classList.remove('is-idle');
      clearTimeout(idleTimer);
      if (!gridEl.hidden) return;
      idleTimer = setTimeout(() => {
        let overControls = false;
        try { overControls = el.matches(':has(.pr-bottom:hover, .pr-top:hover)'); } catch { /* older browser */ }
        if (gridEl.hidden && !overControls) el.classList.add('is-idle');
      }, 2600);
    }

    /* -------- full screen + screen wake */
    function enterFullscreen() {
      const req = el.requestFullscreen || el.webkitRequestFullscreen;
      if (!req) return;
      try {
        const p = req.call(el, { navigationUI: 'hide' });
        if (p && p.then) {
          p.then(() => {
            try { screen.orientation && screen.orientation.lock && screen.orientation.lock('landscape').catch(() => {}); } catch { /* not supported */ }
          }).catch(() => {});
        }
      } catch { /* blocked */ }
    }
    function exitFullscreen() {
      const exit = document.exitFullscreen || document.webkitExitFullscreen;
      if (fsElement() && exit) { try { const p = exit.call(document); if (p && p.catch) p.catch(() => {}); } catch { /* ignore */ } }
    }
    function toggleFullscreen() { if (fsElement()) exitFullscreen(); else enterFullscreen(); }
    function syncFullscreen() {
      if (!fsBtn) return;
      const on = !!fsElement();
      fsBtn.innerHTML = on ? icon.fsOff : icon.fsOn;
      fsBtn.setAttribute('aria-label', on ? 'Exit full screen (F)' : 'Full screen (F)');
    }
    async function keepAwake() {
      try { if ('wakeLock' in navigator && !wakeLock) { wakeLock = await navigator.wakeLock.request('screen'); wakeLock.addEventListener('release', () => { wakeLock = null; }); } } catch { /* not allowed */ }
    }
    function letSleep() { try { if (wakeLock) wakeLock.release(); } catch { /* ignore */ } wakeLock = null; }

    /* -------- keyboard (also works with presentation clickers) */
    function onKey(ev) {
      if (!el || el.hidden || ev.altKey || ev.ctrlKey || ev.metaKey) return;
      const k = ev.key;
      if (!gridEl.hidden) {
        if (k === 'Escape' || k === 'g' || k === 'G') { ev.preventDefault(); showGrid(false); }
        return; // let Tab / Enter / arrows work normally inside the grid
      }
      if (/^[0-9]$/.test(k)) {
        typed = (typed + k).slice(0, 3);
        clearTimeout(typedTimer);
        typedTimer = setTimeout(() => { typed = ''; }, 2000);
        toast(`Go to slide ${typed}… (Enter)`, 2000);
        ev.preventDefault();
        return;
      }
      if (k === 'Enter' && typed) {
        go(parseInt(typed, 10));
        typed = '';
        toastEl.classList.remove('is-on');
        ev.preventDefault();
        return;
      }
      if (!blackEl.hidden && !['Escape', 'b', 'B', '.', 'w', 'W'].includes(k)) {
        setBlack(false);
      }
      switch (k) {
        case 'ArrowRight': case 'ArrowDown': case 'PageDown': case ' ': case 'Enter': case 'n': case 'N':
          next(); break;
        case 'ArrowLeft': case 'ArrowUp': case 'PageUp': case 'Backspace': case 'p': case 'P':
          prev(); break;
        case 'Home': go(1); break;
        case 'End': go(deck.count); break;
        case 'f': case 'F': toggleFullscreen(); break;
        case 'g': case 'G': showGrid(true); break;
        case 'b': case 'B': case '.': case 'w': case 'W': setBlack(blackEl.hidden); break;
        case 'Escape':
          if (!blackEl.hidden) setBlack(false);
          else if (fsElement()) exitFullscreen(); // first Esc leaves full screen, second closes
          else close();
          break;
        default: return;
      }
      ev.preventDefault();
      if (k !== 'b' && k !== 'B' && k !== '.') poke();
    }

    /* -------- open / close */
    function open(s, start = 1, fullscreen = false) {
      const d = decks[s];
      if (!d) return;
      if (!el) build();
      if (slug !== s) {
        slug = s;
        deck = d;
        cache.clear();
        gridList.innerHTML = '';
        layers.forEach((l) => { l.classList.remove('on'); l.removeAttribute('src'); l.style.backgroundImage = ''; });
        el.querySelector('.pr-name').textContent = `Parashat ${d.name}`;
        el.querySelector('.pr-story').textContent = d.title;
        el.querySelector('.pr-end-sub').textContent = `That's the end of Parashat ${d.name}.`;
        totalEl.textContent = d.count;
      }
      lastFocus = document.activeElement;
      el.hidden = false;
      if (fullscreen) enterFullscreen(); // must happen right inside the click
      document.documentElement.classList.add('is-presenting');
      [...document.body.children].forEach((c) => { if (c !== el) c.inert = true; });
      if (!/^#slide=/.test(location.hash)) { history.pushState({ presenting: true }, '', `#slide=${start}`); pushed = true; }
      el.focus({ preventScroll: true });
      setBlack(false);
      showGrid(false);
      go(start);
      keepAwake();
      poke();
      if (!fullscreen && canFullscreen() && !fsElement() && window.matchMedia('(pointer: fine)').matches) {
        toast('Press F for full screen', 2600);
      }
    }
    function close(fromHistory = false) {
      if (!el || el.hidden) return;
      exitFullscreen();
      el.hidden = true;
      gridEl.hidden = true;
      blackEl.hidden = true;
      clearTimeout(idleTimer);
      document.documentElement.classList.remove('is-presenting');
      [...document.body.children].forEach((c) => { c.inert = false; });
      letSleep();
      if (!fromHistory) {
        if (pushed) { pushed = false; history.back(); }
        else history.replaceState(null, '', location.pathname + location.search);
      }
      refreshResume();
      if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
    }

    return { open, close };
  })();

  /* ---------------------------------------------------------------- page wiring */
  document.addEventListener('click', (ev) => {
    const t = ev.target.closest('[data-present]');
    if (!t) return;
    ev.preventDefault();
    presenter.open(t.dataset.present, parseInt(t.dataset.slide || '1', 10), t.hasAttribute('data-fullscreen'));
  });

  function refreshResume() {
    document.querySelectorAll('[data-resume]').forEach((btn) => {
      const deck = decks[btn.dataset.resume];
      const saved = parseInt(store.get(progressKey(btn.dataset.resume)) || '0', 10);
      const show = deck && saved > 1 && saved < deck.count;
      btn.hidden = !show;
      if (show) btn.querySelector('[data-resume-n]').textContent = saved;
      btn.dataset.slide = saved;
    });
  }
  document.querySelectorAll('[data-resume]').forEach((btn) => {
    btn.addEventListener('click', () => presenter.open(btn.dataset.resume, parseInt(btn.dataset.slide, 10) || 1, true));
  });
  refreshResume();

  document.querySelectorAll('[data-share]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const deck = decks[btn.dataset.share] || {};
      const url = deck.url || location.href.split('#')[0];
      const title = `Parashat ${deck.name}: ${deck.title}`;
      if (navigator.share) {
        try { await navigator.share({ title, text: `This week's parasha story: ${deck.title}`, url }); } catch { /* cancelled */ }
        return;
      }
      try { await navigator.clipboard.writeText(url); pageToast('Link copied. Paste it anywhere to share.'); }
      catch { pageToast(url); }
    });
  });

  // Open straight into the slideshow from a link like  /vayechi/#slide=12
  const m = location.hash.match(/^#slide=(\d+)/);
  const slugs = Object.keys(decks);
  if (m && slugs.length === 1) presenter.open(slugs[0], parseInt(m[1], 10), false);
})();
