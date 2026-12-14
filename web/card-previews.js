'use strict';

const cardPreviews = (() => {
  const cards = new Map();
  const players = new Map();
  const labels = {loading: '载入中', playing: '循环中', waiting: '缓冲中', paused: '已暂停', error: '预览未载入'};
  const toggle = document.getElementById('togglePreviews');
  const sourceStarts = new Set();
  let paused = false;
  let scheduled = false;

  function status(card, value) {
    if (card.tile.dataset.playback === value) return;
    card.tile.dataset.playback = value;
    card.badge.textContent = labels[value] || '';
    card.badge.hidden = !labels[value];
  }

  function release(card) {
    clearTimeout(card.timer);
    sourceStarts.delete(card);
    const media = card.media;
    if (!media) return;
    card.media = null;
    if (media instanceof HTMLIFrameElement) players.delete(media.contentWindow);
    if (media instanceof HTMLVideoElement) {
      media.pause();
      media.removeAttribute('src');
      media.load();
    }
    media.remove();
  }

  function requestUpdate() {
    if (scheduled) return;
    scheduled = true;
    queueMicrotask(update);
  }

  function open(card) {
    const {type, url} = card.source;
    const node = document.createElement({video: 'video', image: 'img', player: 'iframe'}[type]);
    card.media = node;
    node.className = 'inline-preview';
    node.setAttribute('aria-hidden', 'true');
    node.tabIndex = -1;
    const changed = state => {
      if (card.media !== node) return;
      if (state === 'error') {
        card.failed = true;
        release(card);
      } else if (state === 'playing') {
        clearTimeout(card.timer);
        sourceStarts.delete(card);
        node.classList.add('has-frame');
      }
      status(card, state);
      if (state !== 'waiting') requestUpdate();
    };
    node.onerror = () => changed('error');
    status(card, 'loading');
    if (type === 'player') {
      sourceStarts.add(card);
      card.timer = setTimeout(() => changed('error'), 60000);
      const src = new URL(url, location.href);
      src.searchParams.set('card', '1');
      node.setAttribute('sandbox', 'allow-scripts');
      node.setAttribute('allow', 'autoplay');
      node.title = '动效小窗';
      node.src = src.href;
      card.tile.append(node);
      players.set(node.contentWindow, changed);
      return;
    }
    if (type === 'video') {
      node.defaultMuted = node.muted = true;
      node.loop = node.autoplay = node.playsInline = true;
      node.disablePictureInPicture = true;
      node.onplaying = () => changed('playing');
      node.onwaiting = () => changed('waiting');
    } else {
      node.alt = '';
      node.onload = () => changed('playing');
    }
    node.src = url;
    card.tile.append(node);
    if (type === 'video') node.play().catch(() => changed('error'));
  }

  function update() {
    scheduled = false;
    const covered = document.hidden || document.querySelector('dialog[open]');
    for (const card of cards.values()) {
      if (!card.visible || covered || paused) {
        release(card);
        status(card, card.visible && paused ? 'paused' : '');
        card.failed = false;
      }
    }
    if (covered || paused) return;
    for (const card of cards.values()) {
      if (!card.visible || card.media || card.failed) continue;
      if (card.source.type === 'player' && sourceStarts.size >= 3) {
        status(card, 'loading');
        continue;
      }
      open(card);
    }
  }

  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      const card = cards.get(entry.target);
      if (card) card.visible = entry.isIntersecting && entry.intersectionRatio > 0;
    }
    requestUpdate();
  }, {threshold: [0, 0.01]});

  function forget(tile) {
    const card = cards.get(tile);
    if (!card) return;
    observer.unobserve(tile);
    release(card);
    card.badge.remove();
    delete tile.dataset.playback;
    cards.delete(tile);
  }
  function watch(tile, source) {
    forget(tile);
    if (!source) return;
    const badge = document.createElement('span');
    badge.className = 'preview-state';
    badge.hidden = true;
    tile.append(badge);
    cards.set(tile, {tile, source, badge, visible: false});
    observer.observe(tile);
  }
  window.addEventListener('message', e => {
    if (e.data?.kind === 'motion-card' && ['playing', 'waiting', 'error'].includes(e.data.state)) {
      players.get(e.source)?.(e.data.state);
    }
  });
  document.addEventListener('visibilitychange', requestUpdate);
  const dialogs = new MutationObserver(requestUpdate);
  document.querySelectorAll('dialog').forEach(d => dialogs.observe(d, {attributes: true, attributeFilter: ['open']}));
  toggle.onclick = () => {
    paused = !paused;
    toggle.textContent = paused ? '继续小窗播放' : '暂停小窗播放';
    toggle.setAttribute('aria-pressed', String(paused));
    requestUpdate();
  };
  return {
    watch,
    clear(container) {
      for (const tile of cards.keys()) if (container.contains(tile)) forget(tile);
      requestUpdate();
    },
  };
})();
