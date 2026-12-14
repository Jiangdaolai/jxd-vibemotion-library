'use strict';
{
  let state = '';
  const report = next => {
    if (next === state) return;
    state = next;
    parent.postMessage({kind: 'motion-card', state}, '*');
  };
  window.attachCardPlayer = player => {
    if (!player) return;
    player.addEventListener('frameupdate', () => {
      if (state !== 'playing' && player.isPlaying() && document.querySelector('[data-motion-scene]')) report('playing');
    });
    player.addEventListener('waiting', () => report('waiting'));
    player.addEventListener('error', () => report('error'));
  };
  const error = document.getElementById('error');
  new MutationObserver(() => { if (error.textContent) report('error'); }).observe(error, {childList: true, subtree: true});
  window.addEventListener('error', e => { if (e.target instanceof HTMLScriptElement) report('error'); }, true);
  document.addEventListener('play', e => {
    if (e.target instanceof HTMLMediaElement) e.target.muted = true;
  }, true);
}
