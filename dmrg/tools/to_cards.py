#!/usr/bin/env python3
"""把 DMRG 主线（mainline.json）+ 逐条注释（ann/*.txt）+ 全量骨架（skeleton.json）生成速刷卡片 lang/dmrg_*.txt。

注释格式（ann/Bxx.txt）：
  # F012 ｜ 函数的作用
  3｜这一条语句的意思｜假设输入 ⇒ 输出
板块：1 建模与 MPO，2 MPS 初始化与 DMRG 准备，3 DMRG 扫描（Lanczos、SVD 截断、存盘）
"""
import json, re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT.parent / 'lang'
PARTS = {1: '建模：格点、算符与 MPO 生成', 2: 'MPS 初始化与 DMRG 准备', 3: 'DMRG 扫描：Lanczos、SVD 截断与存盘'}

R = json.load(open(ROOT / 'mainline.json'))
ann, notes, errs = {}, {}, []
for p in sorted((ROOT / 'ann').glob('*.txt')):
    fid = None
    for ln, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('//'): continue
        if line.startswith('#'):
            head, _, note = line[1:].partition('｜')
            fid = head.strip(); notes[fid] = note.strip(); continue
        parts = line.split('｜')
        if len(parts) != 3: errs.append(f'{p.name}:{ln}: 需要 3 段（编号｜解释｜输入 ⇒ 输出）: {line[:60]}'); continue
        k, ex, io = parts
        ann[(fid, int(k))] = (ex.strip(), io.strip())

def esc(s):   # 转成卡片文件的一行
    return s.replace('\\', '\\\\').replace('||', '\\|\\|').replace('\n', '\\n')

def short_name(n):
    n = re.sub(r'qlten::special_qn::U1QN', 'U1QN', n)
    n = re.sub(r'std::__1::', 'std::', n)
    n = re.sub(r'qlten::QLTensor<double, U1QN>', 'Tensor', n)
    n = re.sub(r'\((.{60,})\)', '(…)', n)
    return n[:110]

missing = 0
by_part = {1: [], 2: [], 3: []}
seq = {1: 0, 2: 0, 3: 0}
for r in R:
    p = r['part']; seq[p] += 1
    fid = r['id']
    lines = [f"@ DMRG {p}.{seq[p]} {short_name(r['name'])}"]
    lines.append(f"> {fid} · {r['file']}:{r['start']}-{r['end']} · 调用深度 {r['depth']}")
    if fid in notes: lines.append(f"> {notes[fid]}")
    else: missing += 1
    for s in r['stmts']:
        a = ann.get((fid, s['k']))
        if not a: missing += 1; ex, io = '（待补充）', ''
        else: ex, io = a
        q = f"{fid} {short_name(r['name']).split('(')[0]} · 第 {s['k']}/{len(r['stmts'])} 句 · 本次运行执行 {s['n']} 次\n{s['code']}"
        inp, _, outp = io.partition('⇒')
        ans = ex + (f"\n>>> 输入：{inp.strip() or '—'}\n<<< 输出：{outp.strip() or '—'}" if io else '')
        lines.append(f"{esc(q)} || {esc(ans)}")
    by_part[p].append('\n'.join(lines))

# 全量骨架：本次运行没有走到的函数，按文件归到三个板块
skel_path = ROOT / 'skeleton.json'
skel = json.load(open(skel_path)) if skel_path.exists() else []
def skel_part(f):
    if re.search(r'/(mpo|model_relevant|site_vec)', f): return 1
    if re.search(r'/(algorithm|algo_mpi)/', f): return 3
    return 2
WORDS = [('Measu', '测量可观测量'), ('Noise', '带噪声'), ('MPI', 'MPI 并行'), ('Master', 'MPI 主进程'), ('Slave', 'MPI 从进程'),
         ('SingleSite', '单格点'), ('TwoSite', '两格点'), ('Random', '随机'), ('Init', '初始化'), ('Load', '从磁盘读'), ('Dump', '写盘'),
         ('Canonical', '正则化'), ('Truncate', '截断'), ('Lanczos', 'Lanczos'), ('Env', '环境张量'), ('Update', '更新'),
         ('Gen', '生成'), ('Check', '检查'), ('Calc', '计算'), ('Corr', '关联函数'), ('Entropy', '纠缠熵'), ('Mps', 'MPS'), ('MPS', 'MPS'),
         ('Mpo', 'MPO'), ('MPO', 'MPO'), ('Op', '算符'), ('Site', '格点'), ('Ten', '张量'), ('Vec', '数组'), ('Copy', '拷贝'),
         ('Avg', '期望值'), ('Fermion', '费米子'), ('Sweep', '扫描'), ('Variational', '变分'), ('Time', '时间演化'), ('Tdvp', 'TDVP')]
def name_hint(n):
    base = n.split('::')[-1]
    hit = [z for w, z in WORDS if w in base]
    if base.startswith('~'): return '析构函数：释放资源。'
    if base[:1].isupper() and not hit and '::' in n and n.split('::')[-2] == base: return '构造函数。'
    return ('按名字：' + '、'.join(dict.fromkeys(hit)) + '。') if hit else f'{base}：源码里没有注释，看函数体。'

groups = {}
for fn in skel:
    groups.setdefault((skel_part(fn['file']), fn['file']), []).append(fn)
nskel = 0
for (p, f), fns in sorted(groups.items()):
    seq[p] += 1
    lines = [f"@ DMRG {p}.{seq[p]} 速览 · {f}", f"> 本次 L=8 海森堡运行没有执行到的函数，只列签名和源码里的说明（{len(fns)} 个）"]
    for fn in fns:
        q = f"{f}:{fn['line']} · 这个函数做什么？\n{fn['sig']}"
        hint = fn['doc'] or name_hint(fn['name'])
        head = '\n'.join('  ' + b[:100] for b in fn['body'][:4])
        a = f"{hint}\n（{fn['cls'] + ' 的成员，' if fn['cls'] else ''}函数体 {fn['nbody']} 行；开头：）\n{head}"
        lines.append(f"{esc(q)} || {esc(a)}"); nskel += 1
    by_part[p].append('\n'.join(lines))

for p in (1, 2, 3):
    txt = f"// 由 dmrg/tools/to_cards.py 生成，不要手改；要改注释请改 dmrg/ann/*.txt\n= dmrg | DMRG 源码（UltraDMRG）\n% {p} {PARTS[p]}\n\n" + '\n\n'.join(by_part[p]) + '\n'
    (OUT / f'dmrg_{p}.txt').write_text(txt, encoding='utf-8')
total = sum(len(r['stmts']) for r in R)
print(f'mainline {len(R)} functions / {total} statements, annotated {len(ann)}, missing {missing}; skeleton {nskel}', file=sys.stderr)
if errs: print('\n'.join(errs), file=sys.stderr); sys.exit(1)
