(() => {
  const root = document.querySelector('[data-reading]');
  const source = document.getElementById('reading-data');
  if (!root || !source) return;
  const data = JSON.parse(source.textContent);
  const labels = {weekly: '本周', monthly: '本月', annually: '今年', overall: '累计'};
  const duration = value => {
    if (value == null) return '—';
    const minutes = Math.floor(value / 60);
    return (minutes >= 60 ? `${Math.floor(minutes / 60)}小时` : '') + `${minutes % 60}分钟`;
  };
  const metricTime = (target, seconds) => {
    target.replaceChildren();
    if (seconds == null) { target.textContent = '—'; return; }
    const total = Math.floor(seconds / 60);
    const units = total >= 60 ? [[Math.floor(total / 60), '小时'], [total % 60, '分钟']] : [[total, '分钟']];
    units.forEach(([value, unit]) => { const small = document.createElement('small'); small.textContent = unit; target.append(String(value), small); });
  };
  const periodButtons = [...root.querySelectorAll('[data-period]')];
  root.querySelector('[data-periods]').hidden = false;
  periodButtons.forEach(button => button.addEventListener('click', () => {
    const mode = button.dataset.period;
    const stats = data.periods[mode];
    periodButtons.forEach(item => item.setAttribute('aria-pressed', String(item === button)));
    root.querySelector('[data-period-caption]').textContent = labels[mode];
    metricTime(root.querySelector('[data-metric="time"]'), stats.total_seconds);
    metricTime(root.querySelector('[data-metric="average"]'), stats.daily_average_seconds);
    const days = root.querySelector('[data-metric="days"]');
    days.replaceChildren(stats.reading_days == null ? '—' : String(stats.reading_days));
    if (stats.reading_days != null) { const small = document.createElement('small'); small.textContent = '天'; days.append(small); }
    root.querySelector('[data-ranking-period]').textContent = `${labels[mode]} · 按阅读时长`;
    const ranking = root.querySelector('[data-book-ranking]');
    ranking.replaceChildren();
    const maximum = Math.max(1, ...stats.books.map(book => book.seconds));
    stats.books.forEach((book, i) => {
      const li = document.createElement('li');
      const rank = document.createElement('span'); rank.className = 'reading-rank'; rank.textContent = String(i + 1).padStart(2, '0');
      const info = document.createElement('div'); info.className = 'reading-ranked-book';
      const title = document.createElement('strong'); title.textContent = book.title;
      const author = document.createElement('span'); author.textContent = book.author;
      const track = document.createElement('div'); track.className = 'reading-time-track';
      const fill = document.createElement('i'); fill.style.width = `${book.seconds / maximum * 100}%`; track.append(fill);
      info.append(title, author, track);
      const time = document.createElement('span'); time.className = 'reading-book-time'; time.textContent = duration(book.seconds);
      li.append(rank, info, time); ranking.append(li);
    });
    if (!stats.books.length) { const li = document.createElement('li'); li.className = 'reading-empty-inline'; li.textContent = '这个周期还没有书籍排行。'; ranking.append(li); }
  }));
  const cells = [...root.querySelectorAll('[data-day]')];
  const detail = root.querySelector('[data-day-detail]');
  const describe = cell => {
    detail.textContent = `${cell.dataset.day} · ${cell.dataset.seconds === '' ? '尚未到来' : duration(Number(cell.dataset.seconds))}`;
  };
  cells.forEach((cell, index) => {
    cell.addEventListener('pointerenter', () => describe(cell));
    cell.addEventListener('focus', () => describe(cell));
    cell.addEventListener('click', () => describe(cell));
    cell.addEventListener('keydown', event => {
      const change = {ArrowDown: 1, ArrowUp: -1, ArrowRight: 7, ArrowLeft: -7}[event.key];
      if (change == null) return;
      event.preventDefault();
      const target = cells[Math.max(0, Math.min(cells.length - 1, index + change))];
      cells.forEach(item => { item.tabIndex = item === target ? 0 : -1; }); target.focus();
    });
  });
  const entries = [...root.querySelectorAll('[data-note]')];
  const kindButtons = [...root.querySelectorAll('[data-note-kind]')];
  const book = root.querySelector('[data-note-book]');
  const search = root.querySelector('[data-note-search]');
  const prev = root.querySelector('[data-note-prev]');
  const next = root.querySelector('[data-note-next]');
  let kind = 'all'; let page = 0;
  const pageSize = 8;
  const filter = (reset = true) => {
    if (reset) page = 0;
    const query = search.value.trim().toLocaleLowerCase();
    const matches = entries.filter(entry => (kind === 'all' || entry.dataset.kind === kind) &&
      (book.value === 'all' || entry.dataset.book === book.value) && (!query || entry.textContent.toLocaleLowerCase().includes(query)));
    const pages = Math.ceil(matches.length / pageSize);
    page = Math.min(page, Math.max(0, pages - 1));
    const visible = new Set(matches.slice(page * pageSize, (page + 1) * pageSize));
    entries.forEach(entry => { entry.hidden = !visible.has(entry); });
    kindButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.noteKind === kind)));
    root.querySelector('[data-note-count]').textContent = `${matches.length} 条记录`;
    root.querySelector('[data-note-empty]').hidden = matches.length > 0 || entries.length === 0;
    root.querySelector('[data-note-pagination]').hidden = pages <= 1;
    root.querySelector('[data-note-page]').textContent = `${page + 1} / ${Math.max(1, pages)}`;
    prev.disabled = page === 0; next.disabled = page >= pages - 1;
  };
  kindButtons.forEach(button => button.addEventListener('click', () => { kind = button.dataset.noteKind; filter(); }));
  book.addEventListener('change', () => filter()); search.addEventListener('input', () => filter());
  prev.addEventListener('click', () => { page--; filter(false); });
  next.addEventListener('click', () => { page++; filter(false); });
  root.querySelector('[data-note-filters]').hidden = false;
  root.querySelector('[data-note-tools]').hidden = false;
  filter();
})();
