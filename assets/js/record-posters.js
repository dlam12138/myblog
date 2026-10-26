(() => {
  const posters = [...document.querySelectorAll('[data-record-poster]')];
  if (!posters.length || !('HTMLDialogElement' in window)) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const fine = matchMedia('(hover: hover) and (pointer: fine)');
  const dialog = document.createElement('dialog');
  dialog.className = 'record-poster-dialog';
  dialog.setAttribute('aria-labelledby', 'record-poster-title');
  dialog.innerHTML = '<button type="button" class="record-poster-close" aria-label="关闭海报"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="m6 6 12 12M6 18 18 6"/></svg></button><figure class="record-poster-view"><img class="record-poster-large" alt=""><figcaption id="record-poster-title"></figcaption><p class="record-poster-error" role="status" hidden>这张海报暂时无法加载，请关闭后重试。</p></figure>';
  document.body.append(dialog);
  const image = dialog.querySelector('img');
  const title = dialog.querySelector('figcaption');
  const error = dialog.querySelector('.record-poster-error');
  const closeButton = dialog.querySelector('button');
  let closeTimer = 0;
  let pointerFrame = 0;
  let origin = null;
  let backdropPress = false;
  const reset = poster => {
    poster.classList.remove('is-hovered');
    poster.style.removeProperty('--poster-x');
    poster.style.removeProperty('--poster-y');
  };
  const close = () => {
    if (!dialog.open || closeTimer) return;
    if (reduced.matches) { dialog.close(); return; }
    dialog.classList.add('is-closing');
    closeTimer = setTimeout(() => dialog.close(), 180);
  };
  dialog.addEventListener('close', () => {
    clearTimeout(closeTimer);
    closeTimer = 0;
    document.documentElement.classList.remove('record-poster-open');
    dialog.classList.remove('is-closing');
    image.removeAttribute('src');
    if (origin?.isConnected) origin.focus({preventScroll: true});
  });
  dialog.addEventListener('cancel', event => { event.preventDefault(); close(); });
  closeButton.addEventListener('click', close);
  dialog.addEventListener('pointerdown', event => { backdropPress = event.target === dialog; });
  dialog.addEventListener('click', event => {
    if (backdropPress && event.target === dialog) close();
    backdropPress = false;
  });
  image.addEventListener('error', () => { error.hidden = false; image.hidden = true; });
  posters.forEach(poster => {
    poster.addEventListener('pointermove', event => {
      if (!fine.matches || reduced.matches || event.pointerType !== 'mouse') return;
      const rect = poster.getBoundingClientRect();
      const x = Math.max(-1, Math.min(1, (event.clientX - rect.left) / rect.width * 2 - 1));
      const y = Math.max(-1, Math.min(1, (event.clientY - rect.top) / rect.height * 2 - 1));
      cancelAnimationFrame(pointerFrame);
      pointerFrame = requestAnimationFrame(() => {
        poster.classList.add('is-hovered');
        poster.style.setProperty('--poster-x', `${(-y * 4).toFixed(2)}deg`);
        poster.style.setProperty('--poster-y', `${(x * 4).toFixed(2)}deg`);
      });
    });
    poster.addEventListener('pointerleave', () => { cancelAnimationFrame(pointerFrame); reset(poster); });
    poster.addEventListener('blur', () => reset(poster));
    poster.addEventListener('click', event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      cancelAnimationFrame(pointerFrame);
      reset(poster);
      origin = poster;
      title.textContent = poster.dataset.posterTitle;
      image.alt = `《${poster.dataset.posterTitle}》海报`;
      image.hidden = false;
      error.hidden = true;
      image.src = poster.href;
      dialog.showModal();
      document.documentElement.classList.add('record-poster-open');
      closeButton.focus({preventScroll: true});
    });
  });
  const resetMotion = () => { cancelAnimationFrame(pointerFrame); posters.forEach(reset); };
  reduced.addEventListener('change', resetMotion);
  fine.addEventListener('change', resetMotion);
})();
