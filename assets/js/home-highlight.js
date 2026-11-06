(() => {
  const card = document.querySelector('[data-home-highlight]');
  const source = document.getElementById('home-highlights-data');
  if (!card || !source) return;
  const items = JSON.parse(source.textContent);
  if (!items.length) return;
  let last = -1;
  const storageKey = 'myblog-last-highlight';
  const textStorageKey = 'myblog-last-highlight-text';
  const choose = () => {
    let previousText = items[last]?.text || '';
    try { last = Number(sessionStorage.getItem(storageKey) ?? -1); previousText = sessionStorage.getItem(textStorageKey) || previousText; } catch {}
    let choices = items.map((item, index) => index).filter(index => index !== last && items[index].text !== previousText);
    if (!choices.length) choices = items.map((item, index) => index);
    const index = choices[Math.floor(Math.random() * choices.length)];
    const item = items[index];
    last = index;
    try { sessionStorage.setItem(storageKey, String(index)); sessionStorage.setItem(textStorageKey, item.text); } catch {}
    card.querySelector('[data-highlight-text]').textContent = item.text;
    card.querySelector('[data-highlight-book]').textContent = `《${item.book}》`;
    card.querySelector('[data-highlight-author]').textContent = item.author || '';
    card.querySelector('[data-highlight-chapter]').textContent = item.chapter || '';
    const date = card.querySelector('[data-highlight-date]');
    if (item.date) {
      const [year, month, day] = item.date.split('-');
      date.textContent = `你在 ${year}/${Number(month)}/${Number(day)} 留下的划线`;
    } else date.textContent = '';
    date.hidden = !item.date;
  };
  choose();
  window.addEventListener('pageshow', event => { if (event.persisted) choose(); });
})();
