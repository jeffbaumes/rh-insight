"""Export the RH proof's module import graph for the force-directed web view.

Usage: python3 -I export_graph.py <src_dir> <out_dir> [commit]
Writes:
  graph.json  node table (column arrays) + branch legend
  edges.bin   little-endian uint32 pairs (importer, imported), indices into the node table
"""
import json, os, re, struct, sys
from collections import defaultdict

src, out = sys.argv[1], sys.argv[2]
imp_re = re.compile(r'^\s*(?:public\s+|meta\s+)*import\s+(?:all\s+)?([^\s]+)', re.M)
decl_re = re.compile(r'^\s*(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+|noncomputable\s+)*(theorem|lemma|def|abbrev|structure|class|instance|inductive)\b', re.M)
LIBS = ["Development", "Formalism", "GroundTheory", "ReciprocityTheory", "CompanionTheory",
        "PositivityTheory", "Lemmata", "Main"]

mods, lines, decls = {}, {}, {}
for root, _, files in os.walk(src):
    for f in files:
        if not f.endswith('.lean'):
            continue
        p = os.path.join(root, f)
        name = os.path.relpath(p, src)[:-5].replace(os.sep, '.')
        t = open(p, encoding='utf-8', errors='replace').read()
        mods[name] = imp_re.findall(t)
        lines[name] = t.count('\n') + 1
        decls[name] = len(decl_re.findall(t))

# later layouts (grh-lean and community main after 2026-11-25) use Lib/New instead of the original libraries
tops = {n.split('.')[0] for n in mods if '.' in n}
if not tops & set(LIBS[:-1]):
    LIBS = sorted(tops) + ["Main"]

succ = {m: sorted({i for i in imps if i in mods and i != m}) for m, imps in mods.items()}
ROOT = 'Main'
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

# subtree line totals in the dominator tree
kids = defaultdict(list)
for n, d in idom.items():
    if n != ROOT: kids[d].append(n)
tot = {}
for n in order:  # postorder of DFS is not dom-postorder; iterate until stable via explicit stack
    pass
st = [(ROOT, False)]
while st:
    n, done = st.pop()
    if done:
        tot[n] = lines[n] + sum(tot[k] for k in kids[n]); continue
    st.append((n, True)); st.extend((k, False) for k in kids[n])
TOTAL = tot[ROOT]

# owning branch: the dominator-tree node two levels below Main (under MainConclusion), or deeper heads
# when one branch is itself huge. We pick the heads below MainConclusion and one level further for the
# largest one so that the colours separate the main sub-arguments.
mc = max(kids[ROOT], key=lambda k: tot[k])
# skip down long chains (one child owning ≥90% of the code) so the colours land on real sub-arguments;
# the original-layout snapshots never have such a child, so they are unaffected
while kids[mc] and tot[max(kids[mc], key=lambda k: tot[k])] / TOTAL >= 0.9:
    mc = max(kids[mc], key=lambda k: tot[k])
heads = sorted(kids[mc], key=lambda k: -tot[k])
big = [h for h in heads if tot[h] / TOTAL >= 0.02]
# split the biggest branch one more level
split = {}
if big:
    b0 = big[0]
    sub = sorted(kids[b0], key=lambda k: -tot[k])
    split = {s for s in sub if tot[s] / TOTAL >= 0.03}
named = []
for h in big:
    if h == (big[0] if big else None):
        named += sorted(split, key=lambda k: -tot[k])
        named.append(h)  # remainder of the biggest branch
    else:
        named.append(h)
named = named[:9]
code = {h: i for i, h in enumerate(named)}
SHARED = len(named)

def branch_of(n):
    path = []
    x = n
    while x != ROOT:
        path.append(x)
        if x in code:
            return code[x]
        x = idom[x]
    return SHARED if n not in (ROOT, mc) else SHARED + 1

nodes = rpo  # only modules in Main's cone
nid = {n: i for i, n in enumerate(nodes)}
edges = [(nid[a], nid[b]) for a in nodes for b in succ[a] if b in nid]

lib = []
for n in nodes:
    top = n.split('.')[0]
    lib.append(LIBS.index(top) if top in LIBS else LIBS.index("Main"))

graph = {
    "commit": sys.argv[3] if len(sys.argv) > 3 else os.popen(f"git -C {os.path.dirname(os.path.abspath(src))} rev-parse --short HEAD").read().strip(),
    "libs": LIBS,
    "branches": [{"name": h, "share": round(tot[h] / TOTAL, 4)} for h in named] + [{"name": "Shared (no single owner)", "share": None}, {"name": "Trunk", "share": None}],
    "names": nodes,
    "lib": lib,
    "lines": [lines[n] for n in nodes],
    "decls": [decls[n] for n in nodes],
    "branch": [branch_of(n) for n in nodes],
}
os.makedirs(out, exist_ok=True)
json.dump(graph, open(os.path.join(out, 'graph.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
with open(os.path.join(out, 'edges.bin'), 'wb') as f:
    f.write(struct.pack(f'<{2*len(edges)}I', *[v for e in edges for v in e]))
import base64
open(os.path.join(out, 'edges.b64.txt'), 'w').write(base64.b64encode(open(os.path.join(out, 'edges.bin'), 'rb').read()).decode())
from collections import Counter
print("nodes", len(nodes), "edges", len(edges))
print("branches", [(b["name"].split('.')[-1], b["share"]) for b in graph["branches"]])
print("branch counts", sorted(Counter(graph["branch"]).items()))
print("max lines", max(graph["lines"]), "median", sorted(graph["lines"])[len(nodes)//2])
indeg = Counter(b for _, b in edges)
print("max in-degree", indeg.most_common(3))
print("sizes", os.path.getsize(os.path.join(out, 'graph.json')), os.path.getsize(os.path.join(out, 'edges.bin')))
