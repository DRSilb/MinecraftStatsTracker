// Every page works without this file, apart from the player switcher and the
// advancement filter. It avoids full reloads when sorting or picking stats.

let latest = 0;

// Fetches a page and replaces just the [data-region] elements it shares with this one.
async function swap(url, { push = true } = {}) {
    const request = ++latest;
    const focused = document.activeElement?.dataset?.key;
    const scrolls = new Map(
        [...document.querySelectorAll('[data-keep-scroll]')].map(el => [el.dataset.keepScroll, el.scrollTop]),
    );

    const open = document.querySelector('[data-keep-open]')?.open;

    let html;
    try {
        const response = await fetch(url);
        if (!response.ok) throw new Error(response.status);
        html = await response.text();
    } catch {
        location.href = url;
        return;
    }
    if (request !== latest) return;

    const next = new DOMParser().parseFromString(html, 'text/html');
    for (const region of document.querySelectorAll('[data-region]')) {
        const replacement = next.getElementById(region.id);
        if (replacement) region.replaceWith(replacement);
    }
    // Once someone opens the graph, it stays open as they go from stat to stat.
    const details = document.querySelector('[data-keep-open]');
    if (details && open) details.open = true;
    document.title = next.title;
    if (push) history.pushState({}, '', url);

    for (const el of document.querySelectorAll('[data-keep-scroll]')) {
        el.scrollTop = scrolls.get(el.dataset.keepScroll) ?? 0;
    }
    if (focused && document.activeElement?.dataset?.key !== focused) {
        document.querySelector(`[data-key="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true });
    }
}

// Where a form would go. The stat search stays on whichever stat is showing now,
// which may not be the one this page first loaded with.
function formUrl(form) {
    const url = new URL(form.id === 'stat-form' ? location.href : form.action);
    url.search = '';
    for (const [name, value] of new FormData(form)) if (value) url.searchParams.set(name, value);
    return url.href;
}

function filterList(field) {
    const phrase = field.value.trim().toLowerCase();
    let shown = 0;
    for (const item of document.querySelectorAll(field.dataset.filter)) {
        item.hidden = !item.textContent.toLowerCase().includes(phrase);
        if (!item.hidden) shown++;
    }
    for (const group of document.querySelectorAll('[data-filter-group]')) {
        group.hidden = !group.querySelector(`${field.dataset.filter}:not([hidden])`);
    }
    document.querySelector('[data-filter-empty]').hidden = shown > 0;
}

document.addEventListener('click', async event => {
    const link = event.target.closest('a[data-swap]');
    if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    await swap(link.href);
    // On narrow screens the ranking sits above the list that was just tapped.
    const ranking = document.getElementById('ranking');
    if (ranking && !link.dataset.key.startsWith('cat-') && ranking.getBoundingClientRect().top < 0) {
        ranking.scrollIntoView();
    }
});

window.addEventListener('popstate', () => {
    const search = document.getElementById('stat-search');
    if (search) search.value = new URLSearchParams(location.search).get('q') ?? '';
    swap(location.href, { push: false });
});

let typing;
document.addEventListener('input', event => {
    const field = event.target;
    if (field.matches('input[data-autosubmit]')) {
        clearTimeout(typing);
        typing = setTimeout(() => {
            const url = formUrl(field.form);
            history.replaceState({}, '', url);
            swap(url, { push: false });
        }, 200);
    }
    if (field.matches('[data-filter]')) filterList(field);
});

document.addEventListener('change', event => {
    const field = event.target;
    if (field.matches('select[data-autosubmit]')) swap(formUrl(field.form));
    if (field.matches('[data-navigate]')) location.href = field.value;
});

document.addEventListener('submit', event => {
    if (!event.target.querySelector('[data-autosubmit]')) return;
    event.preventDefault();
    clearTimeout(typing);
    swap(formUrl(event.target));
});

// The page arrives showing who was on recently. This adds whoever is on right now.
for (const strip of document.querySelectorAll('[data-presence]')) {
    fetch(strip.dataset.presence)
        .then(response => response.ok ? response.text() : Promise.reject())
        .then(html => { strip.innerHTML = html; })
        .catch(() => {});
}

for (const wall of document.querySelectorAll('[data-wall]')) {
    // A grave also tells its story, in the line above.
    const line = wall.querySelector('[data-wall-text]');
    const usual = line?.textContent;
    const tell = el => { if (line) line.textContent = el?.dataset.story ?? usual; };
    const pick = name => {
        wall.classList.toggle('is-picking', Boolean(name));
        for (const el of wall.querySelectorAll('[data-block]')) {
            el.classList.toggle('is-picked', el.dataset.block === name);
        }
    };
    const pickFrom = event => {
        const block = event.target.closest('[data-block]')?.dataset.block;
        // The gaps between graves or rows keep the last pick, or everything would flash on the way across.
        if (!block && event.target.closest('.wall-blocks, .graves, ul')) return;
        pick(block);
        tell(event.target.closest('[data-story]'));
    };
    const clear = () => { pick(); tell(); };
    wall.addEventListener('pointerover', pickFrom);
    wall.addEventListener('focusin', pickFrom);
    wall.addEventListener('pointerleave', clear);
    wall.addEventListener('focusout', clear);
}

// The line above the chest names whatever is being pointed at.
for (const chest of document.querySelectorAll('[data-chest]')) {
    const line = chest.querySelector('[data-chest-text]');
    const usual = line.textContent;
    const show = event => {
        const slot = event.target.closest('a.slot');
        line.textContent = slot ? `${slot.dataset.label}: ${slot.dataset.text} crafted` : usual;
    };
    for (const type of ['pointerover', 'focusin']) chest.addEventListener(type, show);
    for (const type of ['pointerleave', 'focusout']) chest.addEventListener(type, () => { line.textContent = usual; });
}

// Pointing at a chart shows everyone's number on the nearest date.
function hideTip() {
    for (const el of document.querySelectorAll('.plot-rule, .plot-tip')) el.remove();
}

function showTip(plot, pointerX) {
    const { x, dates, lines } = plot.hover ??= JSON.parse(plot.dataset.chart);
    const box = plot.getBoundingClientRect();
    const at = 100 * (pointerX - box.left) / box.width;
    const i = x.reduce((best, value, n) => Math.abs(value - at) < Math.abs(x[best] - at) ? n : best, 0);

    hideTip();
    const rule = document.createElement('span');
    rule.className = 'plot-rule';
    rule.style.left = `${x[i]}%`;
    const tip = document.createElement('div');
    tip.className = 'plot-tip';
    const add = (...texts) => {
        const row = document.createElement('div');
        for (const text of texts) row.appendChild(document.createElement('span')).textContent = text;
        tip.append(row);
    };
    add(dates[i]);
    for (const line of lines) if (line.text[i]) add(...(lines.length > 1 ? [line.name] : []), line.text[i]);
    plot.append(rule, tip);
    // Beside the line, on whichever side has room.
    const left = box.width * x[i] / 100;
    const fits = left + 12 + tip.offsetWidth <= box.width;
    tip.style.left = `${fits ? left + 12 : Math.max(left - 12 - tip.offsetWidth, 0)}px`;
}

for (const type of ['pointermove', 'pointerdown']) {
    document.addEventListener(type, event => {
        const plot = event.target.closest?.('[data-chart]');
        if (plot) showTip(plot, event.clientX); else hideTip();
    });
}

// Pointing at a player's label or their row in the ranking picks out their line.
document.addEventListener('pointerover', event => {
    const race = document.querySelector('[data-race]');
    if (!race) return;
    const id = event.target.closest?.('[data-line]')?.dataset.line;
    const lines = [...race.querySelectorAll('.plot-line')];
    for (const line of lines) line.classList.toggle('is-traced', line.dataset.line === id);
    race.classList.toggle('is-tracing', lines.some(line => line.dataset.line === id));
});

for (const time of document.querySelectorAll('[data-local-time]')) {
    const date = new Date(time.dateTime);
    if (!isNaN(date)) time.textContent = date.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
}

// Bring the current stat into view inside its list, without moving the page.
const list = document.querySelector('.picker');
const current = list?.querySelector('[aria-current]');
if (current) list.scrollTop = current.offsetTop - list.offsetTop - list.clientHeight / 3;
