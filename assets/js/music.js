(() => {
  const root = document.querySelector('[data-music]');
  if (!root) return;
  document.documentElement.classList.add('music-js');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const player = root.querySelector('[data-qq-frame]');
  const dock = root.querySelector('.music-qq-player');
  const qqButtons = [...root.querySelectorAll('[data-qq-song]')];
  const spines = [...root.querySelectorAll('[data-album-open]')];
  const panels = [...root.querySelectorAll('[data-album-panel]')];
  const panelById = new Map(panels.map(panel => [panel.dataset.albumId, panel]));
  const spineById = new Map(spines.map(spine => [spine.dataset.albumOpen, spine]));
  const panelAnimations = new WeakMap();
  let selectedSong;
  let playerTimeout;
  let openAlbumId;
  let pendingHashFocus;
  let scrollFrame;

  const isVisible = element => Boolean(element && element.isConnected && !element.closest('[inert]') && element.getClientRects().length);
  const scrollMode = () => reduced.matches ? 'auto' : 'smooth';
  const reveal = element => {
    if (!isVisible(element)) return;
    const rect = element.getBoundingClientRect();
    const vertical = rect.top < 8 || rect.bottom > window.innerHeight - 8;
    const scroller = element.closest?.('.music-shelf-scroller');
    let horizontal = false;
    if (scroller) {
      const bounds = scroller.getBoundingClientRect();
      horizontal = rect.left < bounds.left || rect.right > bounds.right;
    }
    if (!vertical && !horizontal) return;
    element.scrollIntoView({
      behavior: scrollMode(),
      block: vertical ? 'center' : 'nearest',
      inline: 'nearest'
    });
  };
  const positionPanel = (panel, panelTop, instant) => {
    const vh = window.innerHeight;
    const fullyInView = element => {
      if (!element || !element.getClientRects().length) return true;
      const rect = element.getBoundingClientRect();
      return rect.top >= 0 && rect.bottom <= vh;
    };
    const disc = panel.querySelector('.music-disc');
    const discVisible = Boolean(disc && disc.getClientRects().length);
    const subject = discVisible ? disc : panel.querySelector('.music-booklet');
    const subjectRect = subject && subject.getClientRects().length ? subject.getBoundingClientRect() : null;
    const subjectExposed = !subjectRect || (subjectRect.top >= 0 && subjectRect.top <= vh - 100);
    if (fullyInView(panel.querySelector('[data-album-heading]')) && fullyInView(panel.querySelector('.music-view-toggle')) && subjectExposed) return;
    const panelRect = panel.getBoundingClientRect();
    const offset = subjectRect ? subjectRect.top - panelRect.top : 0;
    // Keep the shelf above, but cap the landing so the disc/booklet gets space.
    const target = Math.max(64, Math.min(vh * .28, 220, vh - offset - 135));
    window.scrollTo({ top: Math.max(0, panelTop - target), behavior: instant ? 'auto' : scrollMode() });
  };
  const playerReturnTarget = () => {
    const album = selectedSong?.closest?.('[data-album-panel]');
    const albumSpine = album ? spineById.get(album.dataset.albumId) : null;
    const albumUnavailable = album && (album.inert || !album.classList.contains('is-open'));
    if (!albumUnavailable && isVisible(selectedSong)) return selectedSong;
    if (isVisible(albumSpine)) return albumSpine;
    const activeFilter = root.querySelector('.music-filters button[aria-pressed="true"]');
    if (isVisible(activeFilter)) return activeFilter;
    const openSpine = openAlbumId ? spineById.get(openAlbumId) : null;
    if (isVisible(openSpine)) return openSpine;
    return spines.find(isVisible) || root.querySelector('.music-filters button:not([hidden])') || root.querySelector('a[href="#music-singles"]');
  };
  const closePlayer = ({ focus = true } = {}) => {
    if (!dock || !player) return;
    const wasOpen = !dock.hidden;
    const target = wasOpen ? playerReturnTarget() : null;
    clearTimeout(playerTimeout);
    player.replaceChildren();
    dock.hidden = true;
    document.documentElement.classList.remove('music-qq-visible');
    qqButtons.forEach(button => button.setAttribute('aria-pressed', 'false'));
    selectedSong = undefined;
    if (target && focus) {
      target.focus({ preventScroll: true });
      reveal(target);
    }
  };

  if (player && dock) {
    qqButtons.forEach(button => {
      if (!/^\d+$/.test(button.dataset.qqSong)) return;
      button.hidden = false;
      const fallback = button.parentElement.querySelector('[data-qq-fallback]');
      if (fallback) fallback.hidden = true;
      button.addEventListener('click', () => {
        if (selectedSong === button && !dock.hidden) { dock.querySelector('iframe')?.focus(); return; }
        clearTimeout(playerTimeout);
        selectedSong = button;
        qqButtons.forEach(item => item.setAttribute('aria-pressed', String(item === button)));
        dock.querySelector('[data-qq-current]').textContent = button.dataset.title;
        const external = dock.querySelector('[data-qq-external]');
        external.href = `https://i.y.qq.com/v8/playsong.html?songid=${button.dataset.qqSong}`;
        const status = dock.querySelector('[data-qq-status]');
        status.textContent = '正在打开播放器；也可直接前往 QQ 音乐。';
        const frame = document.createElement('iframe');
        frame.title = `${button.dataset.title} · QQ 音乐官方播放器`;
        frame.allow = 'autoplay';
        frame.referrerPolicy = 'strict-origin-when-cross-origin';
        frame.src = `https://i.y.qq.com/n2/m/outchain/player/index.html?songid=${button.dataset.qqSong}&songtype=0`;
        frame.addEventListener('load', () => {
          if (selectedSong !== button) return;
          clearTimeout(playerTimeout);
          status.textContent = '请点击播放器内的播放键；无法播放时请前往 QQ 音乐。';
        });
        player.replaceChildren(frame);
        dock.hidden = false;
        document.documentElement.classList.add('music-qq-visible');
        if (!reduced.matches) dock.animate([{ opacity: 0, transform: 'translateY(16px)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: 'ease-out' });
        playerTimeout = setTimeout(() => {
          if (selectedSong === button) status.textContent = '播放器加载较慢，可以直接前往 QQ 音乐收听。';
        }, 12000);
      });
    });
    dock.querySelector('[data-qq-close]').addEventListener('click', () => closePlayer());
  }

  const setView = (panel, view) => {
    const next = view === 'tracks' ? 'tracks' : 'full';
    panel.dataset.view = next;
    panel.querySelectorAll('[data-album-view]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.albumView === next));
    });
  };
  const updateHash = id => {
    try {
      history.replaceState(null, '', id ? `#album-panel-${id}` : `${location.pathname}${location.search}`);
    } catch {}
  };
  const cancelPanelAnimation = panel => {
    const animation = panelAnimations.get(panel);
    if (!animation) return;
    animation.onfinish = null;
    animation.cancel();
    panelAnimations.delete(panel);
  };
  const settlePanel = panel => {
    if (!panel) return;
    cancelPanelAnimation(panel);
    panel.classList.remove('is-open', 'is-closing');
    panel.inert = true;
  };
  const openAlbum = (id, { focusPanel = false, instant = false } = {}) => {
    const panel = panelById.get(id);
    const spine = spineById.get(id);
    if (!panel || !spine) return;
    const wasClosing = panel.classList.contains('is-closing');
    let entryFrom;
    if (wasClosing && !reduced.matches) {
      const style = getComputedStyle(panel);
      entryFrom = { opacity: style.opacity, transform: style.transform };
    }
    // Finish any previous exit before opening another album.
    panels.forEach(other => { if (other !== panel) settlePanel(other); });
    cancelPanelAnimation(panel);
    if (openAlbumId && openAlbumId !== id) spineById.get(openAlbumId)?.setAttribute('aria-expanded', 'false');
    openAlbumId = id;
    panel.classList.remove('is-closing');
    panel.classList.add('is-open');
    panel.inert = false;
    spine.setAttribute('aria-expanded', 'true');
    setView(panel, panel.dataset.view);
    updateHash(id);
    const panelTop = window.scrollY + panel.getBoundingClientRect().top;
    if (!reduced.matches) {
      const animation = panel.animate([
        entryFrom || { opacity: 0, transform: 'translateY(6px)' },
        { opacity: 1, transform: 'none' }
      ], { duration: 220, easing: 'cubic-bezier(.2, .65, .3, 1)' });
      panelAnimations.set(panel, animation);
      animation.onfinish = () => {
        if (panelAnimations.get(panel) !== animation) return;
        panelAnimations.delete(panel);
      };
    }
    if (scrollFrame) cancelAnimationFrame(scrollFrame);
    scrollFrame = requestAnimationFrame(() => {
      scrollFrame = undefined;
      if (openAlbumId !== id) return;
      positionPanel(panel, panelTop, instant);
    });
    if (focusPanel) {
      const heading = panel.querySelector('[data-album-heading]');
      if (heading) heading.focus({ preventScroll: true });
    }
  };
  const closeAlbum = ({ restoreFocus = true, clearHash = true, animate = true } = {}) => {
    if (scrollFrame) {
      cancelAnimationFrame(scrollFrame);
      scrollFrame = undefined;
    }
    if (!openAlbumId) {
      // A quick jump can arrive while a previous close is still fading.
      if (!animate) panels.forEach(settlePanel);
      return;
    }
    const panel = panelById.get(openAlbumId);
    const spine = spineById.get(openAlbumId);
    openAlbumId = undefined;
    spine?.setAttribute('aria-expanded', 'false');
    if (panel) {
      panel.inert = true;
      if (animate && !reduced.matches) {
        const style = getComputedStyle(panel);
        const from = { opacity: style.opacity, transform: style.transform };
        cancelPanelAnimation(panel);
        panel.classList.remove('is-open');
        panel.classList.add('is-closing');
        const animation = panel.animate([
          from,
          { opacity: 0, transform: 'translateY(-4px)' }
        ], { duration: 160, easing: 'ease-in', fill: 'forwards' });
        panelAnimations.set(panel, animation);
        animation.onfinish = () => {
          if (panelAnimations.get(panel) !== animation) return;
          panel.classList.remove('is-closing');
          animation.cancel();
          panelAnimations.delete(panel);
        };
      } else {
        settlePanel(panel);
      }
    }
    if (clearHash) updateHash(null);
    if (restoreFocus && spine) {
      // Stop a scroll toward the panel before revealing the spine.
      window.scrollTo({ top: window.scrollY, behavior: 'instant' });
      spine.focus({ preventScroll: true });
      reveal(spine);
    }
  };

  spines.forEach(spine => {
    spine.setAttribute('aria-expanded', 'false');
    spine.addEventListener('keydown', event => {
      if (event.key !== ' ' || event.defaultPrevented) return;
      event.preventDefault();
      spine.click();
    });
  });
  panels.forEach(panel => {
    panel.inert = true;
    setView(panel, panel.dataset.view);
    panel.querySelectorAll('[data-album-view]').forEach(button => {
      button.addEventListener('click', () => setView(panel, button.dataset.albumView));
    });
  });
  // PaperMod's footer listens on every in-page anchor and would fight the shelf
  // scrolling/hash behavior, so album anchors are handled in the capture phase.
  root.addEventListener('click', event => {
    const spine = event.target.closest?.('[data-album-open]');
    const close = event.target.closest?.('[data-album-close]');
    const singles = event.target.closest?.('.music-header-foot a[href="#music-singles"]');
    if (!spine && !close && !singles) return;
    event.stopPropagation();
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    if (singles) {
      closeAlbum({ restoreFocus: false, clearHash: false, animate: false });
      root.querySelector('#music-singles')?.scrollIntoView({ behavior: scrollMode(), block: 'start' });
      try { history.replaceState(null, '', '#music-singles'); } catch {}
      return;
    }
    if (spine) {
      const id = spine.dataset.albumOpen;
      if (openAlbumId === id) closeAlbum({ restoreFocus: true });
      else openAlbum(id, { focusPanel: event.detail === 0 });
      return;
    }
    closeAlbum({ restoreFocus: true });
  }, true);
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || event.defaultPrevented || !openAlbumId) return;
    const active = document.activeElement;
    if (active && active !== document.body && !active.closest?.('.music-shelf, .music-album-panels')) return;
    event.preventDefault();
    closeAlbum({ restoreFocus: true });
  });
  const albumIdFromHash = () => {
    const match = location.hash.match(/^#album-panel-(.+)$/);
    if (!match) return null;
    try { return decodeURIComponent(match[1]); } catch { return match[1]; }
  };
  const initialAlbum = albumIdFromHash();
  if (initialAlbum && panelById.has(initialAlbum)) openAlbum(initialAlbum, { instant: true });
  // Edge clears focus to <body> during fragment navigation, before hashchange.
  // Record that exit while the old panel and the new hash are still observable.
  document.addEventListener('focusout', event => {
    if (!openAlbumId) return;
    const panel = panelById.get(openAlbumId);
    if (!panel || !panel.contains(event.target)) return;
    if (event.relatedTarget) return;
    const active = document.activeElement;
    if (active && active !== document.body) return;
    if (albumIdFromHash() === openAlbumId) return;
    pendingHashFocus = { albumId: openAlbumId, hash: location.hash };
  }, true);
  window.addEventListener('hashchange', () => {
    const id = albumIdFromHash();
    const focusExit = pendingHashFocus;
    pendingHashFocus = undefined;
    const active = document.activeElement;
    const focusLost = !active || active === document.body;
    if (id && panelById.has(id)) {
      if (openAlbumId === id) return;
      const oldId = openAlbumId;
      const oldPanel = oldId ? panelById.get(oldId) : null;
      const focusInOldPanel = (oldPanel?.contains(active) ?? false)
        || Boolean(focusLost && oldId && focusExit?.albumId === oldId && focusExit.hash === location.hash);
      openAlbum(id);
      if (focusInOldPanel) panelById.get(id)?.querySelector('[data-album-heading]')?.focus({ preventScroll: true });
    } else {
      const oldId = openAlbumId;
      const panel = panelById.get(oldId);
      const spine = spineById.get(oldId);
      const focusInPanel = (panel?.contains(active) ?? false)
        || Boolean(focusLost && oldId && focusExit?.albumId === oldId && focusExit.hash === location.hash);
      closeAlbum({ restoreFocus: false, clearHash: false, animate: false });
      if (focusInPanel && spine) {
        spine.focus({ preventScroll: true });
        reveal(spine);
      }
    }
  });

  const controls = root.querySelector('.music-filters');
  const playlists = [...root.querySelectorAll('[data-music-playlist]')];
  const list = root.querySelector('[data-music-playlists]');
  let transition;
  if (controls && list) {
    controls.hidden = false;
    controls.addEventListener('click', event => {
      const button = event.target.closest('[data-music-filter]');
      if (!button || button.getAttribute('aria-pressed') === 'true') return;
      const previousHeight = list.getBoundingClientRect().height;
      transition?.cancel();
      controls.querySelectorAll('button').forEach(item => item.setAttribute('aria-pressed', String(item === button)));
      playlists.forEach(group => { group.hidden = button.dataset.musicFilter !== 'all' && group.dataset.musicPlaylist !== button.dataset.musicFilter; });
      if (!reduced.matches) transition = list.animate([
        { height: `${previousHeight}px`, opacity: .35, transform: 'translateY(6px)', overflow: 'clip' },
        { height: `${list.getBoundingClientRect().height}px`, opacity: 1, transform: 'translateY(0)', overflow: 'clip' }
      ], { duration: 320, easing: 'cubic-bezier(.2,.65,.3,1)' });
    });
  }
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      if (!reduced.matches) entry.target.animate([{ opacity: 0, transform: 'translateY(14px)' }, { opacity: 1, transform: 'translateY(0)' }], { duration: 550, easing: 'cubic-bezier(.2,.65,.3,1)' });
      observer.unobserve(entry.target);
    }), { threshold: .06 });
    root.querySelectorAll('[data-music-reveal]').forEach(item => observer.observe(item));
  }
})();
