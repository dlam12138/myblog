(() => {
  const root = document.querySelector('[data-records]');
  if (!root) return;
  const controls = root.querySelector('[data-records-controls]');
  if (!controls) return;
  const buttons = [...root.querySelectorAll('[data-record-type]')];
  const year = root.querySelector('[data-record-year]');
  const items = [...root.querySelectorAll('[data-record-item]')];
  const groups = [...root.querySelectorAll('[data-record-group]')];
  const months = [...root.querySelectorAll('[data-record-month]')];
  const folds = [...root.querySelectorAll('[data-record-fold]')];
  const index = root.querySelector('[data-record-index]');
  const ticks = [...index.querySelectorAll('[data-index-month]')];
  const hint = index.querySelector('.records-index-hint');
  const result = root.querySelector('[data-record-result]');
  const empty = root.querySelector('[data-record-no-match]');
  let type = 'all';
  let navigation = 0;
  let active = '';
  let scrollFrame = 0;
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const foldButton = section => section.querySelector('[data-record-fold]');
  const expand = (button, open) => {
    const panel = document.getElementById(button.getAttribute('aria-controls'));
    button.setAttribute('aria-expanded', String(open));
    panel.classList.toggle('is-folded', !open);
    panel.inert = !open;
  };
  folds.forEach(button => {
    expand(button, button.getAttribute('aria-expanded') === 'true');
    button.disabled = false;
    button.addEventListener('click', () => {
      navigation++;
      expand(button, button.getAttribute('aria-expanded') !== 'true');
    });
  });
  const mark = month => {
    if (active === month) return;
    active = month;
    ticks.forEach(tick => {
      if (tick.dataset.indexMonth === month) tick.setAttribute('aria-current', 'location');
      else tick.removeAttribute('aria-current');
    });
  };
  const syncPosition = () => {
    scrollFrame = 0;
    const visible = months.filter(month => !month.hidden && !month.closest('[data-record-group]').hidden &&
      foldButton(month.closest('[data-record-group]')).getAttribute('aria-expanded') === 'true');
    if (!visible.length) { mark(''); return; }
    const target = innerHeight * .3;
    const nearest = visible.reduce((best, month) =>
      Math.abs(month.getBoundingClientRect().top - target) < Math.abs(best.getBoundingClientRect().top - target) ? month : best);
    mark(nearest.dataset.recordMonth);
  };
  const goTo = async (section, month) => {
    const request = ++navigation;
    expand(foldButton(section.closest('[data-record-group]')), true);
    if (month) expand(foldButton(section), true);
    if (!reduced.matches) await new Promise(resolve => setTimeout(resolve, 440));
    if (request !== navigation) return;
    section.scrollIntoView({behavior: reduced.matches ? 'instant' : 'smooth', block: 'start'});
    foldButton(section).focus({preventScroll: true});
    if (month) mark(month);
  };
  const filter = () => {
    navigation++;
    let count = 0;
    items.forEach(item => {
      item.hidden = !((type === 'all' || item.dataset.type === type) &&
        (year.value === 'all' || item.dataset.year === year.value));
      if (!item.hidden) count++;
    });
    const updateGroup = section => {
      const visible = section.querySelectorAll('[data-record-item]:not([hidden])').length;
      section.hidden = !visible;
      section.querySelector('[data-group-count]').textContent = `${visible} 条`;
      return visible;
    };
    const counts = new Map(months.map(month => [month.dataset.recordMonth, updateGroup(month)]));
    groups.forEach(updateGroup);
    const maximum = Math.max(1, ...counts.values());
    ticks.forEach(tick => {
      const amount = counts.get(tick.dataset.indexMonth) || 0;
      tick.hidden = !amount;
      tick.dataset.indexCount = amount;
      tick.style.setProperty('--tick-width', `${12 + 52 * amount / maximum}px`);
      tick.setAttribute('aria-label', `${tick.dataset.indexMonth}，${amount} 条记录`);
    });
    index.querySelectorAll('[data-index-year]').forEach(button => {
      button.hidden = groups.find(group => group.dataset.recordGroup === button.dataset.indexYear).hidden;
    });
    index.hidden = count === 0;
    buttons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.recordType === type)));
    result.textContent = `共 ${count} 条记录`;
    empty.hidden = count > 0;
    syncPosition();
  };
  buttons.forEach(button => button.addEventListener('click', () => {
    type = button.dataset.recordType;
    filter();
  }));
  year.addEventListener('change', filter);
  root.querySelector('[data-record-reset]').addEventListener('click', () => {
    type = 'all';
    year.value = 'all';
    filter();
    buttons[0].focus();
  });
  const showHint = tick => {
    const rect = tick.getBoundingClientRect();
    hint.textContent = `${tick.dataset.indexMonth === 'undated' ? '未注明日期' : tick.dataset.indexMonth.replace('-', ' / ')} · ${tick.dataset.indexCount} 条`;
    hint.style.top = `${rect.top + rect.height / 2 - index.getBoundingClientRect().top}px`;
    index.classList.add('has-hint');
  };
  ticks.forEach(tick => {
    tick.addEventListener('click', () => {
      const month = months.find(section => section.dataset.recordMonth === tick.dataset.indexMonth);
      goTo(month, tick.dataset.indexMonth);
    });
    tick.addEventListener('pointerenter', () => showHint(tick));
    tick.addEventListener('focus', () => showHint(tick));
    tick.addEventListener('blur', () => index.classList.remove('has-hint'));
  });
  index.querySelectorAll('[data-index-year]').forEach(button => button.addEventListener('click', () => {
    goTo(groups.find(group => group.dataset.recordGroup === button.dataset.indexYear));
  }));
  index.addEventListener('pointermove', event => {
    ticks.forEach(tick => {
      if (tick.hidden) return;
      const rect = tick.getBoundingClientRect();
      const proximity = Math.max(0, 1 - Math.abs(event.clientY - rect.top - rect.height / 2) / 48);
      tick.style.setProperty('--tick-near', proximity.toFixed(3));
    });
  });
  index.addEventListener('pointerleave', () => {
    ticks.forEach(tick => tick.style.removeProperty('--tick-near'));
    index.classList.remove('has-hint');
  });
  index.querySelector('.records-index-list').addEventListener('scroll', () => index.classList.remove('has-hint'), {passive: true});
  window.addEventListener('scroll', () => {
    if (!scrollFrame) scrollFrame = requestAnimationFrame(syncPosition);
  }, {passive: true});
  window.addEventListener('resize', syncPosition);
  root.addEventListener('transitionend', event => {
    if (event.propertyName === 'grid-template-rows') syncPosition();
  });
  controls.hidden = false;
  filter();
})();
