"""Index a skill-installer snapshot, verifying every vendored byte against a pinned Git tree.

Build-time dependency: PyYAML. Runtime loading uses the generated JSON and Node's standard library.
This never runs an upstream script, installs scientific dependencies, or changes the pinned commit.
"""
from pathlib import Path
import hashlib
import json
import re
import yaml

ROOT = Path(__file__).resolve().parents[2]
VENDOR = ROOT / 'packages/dsh-science-workbench/third_party/kdense'
AUDIT = ROOT / 'audit/kdense'
COMMIT = '065b734670d7d990627dbc06a05b5a99be33f1f1'
REPOSITORY = 'https://github.com/K-Dense-AI/scientific-agent-skills'
EXCLUDED = ['docx', 'pdf', 'pptx', 'xlsx']
KEYWORDS = {
    'scanpy': '单细胞 质控 聚类 注释 差异表达 降维',
    'anndata': '单细胞 数据结构 格式 h5ad 稀疏矩阵',
    'scvi-tools': '单细胞 批次校正 整合 概率模型',
    'scvelo': '单细胞 RNA速度 轨迹',
    'bulk-rnaseq': '转录组 RNA测序 表达定量 差异表达',
    'pydeseq2': '差异表达 转录组 生物学重复 DESeq2',
    'nextflow': '工作流 生信 nf-core nfcore 流程开发 排错 Docker Slurm',
    'statistical-analysis': '统计分析 检验 效应量 假设',
    'statistical-power': '统计功效 样本量 实验设计',
    'experimental-design': '实验设计 随机 对照 重复 混杂',
    'exploratory-data-analysis': '探索性分析 数据质控 缺失 异常值',
    'literature-review': '文献检索 综述 证据 综合',
    'paper-lookup': '文献 论文 检索 查询',
    'database-lookup': '数据库 检索 查询 基因 靶点',
    'citation-management': '参考文献 引用 文献管理',
    'scientific-writing': '科研写作 论文 写作 方法 结果',
    'peer-review': '同行评审 审稿 复核 方法学',
    'scientific-critical-thinking': '批判思维 证据 方法学 审查',
    'scientific-visualization': '科研绘图 可视化 图表 出版 配色',
    'matplotlib': '绘图 图表 可视化 Python',
    'seaborn': '绘图 统计图 可视化',
    'pathway-enrichment': '通路 富集 基因集 GSEA GO',
    'biopython': '生物信息学 文件格式 序列 数据处理',
    'pysam': '测序 比对 文件处理 BAM SAM VCF',
    'pydicom': '医学影像 DICOM 元数据',
    'rdkit': '化学信息学 分子 化合物 结构',
    'research-grants': '基金 申请 标书 研究计划',
    'uncertainty-and-units': '不确定性 单位 误差 量纲',
}

tree = json.loads((AUDIT / 'upstream-tree.json').read_text())
assert tree['sha'] == COMMIT and not tree['truncated']
blobs = {item['path']: item for item in tree['tree'] if item['type'] == 'blob'}
expected_skills = {path.split('/')[1] for path in blobs if re.fullmatch(r'skills/[^/]+/SKILL.md', path)} - set(EXCLUDED)
assert {path.name for path in (VENDOR / 'skills').iterdir() if path.is_dir()} == expected_skills

license_source = AUDIT / 'preview/LICENSE.md'
assert license_source.is_file()
(VENDOR / 'LICENSE.md').write_bytes(license_source.read_bytes())

files = {}
modes = {}
for path in sorted(VENDOR.rglob('*')):
    assert not path.is_symlink(), path
    if not path.is_file() or path.name == 'index.json':
        continue
    relative = path.relative_to(VENDOR).as_posix()
    assert relative in blobs, f'Unexpected vendored file: {relative}'
    data = path.read_bytes()
    git_hash = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
    assert git_hash == blobs[relative]['sha'], f'Upstream bytes changed: {relative}'
    files[relative] = hashlib.sha256(data).hexdigest()
    modes[relative] = '0755' if blobs[relative]['mode'] == '100755' else '0644'
    assert path.stat().st_mode & 0o111 == int(modes[relative], 8) & 0o111, f'Executable mode changed: {relative}'

expected_files = {path for path in blobs if path.startswith('skills/') and path.split('/')[1] in expected_skills} | {'LICENSE.md'}
assert set(files) == expected_files, sorted(expected_files - set(files))

skills = []
for path in sorted((VENDOR / 'skills').glob('*/SKILL.md')):
    text = path.read_text()
    match = re.match(r'^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)', text)
    assert match, path
    metadata = yaml.safe_load(match[1])
    original = metadata['name']
    assert original == path.parent.name and re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', original)
    assert isinstance(metadata['description'], str) and metadata['description'].strip()
    relative = path.relative_to(VENDOR).as_posix()
    skills.append({
        'name': 'kdense-' + original, 'upstreamName': original, 'directory': path.parent.name,
        'path': relative, 'sha256': files[relative], 'description': metadata['description'].strip(),
        'keywords': KEYWORDS.get(original, ''), 'license': metadata.get('license', 'See repository LICENSE.md and bundled notices'),
        'compatibility': metadata.get('compatibility', 'Inspect SKILL.md and the selected environment before execution'),
        'invocation': {'modelInvocable': metadata.get('disable-model-invocation') is not True, 'userInvocable': metadata.get('user-invocable') is not False},
        'metadata': metadata,
    })

index = {
    'format': 'science-kdense-library/1', 'repository': REPOSITORY, 'commit': COMMIT,
    'upstreamSkillCount': len(expected_skills) + len(EXCLUDED), 'skills': skills, 'files': files, 'modes': modes,
    'excluded': [{'name': name, 'reason': 'Separate license restricts copying and redistribution; use independently installed host document tools.',
                  'licenseUrl': f'{REPOSITORY}/blob/{COMMIT}/skills/{name}/LICENSE.txt'} for name in EXCLUDED],
    'scope': 'Skills, scripts, assets and references only; scientific dependencies, MCP deployments, credentials and weights are not installed.',
}
(VENDOR / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=2, default=str) + '\n')
print(json.dumps({'status': 'PASS', 'skills': len(skills), 'files': len(files), 'commit': COMMIT, 'allBytesMatchUpstreamGitTree': True, 'excluded': EXCLUDED}))
