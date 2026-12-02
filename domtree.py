"""Module-level dominator tree of the RH proof's import graph, rooted at Main.

Usage: python3 -I domtree.py <src_dir> <out_json> [min_lines]
"""
import json, os, re, sys
from collections import defaultdict

src, out = sys.argv[1], sys.argv[2]
MIN = int(sys.argv[3]) if len(sys.argv) > 3 else 4000

imp_re = re.compile(r'^\s*(?:public\s+|meta\s+)*import\s+(?:all\s+)?([\w.\'«»\u0080-￿]+)', re.M)
decl_re = re.compile(r'^\s*(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+|noncomputable\s+)*(theorem|lemma|def|abbrev|structure|class|instance|inductive)\b', re.M)

mods, lines, decls, thms = {}, {}, {}, {}
for root, _, files in os.walk(src):
    for f in files:
        if not f.endswith('.lean'):
            continue
        p = os.path.join(root, f)
        name = os.path.relpath(p, src)[:-5].replace(os.sep, '.')
        with open(p, encoding='utf-8', errors='replace') as fh:
            t = fh.read()
        mods[name] = imp_re.findall(t)
        lines[name] = t.count('\n') + 1
        kinds = decl_re.findall(t)
        decls[name] = len(kinds)
        thms[name] = sum(k in ('theorem', 'lemma') for k in kinds)

succ = {m: [i for i in imps if i in mods] for m, imps in mods.items()}
ROOT = 'Main'

# iterative DFS postorder from ROOT
order, seen, stack = [], {ROOT}, [(ROOT, iter(succ[ROOT]))]
while stack:
    n, it = stack[-1]
    for c in it:
        if c not in seen:
            seen.add(c); stack.append((c, iter(succ[c]))); break
    else:
        stack.pop(); order.append(n)
rpo = order[::-1]
idx = {n: i for i, n in enumerate(rpo)}
preds = defaultdict(list)
for n in rpo:
    for c in succ[n]:
        preds[c].append(n)

# Cooper-Harvey-Kennedy
idom = {ROOT: ROOT}
def intersect(a, b):
    while a != b:
        while idx[a] > idx[b]: a = idom[a]
        while idx[b] > idx[a]: b = idom[b]
    return a
changed = True
while changed:
    changed = False
    for n in rpo[1:]:
        ps = [p for p in preds[n] if p in idom]
        new = ps[0]
        for p in ps[1:]:
            new = intersect(p, new)
        if idom.get(n) != new:
            idom[n] = new; changed = True

kids = defaultdict(list)
for n, d in idom.items():
    if n != ROOT: kids[d].append(n)

# subtree totals (postorder over dom tree)
tot = {}
def post(r):
    st, out_ = [(r, False)], []
    while st:
        n, done = st.pop()
        if done: out_.append(n); continue
        st.append((n, True)); st.extend((k, False) for k in kids[n])
    return out_
for n in post(ROOT):
    tot[n] = (lines[n] + sum(tot[k][0] for k in kids[n]),
              decls[n] + sum(tot[k][1] for k in kids[n]),
              1 + sum(tot[k][2] for k in kids[n]))

indeg = {n: len(preds[n]) for n in rpo}

def build(n, depth=0):
    L, D, M = tot[n]
    node = {"n": n, "own": lines[n], "L": L, "D": D, "M": M, "in": indeg[n]}
    big = [k for k in kids[n] if tot[k][0] >= MIN]
    small = [k for k in kids[n] if tot[k][0] < MIN]
    ch = [build(k, depth + 1) for k in sorted(big, key=lambda k: -tot[k][0])]
    if small:
        sl = sum(tot[k][0] for k in small)
        ch.append({"n": f"… {len(small)} smaller subtrees", "rest": 1, "own": sl, "L": sl,
                   "D": sum(tot[k][1] for k in small), "M": sum(tot[k][2] for k in small), "in": 0})
    if ch: node["c"] = ch
    return node

tree = build(ROOT)
# chain of sole-owner lemmas below Main: path where one child holds >50%
stats = {
    "modules_total": len(mods), "modules_in_cone": len(rpo),
    "lines_in_cone": tot[ROOT][0], "decls_in_cone": tot[ROOT][1],
    "root_children": len(kids[ROOT]),
    "edges": sum(len(v) for v in succ.values()),
}
# how many modules have Main as idom (i.e. shared at the top)
top = sorted(((tot[k][0], k) for k in kids[ROOT]), reverse=True)[:15]
stats["top_dominated"] = [{"n": k, "L": l, "M": tot[k][2]} for l, k in top]
deep = max(rpo, key=lambda n: 0)
json.dump({"stats": stats, "tree": tree}, open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
print(json.dumps(stats, indent=1, ensure_ascii=False))
def count(t): return 1 + sum(count(c) for c in t.get("c", []))
print("json nodes:", count(tree), "bytes:", os.path.getsize(out))
