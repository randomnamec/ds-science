import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync, readFileSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';

// Exercise the shipped R UI under the desktop subprocess's ASCII locale. No
// server, control-channel request, scientific computation or package install.
test('image editor renders Chinese labels in a sanitized C locale', {
  skip: !process.env.SCIENCE_TEST_RSCRIPT && 'Set SCIENCE_TEST_RSCRIPT to a verified Rscript with Shiny installed',
}, () => {
  const root = mkdtempSync(join(tmpdir(), 'science-shiny-encoding-'));
  try {
    const source = readFileSync(new URL('../../packages/dsh-science-workbench/shiny/image-app.R', import.meta.url), 'utf8');
    const uiOnly = source.replace(/^runApp\(shinyApp\(ui,server\).*$/m,
      "cat(htmltools::renderTags(ui)$html); cat(as.character(htmltools::tags$p(jsonlite::fromJSON('{\"note\":\"将说明移到图外\"}')$note)))");
    assert.notEqual(uiOnly, source);
    const file = join(root, 'image-ui.R');
    writeFileSync(file, uiOnly);
    const html = execFileSync(process.env.SCIENCE_TEST_RSCRIPT, ['--vanilla', file], {
      env: {...process.env, LANG: 'C', LC_ALL: 'C', SCIENCE_SHINY_SECRET: 'test-only-ui-no-server'},
      encoding: 'utf8', timeout: 20000, maxBuffer: 2 * 1024 * 1024,
    });
    assert.ok(html.includes('当前图片 · Shiny 实时修图'));
    assert.ok(html.includes('曲线颜色（十六进制）'));
    assert.ok(html.includes('通过 DeepSeek 在 SSH 上生成新版本'));
    assert.ok(html.includes('将说明移到图外'), 'dynamic JSON annotation labels also retain Unicode');
    assert.doesNotMatch(html, /&lt;e[0-9a-f]&gt;/i);
  } finally { rmSync(root, {recursive: true, force: true}); }
});
