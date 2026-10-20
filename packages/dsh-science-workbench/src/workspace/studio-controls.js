// Shared controls for the seven Python-hosted studios (Python and R engines).
const studioControls = (() => {
  const originalRender = render;
  const toolbar = document.createElement('section');
  toolbar.className = 'studio-render-toolbar';
  toolbar.setAttribute('aria-label', '图形预览操作');
  toolbar.innerHTML = '<button type="button" id="studio-run" class="studio-run-button" disabled>运行并预览</button>' +
    '<label class="studio-auto"><input type="checkbox" id="studio-auto" checked>自动更新</label>' +
    '<span id="studio-render-status" role="status" aria-live="polite">正在载入模板与示例数据…</span>';
  const navigation = document.querySelector('.studio-navigation') || document.querySelector('header');
  navigation.after(toolbar);
  const button = document.getElementById('studio-run');
  const automatic = document.getElementById('studio-auto');
  const status = document.getElementById('studio-render-status');
  const image = document.getElementById('live');
  const placeholder = document.createElement('div');
  placeholder.className = 'studio-preview-placeholder';
  placeholder.textContent = '载入模板后生成示例预览，也可以调整参数后点击「运行并预览」。';
  image.before(placeholder);
  image.alt = '当前参数生成的图形预览';
  image.hidden = true;
  let ready = false, running = false, queued = false, dirty = false, reveal = false;

  function fail(error) {
    image.hidden = true;
    placeholder.hidden = false;
    status.textContent = ready ? '生成失败，请检查提示后重试。' : '模板载入失败，请重试。';
    toolbar.dataset.state = 'error';
    const message = document.createElement('div');
    message.className = 'msg err';
    message.textContent = String(error?.message || error || '未能生成图片');
    document.getElementById('msgs').replaceChildren(message);
    placeholder.textContent = '预览未生成。请检查错误提示后点击「运行并预览」重试。';
    if (!ready) {
      button.disabled = false;
      button.textContent = '重试载入';
    }
  }

  render = async function() {
    clearTimeout(timer);
    ready = true;
    if (running) { queued = true; return; }
    running = true;
    button.disabled = true;
    button.textContent = '正在生成…';
    image.setAttribute('aria-busy', 'true');
    try {
      do {
        queued = false;
        dirty = false;
        toolbar.dataset.state = 'running';
        status.textContent = '正在生成图片…';
        placeholder.textContent = '正在生成图片…';
        try {
          await originalRender();
          const error = document.querySelector('#msgs .err');
          if (error) throw new Error(error.textContent);
          if (!image.getAttribute('src')?.startsWith('data:image/png;base64,')) throw new Error('未收到预览图片，请重试。');
          await image.decode();
          image.hidden = false;
          placeholder.hidden = true;
          toolbar.dataset.state = 'ready';
          status.textContent = dirty ? '参数已修改，点击「运行并预览」更新图片。' : '预览已更新，可继续调参或下载图片。';
        } catch (error) {
          // A failed engine render can clear the image source. Keep a readable
          // placeholder instead of a broken-image icon until the next success.
          if (!image.getAttribute('src')?.startsWith('data:image/png;base64,')) {
            image.hidden = true;
            placeholder.hidden = false;
          }
          fail(error);
        }
      } while (queued);
    } finally {
      running = false;
      image.setAttribute('aria-busy', 'false');
      button.disabled = false;
      button.textContent = '运行并预览';
      if (reveal) {
        reveal = false;
        image.closest('.card').scrollIntoView({behavior:'smooth', block:'start'});
      }
    }
  };

  schedule = function() {
    clearTimeout(timer);
    dirty = true;
    if (automatic.checked) timer = setTimeout(render, 350);
    else if (!running) {
      toolbar.dataset.state = 'changed';
      status.textContent = '参数已修改，点击「运行并预览」更新图片。';
    }
  };
  button.addEventListener('click', () => {
    if (!ready) {
      button.disabled = true;
      button.textContent = '正在载入…';
      status.textContent = '正在载入模板与示例数据…';
      Promise.resolve().then(init).catch(fail);
    } else {
      reveal = true;
      render();
    }
  });
  automatic.addEventListener('change', () => {
    clearTimeout(timer);
    if (automatic.checked && dirty) render();
  });
  return {fail};
})();
