'use strict';
const game = document.getElementById('game');
const el = id => document.getElementById(id);
let state = null, busy = false, stopped = false, connected = false;
function cardFace(card) {
    const face = document.createElement('div');
    face.className = 'face';
    const img = document.createElement('img');
    img.alt = ''; img.src = card.image_url;
    img.addEventListener('error', () => img.remove());
    const name = document.createElement('span');
    name.textContent = card.name;
    face.append(img, name);
    return face;
}
function controls() {
    const active = connected && state && state.status === 'playing' && state.my_result === 'pending';
    el('claim').disabled = !active || busy;
    el('leave').disabled = !active || busy;
    el('rematch').hidden = !(state && state.status === 'finished' && state.lobby_url && state.my_result !== 'abandoned');
    el('rematch').disabled = !connected || busy;
    el('menu').hidden = !(state && (state.status === 'finished' || state.my_result !== 'pending'));
    const called = new Set(state ? state.drawn_cards.map(c => c.id) : []);
    for (const button of el('board').querySelectorAll('button')) {
        button.disabled = !active || busy || button.dataset.marked === 'true' || !called.has(Number(button.dataset.cardId));
    }
}
function render(data) {
    state = data;
    el('status').textContent = data.status === 'playing' ? 'Connected · Game in progress' : 'Game finished';
    el('count').textContent = `${data.draw_count}/${data.total_cards} cards called`;
    const current = el('current');
    if (data.current_card && current.dataset.cardId !== String(data.current_card.id)) {
        current.replaceChildren(cardFace(data.current_card)); current.dataset.cardId = data.current_card.id;
    }
    el('history').textContent = data.drawn_cards.map(c => c.name).join(' · ');
    const board = el('board');
    if (!board.children.length) {
        for (const card of [...data.board].sort((a,b) => a.position-b.position)) {
            const button = document.createElement('button');
            button.className = 'tile'; button.dataset.cardId = card.card_id;
            button.append(cardFace(card));
            button.addEventListener('click', () => act(game.dataset.markUrl, {card_id: card.card_id}));
            board.append(button);
        }
    }
    for (const card of data.board) {
        const button = board.querySelector(`[data-card-id="${card.card_id}"]`);
        if (!button) continue;
        button.dataset.marked = String(card.is_marked);
        button.classList.toggle('marked', card.is_marked);
        button.setAttribute('aria-pressed', String(card.is_marked));
    }
    el('players').replaceChildren(...data.players.map(p => {
        const line = document.createElement('p');
        line.textContent = `${p.username}${p.user_id === data.current_user_id ? ' (you)' : ''} — ${p.marked_count}/16 · ${p.result}`;
        return line;
    }));
    el('result').textContent = data.status === 'finished' ? (data.winner ? `Winner: ${data.winner.username} — Your result: ${data.my_result}` : `Game ended — Your result: ${data.my_result}`) : '';
    controls();
}
async function request(url, options) {
    const response = await fetch(url, options);
    if (response.status === 401) { stopped = true; location.href = game.dataset.loginUrl; throw new Error('Please log in again.'); }
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
    return data;
}
async function poll() {
    if (stopped) return;
    try {
        if (!busy) { const data = await request(game.dataset.stateUrl, {cache:'no-store'}); connected = true; if (!busy) render(data); }
    } catch (error) { connected = false; el('status').textContent = error.message + ' — retrying'; controls(); }
    finally { if (!stopped) setTimeout(poll, 500); }
}
async function act(url, body) {
    if (busy || !connected) return;
    busy = true; controls();
    try {
        const data = await request(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body || {})});
        if (data.redirect_url) { stopped = true; location.href = data.redirect_url; return; }
        el('message').textContent = data.message || 'Updated.';
        render(await request(game.dataset.stateUrl, {cache:'no-store'}));
    } catch (error) { el('message').textContent = error.message; }
    finally { busy = false; controls(); }
}
el('claim').addEventListener('click', () => act(game.dataset.loteriaUrl));
el('leave').addEventListener('click', () => { if (confirm('Forfeit this game?')) act(game.dataset.abandonUrl); });
el('rematch').addEventListener('click', () => act(game.dataset.rematchUrl));
poll();
