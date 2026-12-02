#!/bin/sh
# Builds the site into dist/: the import web (every snapshot inlined) as index.html, and the ownership map.
set -e
cd "$(dirname "$0")"
rm -rf dist && mkdir -p dist
python3 -I build_standalone.py web dist/index.html
cp rh-ownership-map.html dist/ownership.html
