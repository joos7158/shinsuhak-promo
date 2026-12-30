(() => {
  'use strict';
  const params = new URLSearchParams(location.search);
  const list = document.querySelector('.j-list');
  // 목록에서 고른 학교와 주제를 상세글에서도 유지한다.
  if (!list) {
    const keep = new URLSearchParams();
    for (const key of ['q','topic']) {
      const value = params.get(key);
      if (value) keep.set(key, value.slice(0,80));
    }
    if (keep.toString()) {
      for (const link of document.querySelectorAll('.j-back,.j-related li a')) {
        link.search = keep.toString();
      }
      for (const link of document.querySelectorAll('.j-back')) {
        link.lastChild.textContent = ' 검색 목록';
      }
    }
    return;
  }

  const search = document.querySelector('.j-search');
  const field = search.querySelector('input');
  const filters = document.querySelector('.j-filters');
  const choices = [...filters.querySelectorAll('button')];
  const reset = document.querySelector('.j-reset');
  const status = document.querySelector('.j-count [role="status"]');
  const empty = document.querySelector('.j-empty');
  const normalize = value => value.normalize('NFKC').toLowerCase()
    .replace(/고등학교/g,'고').replace(/중학교/g,'중').replace(/\s+/g,'');
  const rows = [...list.querySelectorAll('li')].map(item => {
    const title = normalize(item.querySelector('.j-title').textContent);
    return {item, anchor:item.querySelector('a'), category:item.dataset.topic, title,
            body:normalize(item.dataset.text)};
  });
  let current = '';
  function render() {
    const phrase = field.value.trim();
    const terms = phrase.replace(/고등\s*학교/g,'고').replace(/중\s*학교/g,'중')
      .split(/\s+/).map(normalize).filter(Boolean);
    const updated = new URL(location.href);
    for (const [key,value] of [['q',phrase],['topic',current]]) {
      if (value) updated.searchParams.set(key, value);
      else updated.searchParams.delete(key);
    }
    const query = new URLSearchParams();
    if (phrase) query.set('q',phrase);
    if (current) query.set('topic',current);
    let titles = [], others = [];
    for (const {item,anchor,title,body,category} of rows) {
      const match = (!current || current === category)
        && terms.every(term => title.includes(term) || body.includes(term));
      item.hidden = !match;
      if (!match) continue;
      anchor.search = query.toString();
      if (terms.every(term => title.includes(term))) titles.push(item);
      else others.push(item);
    }
    // 학교명이 제목에 들어간 글을 먼저, 본문에만 나오는 글을 다음에 둔다.
    list.append(...titles,...others);
    const count = titles.length + others.length;
    const active = Boolean(current || phrase);
    empty.hidden = count !== 0;
    reset.hidden = !active;
    status.textContent = (active ? '검색 결과 ' : '전체 ') + count + '편';
    choices.forEach(b => b.setAttribute('aria-pressed', String(current === b.dataset.topic)));
    if (updated.href !== location.href) history.replaceState(null,'',updated);
  }
  function load() {
    const query = new URLSearchParams(location.search);
    const choice = query.get('topic');
    current = choices.some(c => c.dataset.topic === choice) ? choice : '';
    field.value = (query.get('q') || '').slice(0,80);
    render();
  }
  search.hidden = false;
  filters.hidden = false;
  field.addEventListener('input', () => render());
  search.addEventListener('submit', event => {
    event.preventDefault();
    render();
    field.blur();
    status.focus({preventScroll:true});
  });
  choices.forEach(b => b.addEventListener('click', () => {
    current = b.dataset.topic;
    render();
  }));
  reset.addEventListener('click', () => {
    field.value = '';
    current = '';
    render();
    field.focus({preventScroll:true});
  });
  window.addEventListener('popstate',load);
  window.addEventListener('pageshow',e=>{if(e.persisted)load()});
  load();
})();
