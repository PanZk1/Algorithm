#!/usr/bin/env python3
"""全量骨架：扫描 UltraDMRG/include/qlmps 下所有函数定义（括号匹配的轻量解析），
去掉主线已经精讲过的（按 file+起始行），写 dmrg/skeleton.json：
[{file, line, sig, doc, body, cls}]  —— doc 取定义前紧邻的注释，body 取函数体前几行。
"""
import json, re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = pathlib.Path.home() / 'projects/UltraDMRG/include'
main = json.load(open(ROOT / 'mainline.json'))
seen = {(f['file'], f['start']) for f in main}

KW = {'if', 'for', 'while', 'switch', 'catch', 'return', 'sizeof', 'decltype', 'static_assert', 'alignas', 'defined'}
sig_re = re.compile(r'([~\w:<>,\s\*&\[\]=!+\-/%^|()"]*?\b([~\w:]+)\s*(?:<[^;{}]*>)?\s*\(([^;{}]*)\)\s*(?:const)?\s*(?:noexcept)?\s*(?:override)?\s*(?:final)?\s*(?:->\s*[\w:<>,\s\*&]+)?)\s*(?::[^;{}]*)?\{\s*$', re.S)

def strip_comments(src):
    # 保留行号：把注释替换成空格
    out = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), src, flags=re.S)
    out = re.sub(r'//[^\n]*', lambda m: ' ' * len(m.group(0)), out)
    out = re.sub(r'"(?:\\.|[^"\\\n])*"', lambda m: '"' + ' ' * (len(m.group(0)) - 2) + '"', out)
    return out

def doc_before(lines, i):
    doc = []
    j = i - 1
    while j >= 0 and (lines[j].strip().startswith(('//', '*', '/*', '*/')) or lines[j].strip().startswith('template')):
        s = lines[j].strip()
        if not s.startswith('template'):
            s = re.sub(r'^(/\*\*?|\*/|\*|///?)\s*', '', s).strip()
            if s and not s.startswith(('@file', 'Author', 'Creation', 'Description')): doc.append(s)
        j -= 1
    return ' '.join(reversed(doc))[:200]

res = []
for path in sorted((SRC / 'qlmps').rglob('*.h')):
    rel = str(path.relative_to(SRC))
    raw = path.read_text(encoding='utf-8', errors='replace')
    lines = raw.splitlines()
    clean = strip_comments(raw)
    cl = clean.splitlines()
    depth, cls_stack = 0, []   # (name, depth)
    i = 0
    while i < len(cl):
        line = cl[i]
        m = re.match(r'\s*(?:template\s*<.*>\s*)?(class|struct)\s+(\w+)[^;]*$', line)
        if m and '{' in ''.join(cl[i:i + 3]) and ';' not in line:
            cls_stack.append((m.group(2), depth))
        if line.rstrip().endswith('{') and depth <= 2 + len(cls_stack):
            # 往上拼出签名（最多 6 行）
            start = i
            while start > 0 and i - start < 6 and not re.search(r'[;{}]\s*$', cl[start - 1]) and cl[start - 1].strip() and not cl[start - 1].strip().startswith('#'):
                start -= 1
            text = ' '.join(x.strip() for x in cl[start:i + 1])
            mm = sig_re.search(text)
            if mm and mm.group(2).split('::')[-1] not in KW and not re.match(r'\s*(namespace|class|struct|enum|union|extern)\b', text):
                name = mm.group(2)
                ln = start + 1
                if (rel, ln) not in seen and (rel, i + 1) not in seen:
                    # 函数体：找到匹配的右括号
                    d, j = 0, i
                    body = []
                    while j < len(cl):
                        d += cl[j].count('{') - cl[j].count('}')
                        if j > i: body.append(lines[j].strip())
                        if d <= 0: break
                        j += 1
                    body = [b for b in body if b and b not in ('}', '{')]
                    sig = re.sub(r'\s+', ' ', ' '.join(lines[k].strip() for k in range(start, i + 1))).rstrip('{').strip()
                    res.append(dict(file=rel, line=ln, end=j + 1, sig=sig[:220], name=name,
                                    doc=doc_before(lines, start), body=body[:6], nbody=len(body),
                                    cls=cls_stack[-1][0] if cls_stack else ''))
                    # 跳过函数体
                    depth += sum(cl[k].count('{') - cl[k].count('}') for k in range(i, j + 1))
                    i = j + 1
                    while cls_stack and depth <= cls_stack[-1][1]: cls_stack.pop()
                    continue
        depth += line.count('{') - line.count('}')
        while cls_stack and depth <= cls_stack[-1][1] and '}' in line: cls_stack.pop()
        i += 1

# 去重（同一文件同一行）
uniq = {(r['file'], r['line']): r for r in res}
res = sorted(uniq.values(), key=lambda r: (r['file'], r['line']))
json.dump(res, open(ROOT / 'skeleton.json', 'w'), ensure_ascii=False, indent=0)
print(f'skeleton: {len(res)} functions in {len({r["file"] for r in res})} files', file=sys.stderr)
