export default function render(component) {
  const root = component.parentElement.querySelector('#studio');
  if (!root.app) root.app = createStudio(root, component.data);
  root.app.update(component);
}

function createStudio(root, data) {
  const $ = (selector) => root.querySelector(selector);
  const escape = (value) =>
    String(value ?? '').replace(
      /[&<>"']/g,
      (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
    );
  const icon = (name, size = 18) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24"
    fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
    stroke-linejoin="round" aria-hidden="true">${data.icons[name]}</svg>`;
  function load(key, fallback) {
    try {
      return JSON.parse(localStorage.getItem('orbit.' + key)) ?? fallback;
    } catch {
      return fallback;
    }
  }
  function store(key, value) {
    try {
      localStorage.setItem('orbit.' + key, JSON.stringify(value));
    } catch {
      /* Session only */
    }
  }
  const sections = {
    key_concepts: ['Key concepts', 'brain', '#845cb4'],
    flashcards: ['Flashcards', 'layers', '#3577ad'],
    quiz: ['Quiz', 'circle-help', '#c35735'],
    roadmap: ['Roadmap', 'map', '#308168'],
    projects: ['Project ideas', 'lightbulb', '#ae720a'],
  };
  const names = {
    summary: 'Overview',
    ...Object.fromEntries(Object.entries(sections).map(([k, v]) => [k, v[0]])),
  };
  const nav = { Studio: 'pencil-line', Library: 'library', History: 'history' };
  const lessons = data.lessons;
  const bookmarks = new Set(load('saved', []));
  const completed = new Set(load('complete', []));
  const credentials = {};
  const selected = new Set();
  let page = 'Studio',
    active = null,
    panel = 'summary',
    card = 0,
    answers = [],
    current = 0;
  let reports = data.reports,
    history = reports.map((r) => r.id).reverse(),
    topics = lessons.slice(0, 4);
  let model = Object.keys(data.models).find((k) => data.models[k]) || 'Groq';
  let difficulty = 'Easy',
    focus = '',
    topic = '',
    file = null,
    question = '';
  let timerLength = 25,
    seconds = 1500,
    until = 0;
  let pending, trigger, notice, handled;
  const all = () => [...lessons, ...reports];
  const find = (id) => all().find((item) => item.id === id);
  const lesson = (item) => Boolean(item.category);
  const art = data.art;
  root.classList.toggle('still', load('still', false));
  root.innerHTML = `
    <header><div class="bar">
      <button data-go="Studio" class="logo">${art.mark}Orbit</button>
      <nav>${Object.entries(nav)
        .map(([name, i]) => `<button data-go="${name}">${icon(i, 17)}${name}</button>`)
        .join('')}</nav>
      <div class="tools">
        <button data-do="timer" class="timer" title="Focus timer" aria-label="Focus timer">${icon('timer', 18)}<span></span></button>
        <button data-do="theme" class="theme-toggle"></button>
        <button data-do="settings" class="gear" title="Settings" aria-label="Settings">${icon('settings', 21)}</button>
      </div>
    </div></header>
    <main></main>
    <dialog aria-labelledby="dialog-title"></dialog>
    <div role="status" class="notice"></div>`;
  function setTheme(theme) {
    const dark = theme === 'dark';
    root.dataset.theme = theme;
    const button = $('.theme-toggle');
    button.innerHTML = icon(dark ? 'sun' : 'moon', 20);
    button.title = dark ? 'Switch to light mode' : 'Switch to dark mode';
    button.setAttribute('aria-label', button.title);
  }
  const systemTheme = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  setTheme(load('theme', systemTheme));

  const dialog = $('dialog');
  function toast(text) {
    clearTimeout(notice);
    $('.notice').textContent = text;
    notice = setTimeout(() => ($('.notice').textContent = ''), 4000);
  }
  function timeDisplay() {
    if (until) {
      seconds = Math.max(0, Math.ceil((until - Date.now()) / 1000));
      if (!seconds) {
        until = 0;
        toast('Focus session complete. Time for a break!');
        if ($('.clock')) timer();
      }
    }
    const display = [Math.floor(seconds / 60), seconds % 60]
      .map((n) => String(n).padStart(2, '0'))
      .join(':');
    $('.timer span').textContent = display;
    $('.timer').classList.toggle('running', Boolean(until));
    if ($('.clock')) $('.clock').textContent = display;
  }
  const tick = setInterval(() => {
    if (!root.isConnected) {
      clearInterval(tick);
    } else if (until) timeDisplay();
  }, 250);
  timeDisplay();

  function bookmark(id) {
    const saved = bookmarks.has(id);
    return `<button class="save" data-save="${id}" aria-pressed="${saved}"
      aria-label="${saved ? 'Remove from' : 'Save to'} library" title="${saved ? 'Remove from' : 'Save to'} library">${icon('bookmark', 17)}</button>`;
  }
  const lessonColors = (item) => `--pastel:${item.color};--shade:${item.darkColor}`;
  function tiles(list) {
    return `<div class="grid">${list
      .map(
        (item) => `
      <article class="tile" style="${lessonColors(item)}">
        <button class="lesson" data-open="${item.id}">
          ${art[item.id]}
          <span class="caption">
            <small>${completed.has(item.id) ? icon('circle-check', 14) : ''}${item.category}</small>
            <strong>${item.topic}${icon('arrow-up-right', 19)}</strong>
          </span>
        </button>
        ${bookmark(item.id)}
      </article>`,
      )
      .join('')}</div>`;
  }
  function choices(items, chosen) {
    return Object.entries(sections)
      .filter(([key]) => items.includes(key))
      .map(
        ([key, [label, i, color]]) =>
          `<button data-pick="${key}" style="--tint:${color}" aria-pressed="${chosen.has(key)}">
      ${icon(chosen.has(key) ? 'check' : i, 17)}${label}</button>`,
      )
      .join('');
  }
  function attachment() {
    return file
      ? `<button class="file" data-do="remove" title="Remove file">${icon('file-text', 16)}<span>${escape(file.name)}</span>${icon('x', 15)}</button>`
      : '';
  }
  function studio() {
    return `<section class="hero">
      <div class="intro">
        <div class="book sketch">${art.book}</div>
        <h1>What will you learn <em>today?<svg viewBox="0 0 190 22" preserveAspectRatio="none" aria-hidden="true">
          <path d="M3 15 Q62 -2 182 6 Q192 7 184 11 Q123 7 56 16 Q88 11 142 13 C96 16 59 19 28 21 Q20 20 32 16 L101 8 Q46 12 6 20 Z" fill="#ffcc47"/>
        </svg></em></h1>
        <div class="plane-sketch sketch">${art.plane}</div>
        <p>Turn any topic or document into a personalized study kit.</p>
      </div>
      <div class="composer">
        <textarea rows="2" id="topic" maxlength="2500" aria-label="Research topic" placeholder="Enter a topic or ask a research question…">${escape(topic)}</textarea>
        <div class="attachment">${attachment()}</div>
        <div class="row">
          <input type="file" hidden accept=".pdf,.md,.txt" id="upload">
          <button data-do="attach" title="Attach PDF, TXT or MD">${icon('paperclip', 18)}Attach<span class="optional"> file</span></button>
          <i aria-hidden="true"></i>
          <button data-do="customize" class="custom">${icon('sliders-horizontal', 17)}Customize${focus || difficulty !== 'Easy' ? '<b></b>' : ''}</button>
          <button class="primary" data-do="research">Research${icon('arrow-right', 18)}</button>
        </div>
      </div>
      <div class="choices" aria-label="Optional study materials">${choices(Object.keys(sections), selected)}</div>
    </section>
    <section class="discover">
      <div class="section-head"><h2>Discover topics<svg class="rays" aria-hidden="true" viewBox="0 0 28 26" fill="none" stroke="#e7a91c" stroke-width="3.5" stroke-linecap="round"><path d="M5 12L7 3M12 15L21 6M16 21L26 19"/></svg></h2>
      <button data-do="shuffle">${icon('shuffle', 16)}Shuffle</button></div>
      ${tiles(topics)}
    </section>`;
  }
  function collection() {
    const library = page === 'Library';
    const list = (library ? [...bookmarks].reverse() : history).map(find).filter(Boolean);
    const empty = library
      ? 'Bookmark a topic or report to keep it here.'
      : 'Open a lesson or research a topic to start your history.';
    return `<section class="collection">
      <div class="section-head"><h2>${icon(nav[page], 25)}${page}</h2>
        ${!library && list.length ? `<button data-do="clear">${icon('trash-2', 16)}Clear history</button>` : ''}
      </div>
      <p>${library ? 'Saved lessons stay on this device. AI reports are available for this session.' : 'Lessons and research from this session.'}</p>
      ${
        list.length
          ? `<div class="entries">${list
              .map(
                (item) => `<div class="entry">
        <button data-open="${item.id}">${lesson(item) ? `<span class="thumb" style="${lessonColors(item)}">${art[item.id]}</span>` : icon('file-text', 26)}
        <span><strong>${escape(item.topic)}</strong><small>${lesson(item) ? item.category + ' · Discover lesson' : escape(item.model + ' · ' + item.timestamp)}</small></span></button>
        ${bookmark(item.id)}
      </div>`,
              )
              .join('')}</div>`
          : `<div class="empty">${icon(nav[page], 40)}<p>${empty}</p><button class="primary" data-go="Studio">Explore topics${icon('arrow-right')}</button></div>`
      }
    </section>`;
  }
  function show(scroll = true) {
    root
      .querySelectorAll('nav button')
      .forEach((b) => b.setAttribute('aria-current', b.dataset.go === page ? 'page' : 'false'));
    $('main').innerHTML = active ? reportView() : page === 'Studio' ? studio() : collection();
    if (scroll) root.scrollIntoView({ block: 'start' });
  }
  function openItem(id) {
    active = find(id);
    history = [id, ...history.filter((h) => h !== id)];
    panel = 'summary';
    card = 0;
    answers = [];
    current = 0;
    question = '';
    show();
  }
  function modal(title, content) {
    dialog.innerHTML =
      `<div class="section-head"><h2 id="dialog-title">${title}</h2>
      <button data-do="close" aria-label="Close">${icon('x', 20)}</button></div>` + content;
    if (!dialog.open) dialog.showModal();
  }
  dialog.onclick = (e) => {
    if (
      e.target === dialog &&
      (e.offsetX < 0 ||
        e.offsetY < 0 ||
        e.offsetX > dialog.clientWidth ||
        e.offsetY > dialog.clientHeight)
    )
      dialog.close();
  };
  function timer() {
    modal(
      'Focus timer',
      `<div class="clock"></div><div class="durations">
      ${[15, 25, 50].map((n) => `<button aria-pressed="${timerLength === n}" data-duration="${n}">${n} min</button>`).join('')}
      </div><div class="actions">
      <button class="primary" data-do="start">${icon(until ? 'pause' : 'play')}${until ? 'Pause' : seconds > 0 && seconds < timerLength * 60 ? 'Resume' : 'Start'}</button>
      <button data-do="reset">${icon('rotate-ccw')}Reset</button></div>`,
    );
    timeDisplay();
  }
  function settings(message = '') {
    modal(
      'Settings',
      `
      ${message ? `<p>${escape(message)}</p>` : ''}
      <label>AI provider<select id="model">${Object.keys(data.models)
        .map((m) => `<option ${model === m ? 'selected' : ''}>${m}</option>`)
        .join('')}</select></label>
      <label>API key<input type="password" autocomplete="off" id="apikey"></label>
      <p>Keys entered here are used for this session only. Discover lessons work without a key.</p>
      <label class="check"><input type="checkbox" id="motion" ${root.classList.contains('still') ? 'checked' : ''}>Reduce motion</label>
      <button class="primary full" data-do="apply">Save settings</button>`,
    );
    const setKey = () => {
      const m = $('#model').value;
      $('#apikey').value = credentials[m] || '';
      $('#apikey').placeholder = data.models[m] ? 'Configured on server' : 'Enter your ' + m + ' key';
    };
    $('#model').onchange = setKey;
    setKey();
  }
  function customize() {
    modal(
      'Customize research',
      `
      <label>Study focus<textarea id="focus" rows="3" maxlength="1000" placeholder="Explain for a beginner, use real-world examples…">${escape(focus)}</textarea></label>
      <label>Quiz difficulty<select id="difficulty">${['Easy', 'Medium', 'Hard']
        .map(
          (d, i) =>
            `<option value="${d}" ${difficulty === d ? 'selected' : ''}>${d} · ${(i + 1) * 5} questions</option>`,
        )
        .join('')}</select></label>
      <p>Every report includes an overview. Select study materials under the research box to include them too.</p>
      <button data-do="settings" class="provider">${icon('settings', 16)}AI provider · ${model}${icon('chevron-right', 16)}</button>
      <button class="primary full" data-do="options">Apply options</button>`,
    );
  }
  function practice() {
    const cards = active.cards;
    return `<div class="practice">
      <button class="flip" data-do="flip" aria-label="Flip flashcard">
        ${cards[card]
          .map(
            (text, i) => `<span class="side"><small>${i ? 'Definition' : 'Term'}</small>${escape(text)}
          <small>${icon('rotate-ccw', 15)} Tap to flip</small></span>`,
          )
          .join('')}
      </button>
      <div class="actions"><button data-step="-1" aria-label="Previous card">${icon('chevron-left')}</button>
        ${card + 1} / ${cards.length}<button data-step="1" aria-label="Next card">${icon('chevron-right')}</button>
      </div></div>`;
  }
  function quiz() {
    const questions = active.checks || [active.check];
    const [prompt, opts, correct, reason] = questions[current];
    const answer = answers[current];
    const score = answers.filter((a, i) => a === questions[i][2]).length;
    const last = current === questions.length - 1;
    return `<small>Question ${current + 1} of ${questions.length}</small><h3>${escape(prompt)}</h3>
      <div class="answers">${opts
        .map(
          (o, i) => `
      <button data-answer="${i}" ${answer === undefined ? '' : 'disabled'}
        class="${answer === undefined ? '' : i === correct ? 'right' : i === answer ? 'wrong' : ''}">
        ${String.fromCharCode(i + 65)}. ${escape(o)}
      </button>`,
        )
        .join('')}</div>
      ${
        answer === undefined
          ? ''
          : `<p role="status">${answer === correct ? 'Correct!' : 'Not quite.'} ${escape(reason)}</p>
      ${
        last
          ? `<strong>Score · ${score} / ${questions.length}</strong>
      <button data-do="again">${icon('rotate-ccw')}Try again</button>`
          : `<button data-do="next" class="primary">Next question${icon('arrow-right')}</button>`
      }`
      }`;
  }
  function breakdown() {
    const parts = Object.keys(names)
      .filter((k) => active[k])
      .map((k) => [k, active[k].trim().split(/\s+/).length]);
    const total = parts.reduce((sum, [, n]) => sum + n, 0);
    return `<h3>${total} words · ${Math.ceil(total / 180)} min read</h3>
      ${parts.map(([key, n]) => `<button class="stat" data-panel="${key}"><span>${names[key]}</span><meter min="0" max="${total}" value="${n}"></meter>${n}${icon('arrow-up-right', 16)}</button>`).join('')}`;
  }
  function reportView() {
    const item = active;
    const builtin = lesson(item);
    const tabs = builtin
      ? { summary: 'Overview', flashcards: 'Flashcards', quiz: 'Quiz' }
      : {
          ...Object.fromEntries(Object.entries(names).filter(([k]) => item[k])),
          stats: 'Visual overview',
          chat: 'Chat',
        };
    let content = item.html[panel];
    if (panel === 'flashcards' && item.cards) content = practice();
    if (panel === 'quiz' && (builtin || item.checks)) content = quiz();
    if (panel === 'stats') content = breakdown();
    if (panel === 'chat')
      content = `<div class="chat">
      ${item.chat.length ? item.chat.map(([q, a]) => `<strong>${escape(q)}</strong><div>${a}</div>`).join('') : 'Ask a question about your report or document.'}
      <div class="row"><input id="question" maxlength="2500" placeholder="Ask a follow-up…" aria-label="Question" value="${escape(question)}">
      <button data-do="ask" aria-label="Send" class="primary">${icon('send')}</button></div></div>`;
    return `<section class="report">
      <div class="section-head"><button data-do="back">${icon('arrow-left')}${page}</button>
        <div class="row">${bookmark(item.id)}<button data-do="export">${icon('download', 16)}Export</button></div>
      </div>
      <article>
        ${builtin ? `<div class="cover" style="${lessonColors(item)}">${art[item.id]}</div>` : ''}
        <div class="content">
          <small>${builtin ? item.category + ' · Discover lesson' : escape([item.source, item.model, item.difficulty + ' quiz', item.timestamp].join(' · '))}</small>
          <h2>${escape(item.topic)}</h2>
          <div class="tabs">${Object.entries(tabs)
            .map(
              ([key, label]) =>
                `<button aria-pressed="${panel === key}" data-panel="${key}">${label}</button>`,
            )
            .join('')}</div>
          <div class="reading">${content}</div>
          ${
            builtin
              ? `<div class="actions"><button data-do="study">${icon('check')}${completed.has(item.id) ? 'Completed' : 'Mark complete'}</button>
            <button class="primary" data-do="deeper">${icon('sparkles')}Research further</button></div>`
              : Object.keys(sections).some((k) => !item[k])
                ? `<button data-do="extras">${icon('plus')}Add study materials</button>`
                : ''
          }
        </div>
      </article>
    </section>`;
  }
  function download() {
    const item = active;
    let text = '# ' + item.topic + '\n\n';
    if (!lesson(item))
      text += [item.timestamp, item.source, item.model, item.difficulty + ' quiz'].join(' · ') + '\n\n';
    for (const [k, v] of Object.entries(names))
      if (item[k]) text += '## ' + v + '\n\n' + item[k] + '\n\n';
    if (lesson(item)) {
      const [q, opts, idx, reason] = item.check;
      text += '## Flashcards\n\n' + item.cards.map(([a, b]) => '**' + a + '** — ' + b).join('\n\n');
      text +=
        '\n\n## Quiz\n\n' + q + '\n\n' + opts.join('\n\n') + '\n\nAnswer: ' + opts[idx] + '. ' + reason;
    }
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([text], { type: 'text/markdown' }));
    link.download = item.topic.replace(/[^a-z0-9-]+/gi, '_') + '_report.md';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  function request(action, details = {}) {
    if (pending) return toast('Your previous request is still running.');
    if (action !== 'clear' && !credentials[model] && !data.models[model]) {
      settings('Connect a provider for AI research, or open a free lesson under Discover topics.');
      return;
    }
    pending = { action, token: String(Date.now()) };
    modal(
      'Working…',
      `<p>${icon('loader-circle')} ${action === 'chat' ? 'Preparing your answer…' : action === 'clear' ? 'Clearing history…' : 'Building your study kit…'}</p>`,
    );
    trigger('request', {
      ...pending,
      ...details,
      model,
      key: action === 'clear' ? '' : credentials[model] || '',
      difficulty,
    });
  }
  function research() {
    if (!topic.trim() && !file) {
      $('#topic').focus();
      toast('Enter a topic or attach a file to begin.');
      return;
    }
    const match = lessons.find((item) => item.topic.toLowerCase() === topic.trim().toLowerCase());
    if (match && !file && !credentials[model] && !data.models[model]) {
      openItem(match.id);
      return toast('Opened the Discover lesson. Connect an AI provider for custom research.');
    }
    if (file && !file.bytes) return toast('Your file is still loading.');
    request('research', { topic, focus, file, sections: [...selected] });
  }
  function handleResponse(response) {
    if (!response || response.token === handled) return;
    handled = response.token;
    const action = pending?.action;
    pending = null;
    dialog.close();
    if (response.id && find(response.id)) {
      if (active?.id === response.id && (action === 'chat' || action === 'extras')) {
        active = find(response.id);
        if (!response.error && action === 'chat') question = '';
        show(false);
        if (action === 'chat') $('#question').scrollIntoView({ block: 'center' });
      } else {
        if (!response.error) {
          file = null;
          topic = '';
        }
        openItem(response.id);
      }
    } else if (action === 'clear' && !response.error) {
      history = [];
      active = null;
      for (const id of bookmarks) if (!find(id)) bookmarks.delete(id);
      show();
    }
    if (response.error) toast(response.error);
  }
  let extra = new Set();
  const actions = {
    theme() {
      const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
      setTheme(next);
      store('theme', next);
    },
    settings: () => settings(),
    customize,
    timer,
    research,
    export: download,
    close: () => dialog.close(),
    apply() {
      model = $('#model').value;
      credentials[model] = $('#apikey').value.trim();
      root.classList.toggle('still', $('#motion').checked);
      store('still', $('#motion').checked);
      dialog.close();
      toast('Settings saved');
    },
    options() {
      focus = $('#focus').value;
      difficulty = $('#difficulty').value;
      dialog.close();
      show(false);
    },
    start() {
      if (!seconds) seconds = timerLength * 60;
      until = until ? 0 : Date.now() + seconds * 1000;
      timer();
    },
    reset() {
      until = 0;
      seconds = timerLength * 60;
      timer();
    },
    attach: () => $('#upload').click(),
    remove() {
      file = null;
      $('.attachment').innerHTML = '';
      $('#upload').value = '';
    },
    shuffle() {
      topics = lessons.filter((item) => !topics.includes(item));
      for (let i = topics.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [topics[i], topics[j]] = [topics[j], topics[i]];
      }
      $('.grid').outerHTML = tiles(topics);
    },
    back() {
      active = null;
      show();
    },
    flip() {
      $('.flip').classList.toggle('turned');
    },
    next() {
      current++;
      show(false);
    },
    again() {
      answers = [];
      current = 0;
      show(false);
    },
    study() {
      if (completed.has(active.id)) completed.delete(active.id);
      else completed.add(active.id);
      store('complete', [...completed]);
      show(false);
    },
    deeper() {
      topic = active.topic;
      active = null;
      page = 'Studio';
      show();
      $('#topic').focus();
    },
    clear() {
      modal(
        'Clear history?',
        `<p>This removes session reports, including saved AI reports and chats. Your saved Discover lessons will stay.</p>
        <button data-do="confirm" class="primary full">Clear history</button>`,
      );
    },
    confirm: () => request('clear'),
    ask() {
      if (question.trim()) request('chat', { question, id: active.id });
      else $('#question').focus();
    },
    extras() {
      extra = new Set();
      modal(
        'Add study materials',
        `<div class="choices">${choices(
          Object.keys(sections).filter((k) => !active[k]),
          extra,
        )}</div>
        <button data-do="generate" disabled class="primary full">Generate selected</button>`,
      );
    },
    generate() {
      if (extra.size) request('extras', { sections: [...extra], id: active.id });
    },
  };
  root.onclick = (event) => {
    const button = event.target.closest('button');
    if (!button) return;
    $('.notice').textContent = '';
    const d = button.dataset;
    if (d.do) actions[d.do]();
    if (d.go) {
      page = d.go;
      active = null;
      show();
    }
    if (d.open) openItem(d.open);
    if (d.duration) {
      timerLength = Number(d.duration);
      actions.reset();
    }
    if (d.panel) {
      panel = d.panel;
      show(false);
    }
    if (d.step) {
      card = (card + Number(d.step) + active.cards.length) % active.cards.length;
      show(false);
    }
    if (d.answer !== undefined && answers[current] === undefined) {
      answers[current] = Number(d.answer);
      show(false);
    }
    if (d.pick) {
      const group = dialog.open ? extra : selected;
      if (group.has(d.pick)) group.delete(d.pick);
      else group.add(d.pick);
      button.outerHTML = choices([d.pick], group);
      if (dialog.open) dialog.querySelector('[data-do="generate"]').disabled = !extra.size;
    }
    if (d.save) {
      if (bookmarks.has(d.save)) bookmarks.delete(d.save);
      else bookmarks.add(d.save);
      store(
        'saved',
        [...bookmarks].filter((id) => lessons.some((t) => t.id === id)),
      );
      if (!active && page === 'Library') show(false);
      else button.outerHTML = bookmark(d.save);
      toast(bookmarks.has(d.save) ? 'Saved to Library' : 'Removed from Library');
    }
  };
  root.oninput = (e) => {
    if (e.target.id === 'topic') {
      topic = e.target.value;
      $('.notice').textContent = '';
    }
    if (e.target.id === 'question') question = e.target.value;
  };
  root.onkeydown = (e) => {
    if (e.key !== 'Enter' || e.shiftKey || e.isComposing) return;
    if (e.target.id === 'topic') {
      e.preventDefault();
      research();
    }
    if (e.target.id === 'question') actions.ask();
  };
  root.onchange = (e) => {
    if (e.target.id !== 'upload') return;
    const doc = e.target.files[0];
    if (!doc) return;
    if (!/\.(txt|pdf|md)$/i.test(doc.name) || doc.size > 12 * 1024 * 1024 || !doc.size) {
      e.target.value = '';
      toast('Use a non-empty PDF, TXT or MD file up to 12 MB.');
      return;
    }
    const reader = new FileReader();
    const entry = { name: doc.name };
    file = entry;
    $('.attachment').innerHTML = attachment();
    reader.onload = () => (entry.bytes = reader.result.split(',')[1]);
    reader.onerror = () => {
      actions.remove();
      toast('Unable to read file.');
    };
    reader.readAsDataURL(doc);
  };
  show(false);
  return {
    update(component) {
      trigger = component.setTriggerValue;
      reports = component.data.reports;
      handleResponse(component.data.response);
    },
  };
}
