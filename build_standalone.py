"""Bundle web/index.html and every snapshot into one self-contained HTML file that opens from disk.

Each snapshot directory under web/snap/<id>/ holds graph.json and edges.bin from export_graph.py.
They are gzip-compressed, base64-encoded and inlined; the page decompresses them with DecompressionStream.

Usage: python3 -I build_standalone.py <web_dir> <out_html>
"""
import base64, gzip, json, os, sys

web, out = sys.argv[1], sys.argv[2]

# oldest first; the page opens on the last one
SNAPSHOTS = [
    ("40e56bab02", "Original release", "2026-11-20", "The archive exactly as published: 175,187 files."),
    ("9c9f665ed7", "Duplicates pruned", "2026-11-23", "After the community deleted modules nothing imports and exact duplicates."),
    ("5304c40aab", "Thin wrappers removed", "2026-11-23", "After deleting 22,054 modules that only re-exported another module."),
    ("ecc801f3f8", "Modules clumped", "2026-11-23", "After #324 merged chains of small modules along the import graph."),
    ("c553e9a9eb", "Community main, Nov 23", "2026-11-23", "The latest community commit before the Anthropic rewrite landed."),
    ("72fead1-grh", "Anthropic rewrite (readable)", "2026-11-25", "lsernau/grh-lean readable edition: 805 files, about 477,000 lines, built from the same proof."),
    ("72fead1-compact", "Anthropic rewrite (compact)", "2026-11-25", "lsernau/grh-lean compact edition: the same five theorems in about 113,000 lines."),
    ("628d7ed149", "Community main, Nov 28", "2026-11-28", "Community main after it adopted the readable edition and kept cleaning it up."),
]

html = open(os.path.join(web, 'index.html'), encoding='utf-8').read()
def b64gz(data):
    return base64.b64encode(gzip.compress(data, compresslevel=9, mtime=0)).decode()

manifest, blobs = [], []
for sid, label, date, note in SNAPSHOTS:
    d = os.path.join(web, 'snap', sid)
    graph_bytes = open(os.path.join(d, 'graph.json'), 'rb').read()
    edge_bytes = open(os.path.join(d, 'edges.bin'), 'rb').read()
    g = json.loads(graph_bytes)
    manifest.append({"id": sid, "label": label, "date": date, "note": note,
                     "n": len(g["names"]), "m": len(edge_bytes) // 8,
                     "branches": [{"name": b["name"], "share": b["share"]} for b in g["branches"]]})
    blobs.append(f'<script type="text/plain" id="snap-{sid}-g">{b64gz(graph_bytes)}</script>')
    blobs.append(f'<script type="text/plain" id="snap-{sid}-e">{b64gz(edge_bytes)}</script>')

manifest_json = json.dumps(manifest).replace("</", "<\\/")
data = f'<script type="application/json" id="snap-manifest">{manifest_json}</script>\n' + "\n".join(blobs) + "\n"
assert '<script type="module">' in html
html = html.replace('<script type="module">', data + '<script type="module">', 1)
head = ('<!doctype html>\n<html lang="en">\n<head>\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n')
html = head + html.replace('</style>', '</style>\n</head>\n<body>', 1) + '\n</body>\n</html>\n'
open(out, 'w', encoding='utf-8').write(html)
print(out, f'{os.path.getsize(out) / 1e6:.1f} MB', [(m["label"], m["n"], m["m"]) for m in manifest])
