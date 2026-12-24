#!/bin/sh
# Anneal, check and rebuild. From the repository root:
#   sh experiments/doubles/search/run.sh [seconds per round] [rounds] [seed] [threads]
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
export LAB=$(cd "$SRC/../../.." && pwd)
OUT="$LAB/build/doubles"
mkdir -p "$OUT"
cp "$SRC"/*.cpp "$SRC"/*.hpp "$SRC"/*.py "$OUT"
cd "$OUT"
tar xJf "$SRC/data.tar.xz"
CXX="${CXX:-clang++} -std=c++17 -O3 -mcpu=native"
[ -x anneal ] || $CXX -pthread sam.cpp arm.cpp -o anneal
[ -x big ] || $CXX -pthread big.cpp arm.cpp -o big
[ -f multi.so ] || $CXX -pthread -shared -fPIC multi.cpp -o multi.so
export NEARF=frnm.txt LIM0=151272 LIMIT=151284 TRI=multi.txt CACHE=cache.bin CACHEOUT=cache.bin
export INIT=desc:init.desc SEED=${3:-1} SECS=${1:-150} ROUNDS=${2:-6} T0=1.8 T1=0.17
./anneal secf1m.txt secn1m.txt -34 37819 recipes_v4.txt frf1m.txt "${4:-8}" plan.json
python3 site.py plan.json
python3 sam2pkl.py plan.json window0.pkl window1.pkl frnm.txt
python3 pairs2.py window0.pkl window1.pkl
python3 joint.py window1.pkl
python3 export.py window0.pkl window1.pkl route.json
cd "$LAB"
python3 -m experiments.doubles.rebuild --route build/doubles/route.json --output build/doubles --verify
