#!/usr/bin/env python3
"""Build the 刷题训练场 app.

Sources (all plain text, easy to edit):
  modules.txt          one block per solving-method module (intro for beginners)
  problems/*.txt       one block per problem (statement, examples, analysis, C++ code, tests)
  signals.txt          "condition you see -> module to think of" lines
  cpp_cards.txt        C++ knowledge flash cards

Block format:
  @@ id
  key: value            (header fields)
  ## section            (multi-line section until the next ## or @@)

Every problem's C++ code is compiled with clang++ and its `## test` section is run.
Usage:  python3 build.py            build + compile/run every problem
        python3 build.py --no-test  build only
"""
import json, re, sys, pathlib, subprocess, hashlib, tempfile, struct, zlib
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).parent
OUT = ROOT / 'app'


def parse_blocks(text, fname):
    items, cur, sec = [], None, None
    for ln, line in enumerate(text.splitlines(), 1):
        if line.startswith('@@ '):
            cur = {'id': line[3:].strip(), '_sec': {}, '_src': f'{fname}:{ln}'}
            items.append(cur); sec = None; continue
        if cur is None:
            continue
        if line.startswith('## '):
            sec = line[3:].strip(); cur['_sec'][sec] = []; continue
        if sec is None:
            if not line.strip() or line.startswith('//'):
                continue
            k, sep, v = line.partition(':')
            if not sep:
                sys.exit(f'{fname}:{ln}: expected "key: value", got: {line}')
            cur[k.strip()] = v.strip(); continue
        cur['_sec'][sec].append(line)
    for c in items:
        for k, v in c.pop('_sec').items():
            c[k] = '\n'.join(v).strip('\n')
    return items


# ---------------------------------------------------------------- load
modules = parse_blocks((ROOT / 'modules.txt').read_text(encoding='utf-8'), 'modules.txt')
mod_ids = [m['id'] for m in modules]
problems = []
for path in sorted((ROOT / 'problems').glob('*.txt')):
    problems += parse_blocks(path.read_text(encoding='utf-8'), path.name)

REQUIRED = ['title', 'cn', 'lc', 'level', 'module', 'statement', 'examples', 'think', 'best', 'code']
seen = set()
for p in problems:
    for k in REQUIRED:
        if not p.get(k):
            sys.exit(f'{p["_src"]} ({p["id"]}): missing "{k}"')
    if p['id'] in seen:
        sys.exit(f'duplicate problem id {p["id"]}')
    seen.add(p['id'])
    if p['module'] not in mod_ids:
        sys.exit(f'{p["_src"]}: unknown module {p["module"]}')
    p['lc'] = int(p['lc'])
    p['signals'] = [s.strip() for s in p.get('signals', '').split('|') if s.strip()]
    p['also'] = [s.strip() for s in p.get('also', '').split(',') if s.strip()]

signals = []
for ln, line in enumerate((ROOT / 'signals.txt').read_text(encoding='utf-8').splitlines(), 1):
    line = line.strip()
    if not line or line.startswith('//'):
        continue
    parts = [x.strip() for x in line.split('|')]
    if len(parts) != 3:
        sys.exit(f'signals.txt:{ln}: need "signal | module[,module] | why"')
    mods = [m.strip() for m in parts[1].split(',')]
    for m in mods:
        if m not in mod_ids:
            sys.exit(f'signals.txt:{ln}: unknown module {m}')
    signals.append({'s': parts[0], 'm': mods, 'why': parts[2]})

cards, cat = [], None
for ln, line in enumerate((ROOT / 'cpp_cards.txt').read_text(encoding='utf-8').splitlines(), 1):
    line = line.rstrip()
    if not line or line.startswith('//'):
        continue
    if line.startswith('@ '):
        cat = line[2:].strip(); continue
    q, sep, a = line.partition(' || ')
    if not sep or not cat:
        sys.exit(f'cpp_cards.txt:{ln}: need "question || answer" under an "@ category"')
    cards.append({'id': f'c{len(cards) + 1}', 'cat': cat, 'q': q.strip(), 'a': a.strip()})

# ---------------------------------------------------------------- language cards (lang/*.txt)
#   = lang | 显示名        语言（cpp / julia / gpu）
#   @ 主题名               一个知识点主题
#   > 知识点说明           主题下的讲解，速刷前先展示
#   % N 板块名             大板块（之后的主题都属于第 N 板块）；不写时按主题名里的 “N.x” 编号推断
#   问题 || 答案           卡片；用 \\n 表示换行，内容里的 || 写成 \\|\\|，反斜杠本身写成 \\\\
LANGS, TOPICS, LCARDS = [], [], []
_seen_q = {}
for path in sorted((ROOT / 'lang').glob('*.txt')):
    lang = topic = None; part = None
    for ln, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        line = line.rstrip()
        where = f'lang/{path.name}:{ln}'
        if not line.strip() or line.startswith('//'):
            continue
        if line.startswith('= '):
            lid, _, name = [x.strip() for x in line[2:].partition('|')]
            lang = lid
            if lid not in [l['id'] for l in LANGS]:
                LANGS.append({'id': lid, 'name': name or lid})
            topic = None; part = None; continue
        if line.startswith('% '):
            num, _, pname = line[2:].strip().partition(' ')
            part = int(num); L0 = next(l for l in LANGS if l['id'] == lang)
            L0.setdefault('parts', {})[str(part)] = pname.strip(); continue
        if lang is None:
            sys.exit(f'{where}: file must start with "= lang | name"')
        if line.startswith('@ '):
            tname = line[2:].strip(); m = re.search(r'(\d+)\.\d+', tname)
            topic = {'id': f't{len(TOPICS) + 1}', 'lang': lang, 'name': tname, 'notes': [], 'part': part or (int(m.group(1)) if m else 1)}
            TOPICS.append(topic); continue
        if topic is None:
            sys.exit(f'{where}: need an "@ topic" first')
        if line.startswith('> '):
            topic['notes'].append(line[2:].strip()); continue
        if line.count(' || ') != 1:
            sys.exit(f'{where}: exactly one " || " separator expected: {line[:80]}')
        q, sep, a = line.partition(' || ')
        if not sep or not q.strip() or not a.strip():
            sys.exit(f'{where}: need "question || answer", got: {line[:80]}')
        q, a = [re.sub(r'\\(\\|n|\|)', lambda m: '\n' if m.group(1) == 'n' else m.group(1), x.strip()) for x in (q, a)]
        key = (lang, q)
        if key in _seen_q:
            sys.exit(f'{where}: duplicate question (first at {_seen_q[key]}): {q[:60]}')
        _seen_q[key] = where
        cid = 'l' + hashlib.sha1(f'{lang}|{q}'.encode()).hexdigest()[:9]
        LCARDS.append({'id': cid, 'lang': lang, 't': topic['id'], 'q': q, 'a': a})
ORDER = ['cpp', 'julia', 'gpu', 'dmrg', 'math']
LANGS.sort(key=lambda l: ORDER.index(l['id']) if l['id'] in ORDER else 99)
for t in TOPICS:
    if not any(c['t'] == t['id'] for c in LCARDS):
        sys.exit(f'topic "{t["name"]}" ({t["lang"]}) has no cards')

# ---------------------------------------------------------------- compile + run
PRELUDE = r'''
#include <iostream>
#include <vector>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <map>
#include <set>
#include <queue>
#include <stack>
#include <deque>
#include <list>
#include <algorithm>
#include <numeric>
#include <climits>
#include <cassert>
#include <functional>
#include <sstream>
#include <cmath>
#include <utility>
#include <array>
using namespace std;
struct ListNode { int val; ListNode *next; ListNode(int x = 0, ListNode *n = nullptr) : val(x), next(n) {} };
struct TreeNode { int val; TreeNode *left, *right; TreeNode(int x = 0, TreeNode *l = nullptr, TreeNode *r = nullptr) : val(x), left(l), right(r) {} };
const int NUL = INT_MIN;
ListNode* mkList(const vector<int>& v) { ListNode d; ListNode* t = &d; for (int x : v) t = t->next = new ListNode(x); return d.next; }
vector<int> toVec(ListNode* h) { vector<int> r; for (; h; h = h->next) r.push_back(h->val); return r; }
TreeNode* mkTree(const vector<int>& v) {      // level order, NUL = missing child
  if (v.empty() || v[0] == NUL) return nullptr;
  TreeNode* root = new TreeNode(v[0]); queue<TreeNode*> q; q.push(root); size_t i = 1;
  while (!q.empty() && i < v.size()) {
    TreeNode* n = q.front(); q.pop();
    if (i < v.size() && v[i] != NUL) { n->left = new TreeNode(v[i]); q.push(n->left); } ++i;
    if (i < v.size() && v[i] != NUL) { n->right = new TreeNode(v[i]); q.push(n->right); } ++i;
  }
  return root;
}
vector<int> inorderVec(TreeNode* r) { vector<int> o; function<void(TreeNode*)> f = [&](TreeNode* n) { if (!n) return; f(n->left); o.push_back(n->val); f(n->right); }; f(r); return o; }
'''
NODES = {
    'random': 'struct Node { int val; Node *next, *random; Node(int x) : val(x), next(nullptr), random(nullptr) {} };',
    'next': 'struct Node { int val; Node *left, *right, *next; Node(int x = 0) : val(x), left(nullptr), right(nullptr), next(nullptr) {} };',
    'graph': 'struct Node { int val; vector<Node*> neighbors; Node(int x = 0) : val(x) {} };',
}


def check(p, tmp):
    src = PRELUDE + NODES.get(p.get('node', ''), '') + '\n' + p['code'] + '\nint main() {\n'
    if 'class Solution' in p['code']:
        src += '  Solution s; (void)s;\n'
    src += p.get('test', '') + '\n  return 0;\n}\n'
    f = pathlib.Path(tmp) / f'{p["id"]}.cpp'
    exe = pathlib.Path(tmp) / p['id']
    f.write_text(src, encoding='utf-8')
    r = subprocess.run(['clang++', '-std=c++17', '-O1', '-w', str(f), '-o', str(exe)], capture_output=True, text=True)
    if r.returncode:
        return p['id'], 'compile', r.stderr[:1500]
    if not p.get('test'):
        return p['id'], 'notest', ''
    try:
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        return p['id'], 'timeout', ''
    if r.returncode:
        return p['id'], 'fail', (r.stderr or r.stdout)[:1500]
    return p['id'], 'ok', ''


if '--no-test' not in sys.argv:
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda p: check(p, tmp), problems))
    bad = [r for r in res if r[1] in ('compile', 'fail', 'timeout')]
    notest = [r[0] for r in res if r[1] == 'notest']
    ok = sum(1 for r in res if r[1] == 'ok')
    print(f'C++ check: {ok} passed tests, {len(notest)} compiled without tests, {len(bad)} failed', file=sys.stderr)
    if notest:
        print('  no tests:', ', '.join(notest), file=sys.stderr)
    for pid, kind, msg in bad:
        print(f'--- {pid}: {kind}\n{msg}', file=sys.stderr)
    if bad:
        sys.exit(1)

# ---------------------------------------------------------------- assemble
data = {
    'modules': [{k: v for k, v in m.items() if not k.startswith('_')} for m in modules],
    'problems': [{k: v for k, v in p.items() if not k.startswith('_') and k != 'test'} for p in problems],
    'signals': signals,
    'cards': cards,
    'langs': LANGS, 'topics': TOPICS, 'lcards': LCARDS,
}
counts = {m: sum(1 for p in problems if p['module'] == m) for m in mod_ids}
print('language cards:', ', '.join(f"{l['name']} {sum(1 for c in LCARDS if c['lang'] == l['id'])} 题 / {sum(1 for t in TOPICS if t['lang'] == l['id'])} 主题" for l in LANGS), f'(total {len(LCARDS)})', file=sys.stderr)
print(f'{len(problems)} problems, {len(modules)} modules, {len(signals)} signals, {len(cards)} C++ cards', file=sys.stderr)
print('  per module:', counts, file=sys.stderr)

page = (ROOT / 'template.html').read_text(encoding='utf-8')
blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
page = page.replace('/*__DATA__*/null', blob)
OUT.mkdir(exist_ok=True)
VERSION = 'algo-' + hashlib.sha1(page.encode()).hexdigest()[:10]
(OUT / 'index.html').write_text(page, encoding='utf-8')
import shutil
KX = ROOT / 'vendor' / 'katex'
if KX.exists():
    shutil.copytree(KX, OUT / 'katex', dirs_exist_ok=True)
KFILES = ['./katex/' + str(f.relative_to(KX)) for f in sorted(KX.rglob('*')) if f.is_file()] if KX.exists() else []
(OUT / 'manifest.webmanifest').write_text(json.dumps({
    'name': '刷题训练场', 'short_name': '刷题', 'lang': 'zh-CN',
    'description': 'LeetCode 150 题按解题方法归类，加 C++ / Julia 语法 1500 题与 GPU 1000 题速刷；FSRS 记忆模型安排复习',
    'start_url': './', 'scope': './', 'display': 'standalone', 'orientation': 'portrait',
    'background_color': '#f1f3f6', 'theme_color': '#25324a',
    'icons': [{'src': 'icon-192.png', 'sizes': '192x192', 'type': 'image/png'},
              {'src': 'icon-512.png', 'sizes': '512x512', 'type': 'image/png'},
              {'src': 'icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'}],
}, ensure_ascii=False, indent=2), encoding='utf-8')
(OUT / 'sw.js').write_text(f"""// Offline cache for 刷题训练场. VERSION changes whenever the page changes.
const VERSION = '{VERSION}';
const CORE = ['./', './index.html', './manifest.webmanifest', './icon-180.png', './icon-192.png', './icon-512.png'].concat({json.dumps(KFILES)});
// cache: 'reload' skips the browser HTTP cache, so a new VERSION never stores an old page.
self.addEventListener('install', e => {{ e.waitUntil(caches.open(VERSION).then(c => c.addAll(CORE.map(u => new Request(u, {{cache: 'reload'}})))).then(() => self.skipWaiting())); }});
self.addEventListener('activate', e => {{ e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim())); }});
self.addEventListener('fetch', e => {{
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  const font = url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com';
  if (url.origin !== location.origin && !font) return;
  // The page itself: network first (fresh when online), cache when offline.
  if (e.request.mode === 'navigate' || url.pathname.endsWith('/index.html')) {{
    e.respondWith(fetch(e.request, {{cache: 'no-cache'}}).then(res => {{
      if (res && res.ok) {{ const c = res.clone(); caches.open(VERSION).then(x => x.put(e.request, c)); }}
      return res;
    }}).catch(() => caches.match(e.request).then(hit => hit || caches.match('./index.html'))));
    return;
  }}
  e.respondWith(caches.match(e.request).then(hit => {{
    const net = fetch(e.request).then(res => {{ if (res && (res.ok || res.type === 'opaque')) {{ const c = res.clone(); caches.open(VERSION).then(x => x.put(e.request, c)); }} return res; }}).catch(() => hit);
    return hit || net;
  }}));
}});
""", encoding='utf-8')


def png(size, path):
    """Icon: navy rounded square with a white branching 'tree' glyph (pure Python PNG)."""
    bg, fg, soft, out = (37, 50, 74), (255, 255, 255), (125, 211, 192), (241, 243, 246)
    r = size * 0.22
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            cx = min(max(x, r), size - 1 - r); cy = min(max(y, r), size - 1 - r)
            inside = (x - cx) ** 2 + (y - cy) ** 2 <= r * r
            col = bg if inside else out
            if inside:
                u, v = x / size, y / size
                def dot(px, py, rad): return (u - px) ** 2 + (v - py) ** 2 <= rad * rad
                def seg(x1, y1, x2, y2, w):
                    dx, dy = x2 - x1, y2 - y1; t = max(0, min(1, ((u - x1) * dx + (v - y1) * dy) / (dx * dx + dy * dy)))
                    return (u - x1 - t * dx) ** 2 + (v - y1 - t * dy) ** 2 <= w * w
                if seg(.5, .3, .3, .68, .028) or seg(.5, .3, .7, .68, .028):
                    col = soft
                if dot(.5, .3, .085) or dot(.3, .68, .075) or dot(.7, .68, .075):
                    col = fg
            row += bytes(col)
        rows.append(bytes(row))
    raw = b''.join(rows)
    def chunk(tag, d): return struct.pack('>I', len(d)) + tag + d + struct.pack('>I', zlib.crc32(tag + d) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


for s in (180, 192, 512):
    if not (OUT / f'icon-{s}.png').exists():
        png(s, OUT / f'icon-{s}.png')
print('wrote', sorted(x.name for x in OUT.iterdir()), VERSION, file=sys.stderr)
