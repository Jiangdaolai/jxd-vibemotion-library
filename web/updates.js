'use strict';

// 检查只读取公开版本。只有用户点「确认更新」才请求本机服务写入。
(() => {
  const check = $('#checkUpdates');
  const notice = $('#updateNotice');
  const laterKey = 'motionUpdateLater';
  const hour = 3600000;
  let busy = false;

  function show(title, message, ...buttons) {
    const text = el('div');
    text.append(el('strong', title), el('p', message));
    const actions = el('div', '', 'actions');
    actions.append(...buttons);
    notice.replaceChildren(text, actions);
    notice.hidden = false;
  }

  function dismiss() { notice.hidden = true; }

  function restart() {
    show('更新已就绪', '请关闭本页，重新启动素材库以使用新版本。', btn('知道了', dismiss));
  }

  async function install(info) {
    if (busy) return;
    busy = check.disabled = true;
    show('正在更新公开版', '下载完成前，请保持本页打开。');
    try {
      await post('/api/updates', {confirm:true, latest:info.latest});
      restart();
    } catch (err) {
      show('更新未完成', err.message, link('下载新版压缩包', info.downloadUrl), btn('关闭', dismiss));
    } finally {
      busy = check.disabled = false;
    }
  }

  function offer(info, manual) {
    try {
      const later = JSON.parse(localStorage.getItem(laterKey));
      if (!manual && later?.revision === info.latest && later.until > Date.now()) return;
    } catch { /* 禁用本地存储时仍可检查。 */ }
    const later = btn('稍后提醒', () => {
      dismiss();
      try {
        localStorage.setItem(laterKey, JSON.stringify({revision:info.latest, until:Date.now()+24*hour}));
      } catch { /* 本页仍可关闭提示。 */ }
    });
    const details = link('查看改动', info.detailsUrl);
    const version = info.latestVersion || info.latest.slice(0, 7);
    if (info.canApply) {
      show('发现新版，是否更新？', '当前版本 ' + info.currentVersion + '，新提交 ' + version + '。更新后需重新启动素材库。',
           details, later, btn('确认更新', () => install(info), 'primary'));
    } else {
      const download = link('下载新版', info.downloadUrl);
      download.className = 'primary';
      show('发现新版，是否下载？', '当前版本 ' + info.currentVersion + '，新版 ' + version + '。' + info.reason,
           details, later, download);
    }
  }

  async function look(manual) {
    if (busy) return;
    busy = check.disabled = true;
    if (manual) {
      check.textContent = '检查中…';
    }
    try {
      const info = await api('/api/updates' + (manual ? '?refresh=1' : ''));
      if (info.status === 'available') offer(info, manual);
      else if (info.status === 'restart') restart();
      else {
        dismiss();
        if (manual) toast('当前已是最新版 ' + info.currentVersion);
      }
    } catch (err) {
      if (manual) toast(err.message);
    } finally {
      busy = check.disabled = false;
      check.textContent = '检查更新';
    }
  }

  check.onclick = () => look(true);
  look(false);
  setInterval(() => look(false), 6*hour);
})();
