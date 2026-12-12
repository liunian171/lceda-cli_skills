#!/usr/bin/env python3
"""
postprocess.py —— 把 .epro2 整包拆成「可 diff 的 per-document 文本」

为什么不在 EDA 里逐文档导源数据：
    sys_FileManager.getDocumentSource(uuid) 实测**忽略 uuid**，两次调用都返回同一个
    SCH_PAGE（两份 191KB 内容只有 client/updateTime 不同）。见 playbook P26。
    唯一可信的完整来源是 getProjectFileByProjectUuid → .epro2。

.epro2 = zip，内含 project2.json + <工程名>.epru + IMAGE/
.epru  = 多个 JSON 用 "||" 拼接的纯文本；分隔符不规则，用**括号平衡扫描**最稳。

输出结构：
    outdir/
      manifest.json          工程信息 + 每个文档的对象数 / sha256
      docs/<docType>-<uuid8>.jsonl   每行一个对象（图元级，git diff 可定位）
      docs/<docType>-<uuid8>.meta.json  文档头（docHead）

用法: python scripts/backup/postprocess.py <epro2> <outdir>
"""
import json
import os
import hashlib
import sys
import zipfile


def split_objects(text):
    """括号平衡扫描：按 {} / [] 深度切分，跳过字符串内的括号与转义。"""
    objs, depth, start, in_str, esc = [], 0, None, False, False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in '{[':
            if depth == 0:
                start = i
            depth += 1
        elif ch in '}]':
            depth -= 1
            if depth == 0 and start is not None:
                objs.append(text[start:i + 1])
                start = None
    return objs


def main(epro2, outdir):
    z = zipfile.ZipFile(epro2)
    names = z.namelist()
    project_meta = {}
    if 'project2.json' in names:
        project_meta = json.loads(z.read('project2.json').decode('utf-8'))

    epru_name = next((n for n in names if n.lower().endswith('.epru')), None)
    if not epru_name:
        raise SystemExit('NOT_FOUND: .epru in ' + epro2)
    raw = z.read(epru_name).decode('utf-8', errors='ignore')

    objs = split_objects(raw)
    parsed = []
    for o in objs:
        try:
            parsed.append(json.loads(o))
        except Exception:
            parsed.append({'_unparsed': o[:120]})

    # 按文档切段：.epru 的结构是「DOCHEAD → 文档头(docType+uuid) → 该文档的全部对象」，
    # 图元对象本身没有 uuid，只能靠「文档头」划分归属。
    docs = []          # [{key, head, items}]
    cur = None
    preamble = []
    for p in parsed:
        if p.get('docType'):
            dt = str(p['docType'])
            uid = p.get('uuid') or ''
            if dt.isdigit():
                # 子文档的 docType 就是数字（层 / 子页），全部合进 _numeric，
                # 否则会散成几十个 2-misc-N 碎文件，diff 也没法看
                tgt = next((d for d in docs if d['key'] == '_numeric'), None)
                if tgt is None:
                    tgt = {'key': '_numeric', 'head': None, 'items': []}
                    docs.append(tgt)
                tgt['items'].append(p)
                cur = tgt
                continue
            key = f"{dt}-{uid[:8]}" if uid else f"{dt}-misc"
            base_key, n = key, 2
            existing = {d['key'] for d in docs}
            while key in existing:
                key = f'{base_key}-{n}'
                n += 1
            cur = {'key': key, 'head': p, 'items': []}
            docs.append(cur)
            continue
        if p.get('type') == 'DOCHEAD':
            continue        # 分隔标记，不单独成文
        if cur is None:
            preamble.append(p)
        else:
            cur['items'].append(p)

    groups = {d['key']: d['items'] for d in docs}
    if preamble:
        groups['_preamble'] = preamble

    os.makedirs(os.path.join(outdir, 'docs'), exist_ok=True)
    manifest = {'source': os.path.basename(epro2), 'project': project_meta,
                'epru': epru_name, 'epruBytes': len(raw), 'objectCount': len(parsed),
                'documentCount': len(docs), 'docs': {}}

    # 文档头单独落到 .head.json，便于一眼看出这是什么文档
    for d in docs:
        hp = os.path.join(outdir, 'docs', d['key'] + '.head.json')
        with open(hp, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(d['head'], f, ensure_ascii=False, indent=2, sort_keys=True)

    for key, items in sorted(groups.items()):
        path = os.path.join(outdir, 'docs', key + '.jsonl')
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            for it in items:
                f.write(json.dumps(it, ensure_ascii=False, sort_keys=True) + '\n')
        blob = open(path, 'rb').read()
        manifest['docs'][key] = {'objects': len(items), 'bytes': len(blob),
                                 'sha256': hashlib.sha256(blob).hexdigest()[:16]}

    with open(os.path.join(outdir, 'manifest.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2, sort_keys=True)

    print(f'objects   : {len(parsed)}')
    print(f'documents : {len(groups)}')
    for k, v in sorted(manifest['docs'].items(), key=lambda kv: -kv[1]['objects'])[:15]:
        print(f'  {k:34} {v["objects"]:>5} obj  {v["bytes"]:>8} B')
    print(f'manifest  : {os.path.join(outdir, "manifest.json")}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
