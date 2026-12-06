#!/usr/bin/env bash
# Standalone draft schematic experiment. Never use an installed/alternate PDK.
set -euo pipefail
if [ "$#" -ne 2 ]; then echo 'usage: bash run.sh ARCHIVE_DIR NEW_OUTPUT_DIR' >&2; exit 2; fi
here=$(cd "$(dirname "$0")" && pwd -P)
archives=$(cd "$1" && pwd -P)
image=sha256:dfda59afc251e67062b87cb62fcdad7f6c312e0d68154ec68af56e204e198e30
identity=$(docker image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}}' "$image")
[ "$identity" = "$image linux/arm64" ] || { echo "missing pinned simulator: $identity" >&2; exit 1; }
(cd "$archives" && shasum -a 256 -c - <<'PINS'
256586ecaea68886ce57942d83a86f82e6e1bc081badf6c9c9b70755f3456a41  common.tar.zst
662a617e51a14e4801ff73216a906e233ae802a29bb067bf582a7fad594a946e  gf180mcu_ocd_io.tar.zst
PINS
)
mkdir "$2" # Refuse to overwrite any previous output.
out=$(cd "$2" && pwd -P)
models=$(mktemp -d "$out/models.XXXXXX")
cleanup_models() {
    rm -f -- "$models/design.ngspice" "$models/sm141064.spice" "$models/pad.spice" "$models/nodeinfo.json"
    rmdir "$models"
}
trap cleanup_models EXIT
for name in design.ngspice sm141064.spice; do
    tar -xOf "$archives/common.tar.zst" "gf180mcuD/libs.tech/ngspice/$name" > "$models/$name"
done
tar -xOf "$archives/common.tar.zst" gf180mcuD/.config/nodeinfo.json > "$models/nodeinfo.json"
tar -xOf "$archives/gf180mcu_ocd_io.tar.zst" gf180mcuD/libs.ref/gf180mcu_ocd_io/spice/gf180mcu_ocd_io.spice > "$models/pad.spice"
(cd "$models" && shasum -a 256 -c - <<'PINS'
7e222f050318388f37543a64fbd0be55cc15e4b93f57501a09f7c159c4c9e561  design.ngspice
69a7ab877344a6d477fdd11440457f64e7ad88a624504a737a161da463de8bc8  sm141064.spice
b2f09400e286a12bd8741a441320add35636ca78a1c3ac2cb46ece3942894667  pad.spice
0ea0c472252bf04c5979204ef689cf66353a59d79d7ddab343e1d2da4b4a24e9  nodeinfo.json
PINS
)
container=(docker run --rm --pull=never --network none --read-only --tmpfs /tmp -e HOME=/tmp)
{
    printf 'Image: %s\n' "$identity"
    "${container[@]}" --entrypoint ngspice "$image" --version
    printf 'SHA-256 of loaded members and provenance metadata:\n'
    (cd "$models" && shasum -a 256 design.ngspice sm141064.spice pad.spice nodeinfo.json)
    printf 'SHA-256 of source archives:\n'
    (cd "$archives" && shasum -a 256 common.tar.zst gf180mcu_ocd_io.tar.zst)
} > "$out/provenance.txt"
(cd "$here" && shasum -a 256 README.md handoff.cir.in measure.py test_measure.py run.sh) > "$out/METHOD.sha256"
incomplete=0
for a in 0 1; do
    for ps in 10 5; do
        dir="$out/a$a-${ps}p"
        mkdir "$dir"
        sed -e "s/@A@/$a/g" -e "s/@STEP@/${ps}p/g" "$here/handoff.cir.in" > "$dir/handoff.cir"
        failed=0
        "${container[@]}" -v "$models:/models:ro" -v "$dir:/out:rw" -w /out --entrypoint ngspice \
            "$image" -n -b handoff.cir > "$dir/ngspice.log" 2>&1 || failed=1
        if [ -f "$dir/wave.txt" ]; then gzip -n "$dir/wave.txt"; fi
        if [ "$failed" -ne 0 ]; then
            printf '%s\n' '{"status":"invalid","reason":"ngspice exited nonzero; see ngspice.log"}' | tee "$dir/measured.json"
            incomplete=1
        elif ! python3 "$here/measure.py" "$dir" "$a" "$ps" | tee "$dir/measured.json"; then
            incomplete=1 # Retain missing/invalid JSON, then still measure the other cases.
        fi
    done
done
(cd "$out" && shasum -a 256 provenance.txt METHOD.sha256 a[01]-*p/* > SHA256SUMS)
exit "$incomplete"
