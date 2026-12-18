'use strict';

function resourceCard(asset) {
  const card = btn('', () => openAsset(asset.id), 'card resourceCard');
  card.append(el('small', asset.category, 'card-meta'), el('strong', asset.title, 'card-title'));
  if (asset.category !== '素材包') card.append(el('span', asset.packTitle, 'card-meta'));
  if (asset.origin === 'objaverse') {
    const motion = asset.animationCount == null ? '动画数未标注' :
      asset.animationCount ? '含 ' + asset.animationCount + ' 段动画' : '静态模型';
    card.append(el('span', motion + ' · ' + asset.licenseLabel, 'card-meta'));
  } else if (asset.archiveEntry.member) card.append(el('code', asset.archiveEntry.member.split('/').pop()));
  if (asset.adoptions) card.append(el('small', '已采用 ' + asset.adoptions + ' 次', 'card-meta'));
  return card;
}

async function showResourceMatches(query, generation, origin='') {
  const panel = $('#resourceMatches');
  panel.hidden = true;
  panel.replaceChildren();
  if (!query) return;
  try {
    const rows = await api('/api/search?' + new URLSearchParams({kind:'resource', q:query, origin, limit:8}));
    if (generation !== request || !rows.total) return;
    panel.append(btn('模型与动作 · 查看 ' + rows.total.toLocaleString() + ' 项',
      () => switchKind('resource', {q:query,origin}), 'resourceMatchesTitle'));
    const shown = new Set();
    for (const row of rows.items) {
      if (shown.has(row.title)) continue;
      panel.append(btn(row.title, () => openAsset(row.id)));
      shown.add(row.title);
      if (shown.size === 3) break;
    }
    panel.hidden = false;
  } catch (err) {
    if (generation !== request) return;
    panel.append(btn('模型与动作读取失败 · 重试', () => showResourceMatches(query, generation, origin)));
    panel.hidden = false;
  }
}

function resourceStage(box, asset) {
  const section = el('div', null, 'resourceStage');
  if (asset.origin === 'objaverse') {
    section.append(link('打开作者的模型页面 ↗', asset.url));
    box.append(section);
    return;
  }
  if (asset.packImage) {
    const image = el('img');
    image.src = asset.packImage;
    image.alt = asset.packTitle + '的作者素材包示意图';
    image.onerror = () => image.remove();
    section.append(image);
  }
  section.append(link(asset.archiveEntry.archive.startsWith('animations/') ? '查看作者动作包预览 ↗' : '查看作者素材包预览 ↗',
                      asset.previewPage));
  box.append(section);
}

function resourcePane(pane, asset, tab) {
  if (asset.origin === 'objaverse') {
    sub(pane, tab === 'code' ? '目录来源' : '模型资料');
    pane.append(el('p','作者　' + (asset.author || '未标注')), el('code',asset.sourceUid,'resourcePath'));
    if (asset.animationCount != null) pane.append(el('p','模型自带动画　' + asset.animationCount + ' 段'));
    pane.append(asset.licenseUrl ? link(asset.licenseLabel + ' · 许可原文 ↗',asset.licenseUrl) : el('p',asset.licenseLabel));
    if (tab === 'code') {
      pane.append(el('p','目录由艾伦人工智能研究所发布。'),link('查看数据集及目录署名许可 ↗',view.config.dataset),
                  el('code',asset.source,'resourcePath'));
    } else if (asset.tagLabels?.length) {
      const tags = el('div',null,'tagList');
      for (const tag of asset.tagLabels) tags.append(el('span',tag));
      pane.append(tags);
    }
    const controls = el('div',null,'actions');
    controls.append(btn('复制模型编号',()=>copy(asset.sourceUid),'primary'),btn('复制引用资料',()=>copy(json(view.config))));
    pane.append(controls);
    return;
  }
  const entry = asset.archiveEntry;
  sub(pane, tab === 'code' ? '原始文件' : '调用素材');
  pane.append(el('p', asset.packTitle), el('code', entry.member || entry.archive, 'resourcePath'));
  if (entry.clip) pane.append(el('p', '动作片段　' + entry.clip));
  if (entry.rig) pane.append(el('p', '骨架　' + ({Rig_Medium:'Rig_Medium（中型人形）', Rig_Large:'Rig_Large（大型人形）'}[entry.rig] || entry.rig)));
  if (entry.alternatives?.length) pane.append(el('p', '同包其他格式　' + entry.alternatives.map(path => path.split('.').pop()).join('、')));
  pane.append(link('公共领域贡献许可 · 核对来源 ↗', asset.licenseUrl));
  if (asset.credit) pane.append(el('p', asset.credit));
  if (asset.url && asset.url !== asset.licenseUrl) {
    const source = el('p');
    source.append(link('打开素材来源 ↗', asset.url));
    pane.append(source);
  }
  const controls = el('div', null, 'actions');
  const status = el('p', '', 'resourcePath');
  status.setAttribute('aria-live', 'polite');
  const button = btn('拉取原始素材包', async () => {
    button.disabled = true;
    status.textContent = '正在下载并核对原始包…';
    try {
      asset.localSource = await post('/api/source-fetch/' + asset.id, {version:asset.version});
      if (current === asset) renderPane();
    } catch (err) {
      status.textContent = err.message;
      button.disabled = false;
    }
  }, 'primary');
  if (asset.localSource) {
    status.textContent = asset.localSource.sourcePath;
    controls.append(btn('复制本地路径', () => copy(asset.localSource.sourcePath), 'primary'));
  } else {
    controls.append(button);
    status.textContent = '本包 ' + (asset.packBytes / 1000000).toFixed(1) + ' 兆字节，随包保留贴图、依赖和许可。';
  }
  controls.append(btn('复制调用配置', () => copy(json(asset.localSource || view.config))));
  pane.append(controls, status);
  if (tab === 'code') {
    sub(pane, '归档版本');
    pane.append(el('code', asset.version, 'resourcePath'), el('p', '包内许可文件'), el('code', asset.licenseFiles.join('、') || '见来源页', 'resourcePath'));
  } else if (asset.tagLabels.length) {
    const tags = el('div', null, 'tagList');
    for (const tag of asset.tagLabels) tags.append(el('span', tag));
    pane.append(tags);
  }
}
