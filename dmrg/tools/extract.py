#!/usr/bin/env python3
"""从一次真实运行中提取 DMRG 主线：执行到的函数（按第一次调用的顺序）和其中执行到的语句。

输入：llvm-cov export 的 cov.json（覆盖率，哪一行执行了几次）与 order.txt（-finstrument-functions 记录的首次调用顺序）
输出：mainline.json —— [{id, part, depth, name, file, start, end, stmts:[{k, line, code, n}]}]
"""
import json, re, subprocess, sys, pathlib

cov_path, order_path, out_path = sys.argv[1:4]
J = json.load(open(cov_path))['data'][0]
KEEP = lambda f: 'UltraDMRG' in f or '/qlten/' in f or 'heisenberg_dmrg' in f

# ---- 每个文件每一行的执行次数：用 llvm-cov 导出的 lcov（DA:行号,次数）----
linecnt, cur = {}, None
for l in open(cov_path.replace('.json', '.lcov')):
    if l.startswith('SF:'): cur = linecnt.setdefault(l[3:].strip(), {})
    elif l.startswith('DA:') and cur is not None:
        ln, c = l[3:].split(',')[:2]; cur[int(ln)] = max(cur.get(int(ln), 0), int(c))

# ---- 首次调用顺序 ----
order = {}
for k, l in enumerate(open(order_path)):
    d, n = l.split(' ', 1); n = n.strip()
    order.setdefault(n, (k, int(d)))
B1 = next(k for n, (k, d) in order.items() if 'FiniteVMPSSweepParamsC1Emmmd' in n)
B2 = next(k for n, (k, d) in order.items() if 'DMRGSweep_' in n)

def demangle(names):
    p = subprocess.run(['/opt/homebrew/opt/llvm/bin/llvm-cxxfilt'], input='\n'.join(names), capture_output=True, text=True)
    return p.stdout.split('\n')

fns = {}
for f in J['functions']:
    if f['count'] <= 0: continue
    fi = f['filenames'][0]
    if not KEEP(fi) or f['name'] not in order: continue
    regs = [r for r in f['regions'] if r[5] == 0]
    s, e = f['regions'][0][0], max(r[2] for r in regs)
    key = (fi, s)
    k, d = order[f['name']]
    if key not in fns or k < fns[key]['k']:
        fns[key] = {'k': k, 'depth': d, 'mangled': f['name'], 'file': fi, 'start': s, 'end': e}

items = sorted(fns.values(), key=lambda x: x['k'])
for it, dn in zip(items, demangle([x['mangled'] for x in items])): it['name'] = dn

src_cache = {}
def src(fi):
    if fi not in src_cache: src_cache[fi] = pathlib.Path(fi).read_text(errors='replace').split('\n')
    return src_cache[fi]

def strip_comment(l):
    out, q = '', None
    i = 0
    while i < len(l):
        ch = l[i]
        if q:
            out += ch
            if ch == '\\' and i + 1 < len(l): out += l[i + 1]; i += 1
            elif ch == q: q = None
        elif ch in '"\'': q = ch; out += ch
        elif l.startswith('//', i): break
        else: out += ch
        i += 1
    return out.rstrip()

def statements(it):
    L = src(it['file']); cnt = linecnt.get(it['file'], {})
    out, buf, lines, inblock = [], [], [], False
    for ln in range(it['start'], it['end'] + 1):
        raw = L[ln - 1]
        t = raw.strip()
        if inblock:
            if '*/' in t: inblock = False
            continue
        if t.startswith('/*'):
            if '*/' not in t: inblock = True
            continue
        t = strip_comment(raw).strip()
        if not t or t in ('{', '}', '};', '});', ')', ');'): 
            if buf and t in ('});', ');', ')'): buf.append(t); lines.append(ln)
            else: continue
        else:
            buf.append(t); lines.append(ln)
        code = ' '.join(buf)
        done = t.endswith((';', '{', '}')) or t.startswith('#') or code.count('(') == code.count(')') and t.endswith(':')
        if done and code.count('(') <= code.count(')'):
            n = max(cnt.get(l, 0) for l in lines)
            c = '\n'.join(L[l - 1].rstrip() for l in lines)
            # 去掉公共缩进
            ind = min((len(x) - len(x.lstrip()) for x in c.split('\n') if x.strip()), default=0)
            c = '\n'.join(x[ind:] for x in c.split('\n'))
            if n > 0 and code not in ('{', '}'): out.append({'line': lines[0], 'code': c, 'n': n})
            buf, lines = [], []
    return out

res = []
for i, it in enumerate(items):
    st = statements(it)
    if not st: continue
    part = 1 if it['k'] < B1 else 2 if it['k'] < B2 else 3
    fi = it['file']
    short = fi.split('/include/')[-1] if '/include/' in fi else pathlib.Path(fi).name
    for j, s in enumerate(st): s['k'] = j + 1
    res.append({'id': f'F{len(res) + 1:03d}', 'part': part, 'depth': it['depth'], 'name': it['name'], 'file': short, 'start': it['start'], 'end': it['end'], 'stmts': st})
res.sort(key=lambda r: 0 if r['name'] == 'main' else 1)   # main 放最前，其余按首次调用顺序
for i, r in enumerate(res): r['id'] = f'F{i + 1:03d}'
json.dump(res, open(out_path, 'w'), ensure_ascii=False, indent=0)
from collections import Counter
print('functions', len(res), 'statements', sum(len(r['stmts']) for r in res), 'by part fns', Counter(r['part'] for r in res), 'stmts', {p: sum(len(r['stmts']) for r in res if r['part'] == p) for p in (1, 2, 3)}, file=sys.stderr)
