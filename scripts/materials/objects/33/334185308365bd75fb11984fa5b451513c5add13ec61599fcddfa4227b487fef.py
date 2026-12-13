"""Generate script indexes from the explicit runtime manifest."""
import argparse
import json
import re
from pathlib import Path
KINDS = {'shared', 'extract', 'unpack', 'library', 'data'}

def read(path):
    return Path(path).read_text(encoding='utf-8-sig')

def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + '\n', encoding='utf-8', newline='\n')

def esc(value):
    value = re.sub('[\\x00-\\x1f\\x7f-\\x9f]', lambda m: '\\x%02x' % ord(m[0]), value)
    return value.replace('|', '\\|').replace('`', '')

def load_manifest(scripts):
    manifest = json.loads(read(Path(scripts) / 'manifest.json'))
    if manifest.get('schema') != 1:
        raise ValueError('Unsupported runtime manifest schema')
    files = manifest['files']
    for relative, item in files.items():
        path = Path(relative)
        if path.is_absolute() or '..' in path.parts or '\\' in relative:
            raise ValueError('Invalid runtime path: ' + relative)
        if item['kind'] not in KINDS or not item['scope'] or '待确认' in item['scope']:
            raise ValueError('Unclassified runtime file: ' + relative)
        for dependency in item.get('dependencies', []):
            if dependency not in files:
                raise ValueError('Missing dependency: ' + relative + ' -> ' + dependency)
    return files

def generate(engines_dir, scripts_dir, out_path, records_dir=None, reports_dir=None):
    scripts = Path(scripts_dir)
    files = load_manifest(scripts)
    missing = [name for name in files if not (scripts / name).is_file()]
    if missing:
        raise ValueError('Missing runtime files: ' + ', '.join(missing))
    entries = {name: item for name, item in files.items() if item['kind'] in {'shared', 'extract', 'unpack'}}
    engines = {}
    for path in sorted(Path(engines_dir).rglob('*.md')):
        if path.name == 'index.md':
            continue
        slug = path.relative_to(engines_dir).with_suffix('').as_posix()
        title = next((line[2:].strip() for line in read(path).splitlines() if line.startswith('# ')), slug)
        engines[slug] = title
    formats = {name: set(item.get('formats', [])) & engines.keys() for name, item in files.items()}
    for _ in range(len(files)):
        changed = False
        for name, item in files.items():
            expanded = formats[name] | set().union(*(formats[d] for d in item.get('dependencies', [])))
            if expanded != formats[name]:
                formats[name] = expanded
                changed = True
        if not changed:
            break
    role = {'shared': '通用', 'extract': '最终文本提取', 'unpack': '解包'}

    def format_cell(name, prefix='../references/engines/'):
        return ' · '.join(('[%s](%s%s.md)' % (slug, prefix, slug) for slug in sorted(formats[name]))) or '—'
    index = ['# 通用脚本', '', '保留通用工具及共通解析库。参数以帮助或实现为准。', '作品专用入口见 [works.md](works.md)，按格式选择见 [by-engine.md](by-engine.md)，必要解析依赖见 [_lib/index.md](_lib/index.md)。', '', '| 脚本 | 适用范围 | 用途 | 关联格式 |', '|---|---|---|---|']
    for name, item in sorted(entries.items()):
        if item['kind'] == 'shared':
            index.append('| [%s](%s) | 通用 | %s | %s |' % (name, name, esc(item['description']), format_cell(name)))
    write(scripts / 'index.md', '\n'.join(index))
    works = ['# 作品专用脚本', '', '仅收录解包和最终文本提取入口。适用作品及平台按已确认记录标注；运行前核对资源版本和参数。', '通用工具见 [index.md](index.md)，按格式选择见 [by-engine.md](by-engine.md)，必要解析依赖见 [_lib/index.md](_lib/index.md)。', '']
    for kind in ('unpack', 'extract'):
        names = sorted((name for name, item in entries.items() if item['kind'] == kind))
        works += ['## %s（%d 个）' % (role[kind], len(names)), '', '| 脚本 | 适用作品 | 用途 | 关联格式 |', '|---|---|---|---|']
        for name in names:
            item = entries[name]
            works.append('| [%s](%s) | %s | %s | %s |' % (name, name, esc(item['scope']), esc(item['description']), format_cell(name)))
        works.append('')
    write(scripts / 'works.md', '\n'.join(works))
    libraries = ['# 内部解析依赖', '', '供解包及最终提取入口调用。部分模块保留内部阶段调用接口。', '入口见 [通用脚本](../index.md)和[作品脚本](../works.md)。', '', '| 模块 | 适用范围 | 用途 | 直接调用方 |', '|---|---|---|---|']
    for name, item in sorted(files.items()):
        if item['kind'] != 'library':
            continue
        owners = sorted((r for r, m in files.items() if name in m.get('dependencies', [])))
        caller = ' · '.join(('[%s](%s)' % (r, '../' + r if not r.startswith('_lib/') else Path(r).name) for r in owners)) or '模块包'
        libraries.append('| [%s](%s) | %s | %s | %s |' % (Path(name).name, Path(name).name, esc(item['scope']), esc(item['description']), caller))
    write(scripts / '_lib/index.md', '\n'.join(libraries))
    by_engine = ['# 引擎与格式 → 脚本', '', '按容器、记录和资源版本选择实现。适用范围见 [通用脚本](index.md)和[作品专用脚本](works.md)。', '', '| 格式册 | 引擎或格式 | 关联入口 |', '|---|---|---|']
    for slug, title in sorted(engines.items()):
        names = sorted((name for name in entries if slug in formats[name]))
        linked = ' · '.join(('[%s](%s)' % (name, name) for name in names)) or '—'
        by_engine.append('| [%s](../references/engines/%s.md) | %s | %s |' % (slug, slug, esc(title), linked))
    write(out_path, '\n'.join(by_engine))
    associated = sum((bool(formats[n]) for n in entries))
    return (len(engines), associated, len(entries) - associated, sum((p.stat().st_size for p in (Path(out_path), scripts / 'index.md', scripts / 'works.md', scripts / '_lib/index.md'))))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engines', required=True)
    parser.add_argument('--scripts', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    result = generate(args.engines, args.scripts, args.out)
    print('Engine rows %d; associated %d; unassociated %d; %.1f KB' % (*result[:3], result[3] / 1024))
if __name__ == '__main__':
    main()
