const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

export function workspaceMarkup(scope,csrf) {
  return `<section id="workspace-files" aria-label="服务器文件与预览" data-session="${esc(scope.session)}" data-csrf="${esc(csrf)}">
  <header class="workspace-heading"><strong>文件与预览</strong><button id="files-collapse" type="button" aria-label="收起文件面板">收起</button></header>
  <form id="windows-runtime" hidden>
    <label>计算环境<select id="windows-runtime-mode" name="mode"><option value="native">Windows 原生</option><option value="wsl2">WSL2 · Ubuntu 24.04 LTS</option></select></label>
    <div id="windows-wsl-options" hidden><label>Ubuntu 发行版<select id="windows-wsl-distribution" name="distribution"></select></label><label>Linux 用户（留空使用发行版默认用户）<input id="windows-wsl-user" name="user" placeholder="普通用户，不能使用 root" autocomplete="off"></label><p class="workspace-note">首次使用请先按 <a href="https://github.com/randomnamec/ds-science/blob/main/packages/dsh-science-workbench/docs/WSL2.zh-CN.md" target="_blank" rel="noopener noreferrer">WSL2 使用指南</a>准备 Ubuntu 环境。</p></div>
    <button type="submit" id="windows-runtime-save">使用此环境</button><p id="windows-runtime-status" class="workspace-note" role="status"></p>
  </form>
  <div class="workspace-toolbar"><label for="file-source">服务器</label><select id="file-source"><option value="local">工作区</option></select><button id="file-refresh" type="button" aria-label="刷新目录">↻</button><button id="connection-toggle" type="button">添加连接</button></div>
  <form id="workspace-connection" hidden>
    <label>连接类型<select name="type"><option value="ssh">SSH 服务器</option><option value="bridge">Colab / HTTPS 桥接</option></select></label>
    <div data-connection-type="ssh"><label>服务器<input name="host" placeholder="server.example.com" autocomplete="off"></label><div class="workspace-row"><label>用户<input name="user" placeholder="用户名" autocomplete="off"></label><label>端口<input name="port" type="number" min="1" max="65535" value="22"></label></div><label>远端目录<input name="root" value="/"></label><label>服务器上的私钥路径（可选）<input name="identity" placeholder="/home/user/.ssh/id_ed25519" autocomplete="off"></label><p class="workspace-note">支持密钥、SSH agent 和终端内密码登录。新主机需先在服务器的 known_hosts 登记指纹。</p></div>
    <div data-connection-type="bridge" hidden><label>桥接地址<input name="url" type="url" placeholder="https://your-tunnel.example.com" autocomplete="off"></label><label>连接令牌<input name="token" type="password" autocomplete="off"></label><p class="workspace-note">在 Colab 中运行<a href="/science/workspace/colab.ipynb" download>连接 Notebook</a>，通过自己的 HTTPS 隧道转发端口，再填写地址与令牌。</p></div>
    <button type="submit">添加连接</button><button id="connection-disconnect" type="button">移除当前连接</button>
  </form>
  <form id="file-path-form" class="workspace-toolbar"><button id="file-parent" type="button" aria-label="上一级目录">↑</button><input id="file-path" aria-label="当前目录，相对于服务器根目录" placeholder="相对目录"><button type="submit">前往</button></form>
  <p id="file-root" class="workspace-note"></p><p id="file-status" role="status" aria-live="polite"></p>
  <div id="file-list" role="list" aria-label="文件目录"></div><button id="file-more" type="button" hidden>加载更多</button>
  <section id="file-preview" aria-label="文件预览"><header class="workspace-heading"><strong id="preview-name">选择文件以预览</strong><a id="file-download" hidden>下载</a></header><div id="preview-content"><p class="workspace-note">图片 · PDF · 文本 · CSV / TSV · JSON · Notebook</p></div></section>
  </section><button id="files-expand" class="workspace-floating" type="button" hidden>文件</button>
  <section id="workspace-terminal" aria-label="交互终端">
    <div id="terminal-resize" role="separator" aria-label="调整终端高度" aria-orientation="horizontal" tabindex="0"></div>
    <header class="workspace-heading"><strong>Terminal</strong><select id="terminal-sessions" aria-label="终端会话"><option value="">尚未连接</option></select><button id="terminal-open" type="button">连接当前服务器</button><button id="terminal-interrupt" type="button">Ctrl+C</button><button id="terminal-clear" type="button">清屏</button><button id="terminal-close" type="button">断开</button><button id="terminal-collapse" type="button" aria-label="折叠终端">折叠</button></header>
    <p id="terminal-status" role="status" aria-live="polite">点击连接打开交互终端。切换文件服务器后，可建立另一个终端。</p><div id="terminal-screen"></div>
  </section>`;
}

export function workspaceAssets(nonce) {
  return `<link rel="stylesheet" href="/science/workspace/xterm.css"><link rel="stylesheet" href="/science/workspace/workspace.css"><script nonce="${nonce}" src="/science/workspace/xterm.js"></script><script nonce="${nonce}" src="/science/workspace/addon-fit.js"></script><script nonce="${nonce}" src="/science/workspace/pdf-loader.js"></script><script nonce="${nonce}" src="/science/workspace/theme.js" defer></script><script nonce="${nonce}" src="/science/workspace/client.js" defer></script>`;
}
