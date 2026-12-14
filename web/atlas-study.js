/* 同底片时滑动对照，其他图片缓慢推近。 */
window.showAtlasStudy = function (host, asset) {
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  const control = document.createElement('div');
  const toggle = document.createElement('button');
  const slider = document.createElement('input');
  const label = document.createElement('span');
  const compare = Boolean(asset.compareOriginal);
  const dialog = host.closest('dialog');
  const cycle = 6500;
  let playing = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let progress = playing ? 0 : 0.25;
  let start = 0;
  let raf = 0;
  let ready = false;

  control.className = 'studyControl';
  toggle.type = 'button';
  toggle.textContent = playing ? '暂停' : '播放';
  slider.type = 'range';
  slider.min = 0;
  slider.max = 1000;
  slider.value = Math.round(progress * 1000);
  slider.setAttribute('aria-label', '风格演示进度');
  canvas.setAttribute('aria-label', asset.title);
  label.textContent = '正在加载预览…';
  toggle.disabled = slider.disabled = true;
  control.append(toggle, slider, label);
  host.append(canvas, control);

  const image = new Image();
  const original = new Image();
  const observer = new ResizeObserver(() => { if (ready && !playing) draw(performance.now()); });
  observer.observe(canvas);
  function stop() {
    cancelAnimationFrame(raf);
    observer.disconnect();
    dialog?.removeEventListener('close', stop);
  }
  dialog?.addEventListener('close', stop, { once: true });

  function fit(picture, zoom = 1) {
    const scale = Math.min(canvas.width / picture.naturalWidth,
      canvas.height / picture.naturalHeight) * zoom;
    const w = picture.naturalWidth * scale;
    const h = picture.naturalHeight * scale;
    ctx.drawImage(picture, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h);
  }
  function draw(now) {
    if (!canvas.isConnected || (dialog && !dialog.open)) {
      stop();
      return;
    }
    const w = Math.max(1, Math.round(canvas.clientWidth * devicePixelRatio));
    const h = Math.max(1, Math.round(canvas.clientHeight * devicePixelRatio));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    if (playing) progress = Math.max(0, now - start) % cycle / cycle;
    slider.value = Math.round(progress * 1000);
    const v = 0.5 - 0.5 * Math.cos(2 * Math.PI * progress);
    ctx.fillStyle = '#111318';
    ctx.fillRect(0, 0, w, h);
    if (compare && original.naturalWidth) {
      fit(original);
      const split = w / 2 + (v - 0.5) * Math.min(w, h * image.naturalWidth / image.naturalHeight);
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, split, h);
      ctx.clip();
      fit(image);
      ctx.restore();
      ctx.fillStyle = '#fafafa';
      ctx.fillRect(split, 0, 2, h);
    } else {
      fit(image, 1 + 0.19 * v);
    }
    if (playing) raf = requestAnimationFrame(draw);
  }
  toggle.onclick = () => {
    cancelAnimationFrame(raf);
    playing = !playing;
    toggle.textContent = playing ? '暂停' : '播放';
    start = performance.now() - progress * cycle;
    draw(performance.now());
  };
  slider.oninput = () => {
    cancelAnimationFrame(raf);
    playing = false;
    progress = Number(slider.value) / 1000;
    toggle.textContent = '播放';
    draw(performance.now());
  };
  image.src = asset.poster;
  if (compare) original.src = '/web/astronaut.webp';
  Promise.all([image.decode(), compare && original.decode().catch(() => {})]).then(() => {
    if (!canvas.isConnected) return stop();
    label.textContent = compare && original.naturalWidth ? '原图与效果对照' : '局部推近';
    ready = true;
    toggle.disabled = slider.disabled = false;
    start = performance.now() - progress * cycle;
    raf = requestAnimationFrame(draw);
  }).catch(() => {
    label.textContent = '预览暂不可用，请联网后重试';
    stop();
  });
};
