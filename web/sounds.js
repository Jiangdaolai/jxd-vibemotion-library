'use strict';

// 共用一个列表播放器。外站记录只呈现链接，浏览和筛选不会请求远程媒体。
let soundPanel, soundPlayer, soundCaption, soundSites, soundRelated;
let soundTurn = 0;
let discoveryStatus, discoveryKey = '', discoveryTurn = 0;

function updateSoundButtons() {
  document.querySelectorAll('[data-sound-play]').forEach(button => {
    const active = soundPlayer?.dataset.asset === button.dataset.soundPlay;
    const playing = active && !soundPlayer.paused;
    button.textContent = playing ? '暂停' : '试听';
    button.setAttribute('aria-pressed', String(Boolean(playing)));
    button.setAttribute('aria-label', button.textContent + ' ' + button.dataset.title);
    button.closest('.soundCard')?.classList.toggle('listening', Boolean(active));
  });
}

function stopSound() {
  if (!soundPlayer || !soundPlayer.dataset.asset) return;
  ++soundTurn;
  soundPlayer.pause();
  delete soundPlayer.dataset.asset;
  soundPlayer.removeAttribute('src');
  soundPlayer.load();
  soundPlayer.parentElement.hidden = true;
  updateSoundButtons();
}

function soundSection(active) {
  if (!active) {
    stopSound();
    if (soundPanel) soundPanel.hidden = true;
    return;
  }
  if (!soundPanel) {
    soundPanel = el('section', null, 'soundPanel');
    soundPanel.id = 'soundPanel';
    soundPanel.setAttribute('aria-label', '音效试听与来源');
    soundSites = el('div', null, 'soundSites');
    discoveryStatus = el('div', null, 'soundDiscovery');
    discoveryStatus.setAttribute('role', 'status');
    discoveryStatus.hidden = true;
    const now = el('div', null, 'soundNow');
    now.hidden = true;
    soundCaption = el('strong');
    soundCaption.setAttribute('aria-live', 'polite');
    soundPlayer = el('audio');
    soundPlayer.controls = true;
    soundPlayer.preload = 'none';
    soundPlayer.setAttribute('aria-label', '当前音效播放器');
    for (const event of ['play', 'pause', 'ended']) soundPlayer.addEventListener(event, updateSoundButtons);
    soundPlayer.addEventListener('error', () => {
      if (soundPlayer.dataset.asset) soundCaption.textContent = '原件未能播放，可在详情中核对来源。';
    });
    now.append(soundCaption, soundPlayer);
    soundPanel.append(soundSites, discoveryStatus, now);
    $('#resourceMatches').before(soundPanel);
  }
  soundPanel.hidden = false;
}

function soundLinks(links) {
  if (!soundSites) return;
  soundSites.replaceChildren();
  if (links.length) {
    soundSites.append(el('span', '原站索引'));
    for (const site of links) soundSites.append(link(site.label + ' ↗', site.url));
  }
  for (const message of stats.soundIndexWarnings || []) soundSites.append(el('span', message));
  soundSites.hidden = !soundSites.childElementCount;
}

// 输入时只查本机索引。外部服务只接收用户点击联网检索时的搜索词。
function prepareSoundDiscovery(filters) {
  const {kind:section, origin, q, status} = filters;
  const enabled = section === 'sound' && ['', 'pixabay'].includes(origin) &&
    ['', 'indexed'].includes(status) && q.length >= 1 && q.length <= 160 &&
    !/^(?:音效|声音|拟音|试听|sound effects?|sfx|(?:fs|mk|px|kn|local):.*|sfx-.*)$/i.test(q);
  const key = enabled ? JSON.stringify(filters) : '';
  if (key === discoveryKey) return;
  discoveryKey = key;
  const turn = ++discoveryTurn;
  if (!discoveryStatus) return;
  discoveryStatus.hidden = !enabled;
  discoveryStatus.replaceChildren();
  if (!enabled) return;
  const current = () => turn === discoveryTurn && kind === 'sound' && $('#q').value.trim() === q;
  const message = el('span', '点击后将搜索词发送给 Exa（网页检索服务），查找 Pixabay（免版税音效站）的单条作品。');
  const search = btn('联网检索音效', async () => {
    if (!current()) return;
    search.disabled = true;
    message.textContent = '正在查询免版税音效站的单条作品…';
    try {
      const reply = await post('/api/pixabay-search', {q});
      if (!current()) return;
      const count = reply.keys.length;
      message.textContent = count ? '联网检索返回 ' + count + ' 条作品，已按当前筛选条件合并。' : '联网检索未返回匹配的单条作品。';
      if (!count) return;
      const updated = await api('/api/stats');
      if (!current()) return;
      updateStats(updated);
      initNav();
      for (const [id, options] of [['cat', stats.categories.sound], ['tag', stats.tags.sound]]) {
        const field = $('#'+id), value = field.value;
        select(field, options.map(x => [x, stats.facetLabels[x] || x]), id === 'cat' ? '全部分类' : '全部标签');
        field.value = value;
      }
      await load(false, Math.max(24, Math.min(80, items.length)));
    } catch (error) {
      if (!current()) return;
      message.textContent = '联网检索暂不可用。' + error.message;
      search.textContent = '重试联网检索';
    } finally {
      search.disabled = false;
    }
  });
  discoveryStatus.append(message, search);
}

async function playSound(asset) {
  const turn = ++soundTurn;
  soundPlayer.parentElement.hidden = false;
  if (soundPlayer.dataset.asset === asset.id && !soundPlayer.paused) {
    soundPlayer.pause();
    return;
  }
  if (soundPlayer.dataset.asset !== asset.id) {
    soundPlayer.pause();
    soundPlayer.dataset.asset = asset.id;
    soundPlayer.src = asset.preview;
  }
  soundCaption.textContent = asset.title;
  try {
    await soundPlayer.play();
  } catch (error) {
    if (turn === soundTurn && error.name !== 'AbortError') {
      soundCaption.textContent = '原件未能播放，可在详情中核对来源。';
    }
  }
  updateSoundButtons();
}

function soundCard(asset) {
  const row = el('article', null, 'soundCard');
  const text = el('div', null, 'soundCardText');
  const title = btn(asset.title, () => openAsset(asset.id), 'soundTitle');
  const source = origins[asset.origin] || asset.origin;
  const meta = [asset.categoryLabel, source, asset.licenseLabel];
  if (asset.durationSec) meta.push(asset.durationSec.toLocaleString('zh-CN', {maximumFractionDigits: 2}) + ' 秒');
  if (asset.adoptions > 0) meta.push('已采用 ' + asset.adoptions + ' 次');
  text.append(title, el('small', meta.join(' · ')));
  const action = el('div', null, 'soundActions');
  if (asset.preview) {
    const button = btn('试听', () => playSound(asset), 'soundPlay');
    button.dataset.soundPlay = asset.id;
    button.dataset.title = asset.title;
    button.setAttribute('aria-label', '试听 ' + asset.title);
    button.setAttribute('aria-pressed', 'false');
    action.append(button);
  } else if (asset.remotePreview || asset.url) {
    const label = asset.origin === 'pixabay' ? '原站试听 ↗' : asset.remotePreview ? '原站试听 ↗' : '来源页 ↗';
    action.append(link(label, asset.remotePreview || asset.url));
  } else {
    action.append(el('small', '原件待接入'));
  }
  row.append(text, action);
  return row;
}

function soundStage(box, asset) {
  if (asset.preview) {
    const audio = el('audio');
    audio.controls = true;
    audio.preload = 'none';
    audio.src = asset.preview;
    audio.setAttribute('aria-label', '试听 ' + asset.title);
    box.append(audio);
    return;
  }
  if (asset.remotePreview) box.append(link('在原站试听 ↗', asset.remotePreview));
  if (asset.url) box.append(link(asset.origin === 'pixabay' ? '到原站试听或取原件 ↗' : '打开来源索引 ↗', asset.url));
  if (!asset.remotePreview && !asset.url) box.append(el('p', '本地原件暂未接入。'));
}

function soundPane(pane, asset, which) {
  if (which === 'code') {
    sub(pane, '来源与许可');
    if (asset.author) pane.append(el('p', '作者　' + asset.author));
    pane.append(asset.licenseUrl ? link(asset.licenseLabel + ' · 许可原文 ↗', asset.licenseUrl) : el('p', asset.licenseLabel));
    if (asset.credit) pane.append(el('p', asset.credit));
    if (asset.url) pane.append(link('打开素材来源 ↗', asset.url));
    if (asset.mediaPath) pane.append(el('code', asset.mediaPath, 'resourcePath'));
    return;
  }
  sub(pane, '制作引用');
  pane.append(el('code', asset.sourceKey, 'resourcePath'),
    btn('复制音效编号', () => copy(asset.sourceKey), 'primary'),
    btn('复制引用配置', () => copy(json(view.config))));
  if (asset.adoptions > 0 || asset.decisions?.adopted > 0) {
    const cnt = asset.adoptions || asset.decisions?.adopted || 0;
    pane.append(el('p', '采用次数　已采用 ' + cnt + ' 次'));
  }
  if (asset.tagLabels?.length) {
    const tags = el('div', null, 'tagList');
    for (const tag of asset.tagLabels) tags.append(el('span', tag));
    pane.append(tags);
  }
}

async function relatedSounds(query, generation) {
  if (!soundRelated) {
    soundRelated = el('div', null, 'resourceMatches');
    soundRelated.id = 'soundMatches';
    $('#resourceMatches').after(soundRelated);
  }
  soundRelated.replaceChildren();
  soundRelated.hidden = true;
  if (!query) return;
  try {
    const rows = await api('/api/search?' + new URLSearchParams({kind:'sound', q:query, limit:1}));
    if (generation !== request || !rows.total) return;
    soundRelated.append(btn('音效试听 · 查看 ' + rows.total + ' 项', () => switchKind('sound', {q:query}), 'resourceMatchesTitle'));
    soundRelated.hidden = false;
  } catch {
    if (generation !== request) return;
    soundRelated.append(btn('进入音效试听区', () => switchKind('sound', {q:query})));
    soundRelated.hidden = false;
  }
}
