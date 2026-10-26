(() => {
  const root = document.querySelector('[data-photography]');
  if (!root) return;
  const sections = [...root.querySelectorAll('[data-exhibition]')];
  const links = [...root.querySelectorAll('[data-theme-link]')];
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const rail = root.querySelector('.timeline-nav');
  // Nearby beads respond together, like a small wave following the pointer.
  let pointerFrame = 0;
  let pointerY = null;
  const resetBeads = () => links.forEach(link => {
    link.style.removeProperty('--bead-scale');
  });
  rail?.addEventListener('pointermove', event => {
    if (event.pointerType === 'touch' || innerWidth <= 700 || reducedMotion.matches) return;
    pointerY = event.clientY;
    if (pointerFrame) return;
    pointerFrame = requestAnimationFrame(() => {
      pointerFrame = 0;
      if (pointerY === null) return;
      links.forEach(link => {
        const rect = link.getBoundingClientRect();
        const proximity = Math.max(0, 1 - Math.abs(pointerY - rect.top - rect.height / 2) / 100);
        const strength = proximity * proximity;
        link.style.setProperty('--bead-scale', String(1 + strength * 1.1));
      });
    });
  });
  rail?.addEventListener('pointerleave', () => { pointerY = null; resetBeads(); });
  reducedMotion.addEventListener('change', resetBeads);
  window.addEventListener('resize', resetBeads);
  let selection = null;
  let navigation = 0;
  const markCurrent = id => {
    links.forEach(link => {
      if (link.dataset.themeLink === id) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  };
  const setExpanded = (section, expanded) => {
    const button = section.querySelector('.exhibition-toggle');
    const panel = section.querySelector('.exhibition-panel');
    button.setAttribute('aria-expanded', String(expanded));
    panel.classList.toggle('is-collapsed', !expanded);
    panel.inert = !expanded;
  };
  sections.forEach(section => {
    const button = section.querySelector('.exhibition-toggle');
    setExpanded(section, false);
    button.disabled = false;
    button.addEventListener('click', () => {
      const expanded = button.getAttribute('aria-expanded') !== 'true';
      setExpanded(section, expanded);
      if (expanded) markCurrent(section.id);
    });
  });
  const goTo = async (section, focus = false) => {
    const token = ++navigation;
    selection = section.id;
    markCurrent(section.id);
    setExpanded(section, true);
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    if (token !== navigation) return;
    section.querySelector('.exhibition-header').scrollIntoView({ behavior: reducedMotion.matches ? 'instant' : 'smooth', block: 'start' });
    if (focus) section.querySelector('.exhibition-toggle').focus({ preventScroll: true });
    window.setTimeout(() => {
      if (token === navigation) {
        selection = null;
        syncTimeline();
      }
    }, reducedMotion.matches ? 0 : 1100);
  };
  links.forEach(link => link.addEventListener('click', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const section = document.getElementById(link.dataset.themeLink);
    if (!section) return;
    event.preventDefault();
    history.replaceState(null, '', link.getAttribute('href'));
    goTo(section, true);
  }));
  let scheduled = false;
  const syncTimeline = () => {
    scheduled = false;
    if (selection || !sections.length) return;
    const offset = innerWidth <= 700 ? 135 : 80;
    const atEnd = window.scrollY + innerHeight >= document.documentElement.scrollHeight - 4;
    const current = atEnd ? sections.at(-1) : [...sections].reverse().find(section => section.querySelector('.exhibition-header').getBoundingClientRect().top <= offset) || sections[0];
    markCurrent(current.id);
  };
  window.addEventListener('scroll', () => {
    if (!scheduled) {
      scheduled = true;
      requestAnimationFrame(syncTimeline);
    }
  }, { passive: true });
  window.addEventListener('resize', syncTimeline);
  const followHash = () => {
    let id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch { return; }
    const section = sections.find(item => item.id === id);
    if (section) goTo(section);
  };
  window.addEventListener('hashchange', followHash);
  // A fresh visit always starts folded, including URLs with a theme hash.
  syncTimeline();
})();
