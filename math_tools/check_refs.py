#!/usr/bin/env python3
"""检查数学定理卡片的交叉引用：编号存在、引用时写的名字与被引定理的标题大致吻合。"""
import re, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent / 'lang'
title, where = {}, {}
cards = []
for p in sorted(ROOT.glob('math_*.txt')):
    for ln, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1):
        m = re.match(r'([ACGTHDLEFP]\d{3}) (.+?) —— ', line)
        if m:
            i = m.group(1)
            if i in title: print(f'DUP {i} {p.name}:{ln} (first {where[i]})')
            title[i], where[i] = m.group(2), f'{p.name}:{ln}'
            cards.append((i, line.split(' || ', 1)[1], f'{p.name}:{ln}'))
def sim(a, b):
    a, b = set(re.sub(r'[\s（）()，、：:·\-—=⇔⇒]', '', a)), set(re.sub(r'[\s（）()，、：:·\-—=⇔⇒]', '', b))
    return len(a & b) / max(1, min(len(a), len(b)))
bad = 0
for i, ans, w in cards:
    for m in re.finditer(r'\b([ACGTHDLEFP]\d{3})(?: ([^、；，。\\\n）]{1,24}))?', ans):
        r, name = m.group(1), (m.group(2) or '').strip()
        if r not in title:
            print(f'MISSING {w} {i} -> {r} {name}'); bad += 1
        elif name and len(name) >= 4 and sim(name, title[r]) < 0.2:
            print(f'NAME? {w} {i} -> {r} “{name}” vs “{title[r]}”'); bad += 1
print(f'{len(title)} theorems, {bad} suspicious refs', file=sys.stderr)
by = {}
for i in title: by[i[0]] = by.get(i[0], 0) + 1
print(by, file=sys.stderr)
