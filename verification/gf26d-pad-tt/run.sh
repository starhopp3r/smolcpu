#!/usr/bin/env bash
# No PDK installation or tool download. $2 must be NEW and visible to Docker.
set -euo pipefail
if [ "$#" -ne 2 ]; then echo "usage: bash run.sh ARCHIVE_DIR NEW_OUTPUT_DIR" >&2; exit 2; fi
here=$(cd "$(dirname "$0")" && pwd -P)
archives=$(cd "$1" && pwd -P)
image=sha256:dfda59afc251e67062b87cb62fcdad7f6c312e0d68154ec68af56e204e198e30
docker image inspect "$image" >/dev/null
(cd "$archives" && shasum -a 256 -c - <<'HASHES'
256586ecaea68886ce57942d83a86f82e6e1bc081badf6c9c9b70755f3456a41  common.tar.zst
662a617e51a14e4801ff73216a906e233ae802a29bb067bf582a7fad594a946e  gf180mcu_ocd_io.tar.zst
HASHES
)
mkdir "$2"
out=$(cd "$2" && pwd -P)
mkdir "$out/models"
cd "$out/models"
for model in design.ngspice sm141064.spice; do
    tar -xOf "$archives/common.tar.zst" "gf180mcuD/libs.tech/ngspice/$model" > "$model"
done
tar -xOf "$archives/common.tar.zst" gf180mcuD/.config/nodeinfo.json > nodeinfo.json
tar -xOf "$archives/gf180mcu_ocd_io.tar.zst" gf180mcuD/libs.ref/gf180mcu_ocd_io/spice/gf180mcu_ocd_io.spice > pad.spice
shasum -a 256 -c - <<'HASHES'
7e222f050318388f37543a64fbd0be55cc15e4b93f57501a09f7c159c4c9e561  design.ngspice
69a7ab877344a6d477fdd11440457f64e7ad88a624504a737a161da463de8bc8  sm141064.spice
b2f09400e286a12bd8741a441320add35636ca78a1c3ac2cb46ece3942894667  pad.spice
0ea0c472252bf04c5979204ef689cf66353a59d79d7ddab343e1d2da4b4a24e9  nodeinfo.json
HASHES
for step in 10p 5p; do
    dir="$out/$step"
    mkdir "$dir"
    grep -qxF '.tran 10p 80n 0 10p' "$here/paired.cir"
    sed "s/^\\.tran 10p 80n 0 10p$/.tran $step 80n 0 $step/" "$here/paired.cir" > "$dir/paired.cir"
    docker run --rm --pull=never --network none --read-only --tmpfs /tmp -e HOME=/tmp \
        -v "$out/models:/models:ro" -v "$dir:/out:rw" -w /out --entrypoint ngspice \
        "$image" -n -b paired.cir > "$dir/ngspice.log" 2>&1 || { echo "ngspice failed; see $dir/ngspice.log" >&2; exit 1; }
    python3 "$here/check.py" "$dir" | tee "$dir/delays.json"
done
