(() => {
  const root = document.querySelector('[data-music]');
  if (!root) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const player = root.querySelector('[data-qq-frame]');
  const dock = root.querySelector('.music-qq-player');
  const qqButtons = [...root.querySelectorAll('[data-qq-song]')];
  let selectedSong;
  let playerTimeout;
  if (player && dock) {
    qqButtons.forEach(button => {
      if (!/^\d+$/.test(button.dataset.qqSong)) return;
      button.hidden = false;
      button.parentElement.querySelector('[data-qq-fallback]').hidden = true;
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
    dock.querySelector('[data-qq-close]').addEventListener('click', () => {
      clearTimeout(playerTimeout);
      player.replaceChildren();
      dock.hidden = true;
      document.documentElement.classList.remove('music-qq-visible');
      qqButtons.forEach(item => item.setAttribute('aria-pressed', 'false'));
      selectedSong?.focus({ preventScroll: true });
      selectedSong = null;
    });
  }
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
  root.querySelector('a[href="#music-singles"]')?.addEventListener('click', event => {
    event.preventDefault();
    root.querySelector('#music-singles').scrollIntoView({ behavior: reduced.matches ? 'instant' : 'smooth', block: 'start' });
    history.replaceState(null, '', '#music-singles');
  });
  const records = [...root.querySelectorAll('[data-music-record]')];
  const setRecord = (record, open) => {
    record.classList.toggle('is-open', open);
    const trigger = record.querySelector('[data-music-cover]');
    const panel = record.querySelector('.music-record-panel');
    trigger.setAttribute('aria-expanded', String(open));
    trigger.querySelector('[data-record-hint]').textContent = open ? '收起唱片' : '抽出唱片';
    panel.setAttribute('aria-hidden', String(!open));
    panel.inert = !open;
  };
  records.forEach(record => {
    const trigger = record.querySelector('[data-music-cover]');
    trigger.setAttribute('role', 'button');
    trigger.removeAttribute('target');
    trigger.addEventListener('click', event => {
      event.preventDefault();
      const open = !record.classList.contains('is-open');
      records.forEach(other => setRecord(other, other === record && open));
    });
    trigger.addEventListener('keydown', event => {
      if (event.key === ' ') { event.preventDefault(); trigger.click(); }
    });
    record.addEventListener('keydown', event => {
      if (event.key !== 'Escape' || !record.classList.contains('is-open')) return;
      event.preventDefault();
      setRecord(record, false);
      trigger.focus({ preventScroll: true });
    });
  });
  document.addEventListener('pointerdown', event => {
    records.forEach(record => { if (!record.contains(event.target)) setRecord(record, false); });
  });
  const albums = [...root.querySelectorAll('[data-album]')];
  const allAlbums = root.querySelector('[data-albums-all]');
  const updateAlbumControl = () => {
    if (!allAlbums) return;
    allAlbums.textContent = albums.every(album => !album.classList.contains('is-folded')) ? '全部收起' : '全部展开';
  };
  const setAlbum = (album, open) => {
    const toggle = album.querySelector('[data-album-toggle]');
    const panel = album.querySelector('.music-album-panel');
    if (!open && panel.contains(document.activeElement)) toggle.focus({ preventScroll: true });
    album.classList.toggle('is-folded', !open);
    toggle.setAttribute('aria-expanded', String(open));
    panel.setAttribute('aria-hidden', String(!open));
    panel.inert = !open;
    if (!open) album.querySelectorAll('[data-music-record]').forEach(record => setRecord(record, false));
    updateAlbumControl();
  };
  albums.forEach((album, index) => {
    const toggle = album.querySelector('[data-album-toggle]');
    toggle.disabled = false;
    setAlbum(album, index === 0);
    toggle.addEventListener('click', () => setAlbum(album, album.classList.contains('is-folded')));
  });
  if (allAlbums && albums.length) {
    allAlbums.hidden = false;
    allAlbums.addEventListener('click', () => {
      const open = albums.some(album => album.classList.contains('is-folded'));
      albums.forEach(album => setAlbum(album, open));
    });
  }
})();
