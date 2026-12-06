"""Verified GF26d draft inputs only. Run in separate, networkless ngspice processes."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

from measure import check

HERE = Path(__file__).resolve().parent
IMAGE = 'sha256:dfda59afc251e67062b87cb62fcdad7f6c312e0d68154ec68af56e204e198e30'
DOCKER = ['docker', 'run', '--rm', '--pull=never', '--network', 'none', '--read-only',
          '--tmpfs', '/tmp', '-e', 'HOME=/tmp', '--entrypoint', 'ngspice']
ARCHIVES = {
    'common.tar.zst': '256586ecaea68886ce57942d83a86f82e6e1bc081badf6c9c9b70755f3456a41',
    'gf180mcu_ocd_io.tar.zst': '662a617e51a14e4801ff73216a906e233ae802a29bb067bf582a7fad594a946e',
    'GDS.zip': 'c6f68649992f3cec311969e98b4d9f40fe38ef663e5a1f738cc86994b56a9390',
}
MEMBERS = {
    'design.ngspice': ('common.tar.zst', 'libs.tech/ngspice/design.ngspice',
                       '7e222f050318388f37543a64fbd0be55cc15e4b93f57501a09f7c159c4c9e561'),
    'sm141064.spice': ('common.tar.zst', 'libs.tech/ngspice/sm141064.spice',
                       '69a7ab877344a6d477fdd11440457f64e7ad88a624504a737a161da463de8bc8'),
    'nodeinfo.json': ('common.tar.zst', '.config/nodeinfo.json',
                      '0ea0c472252bf04c5979204ef689cf66353a59d79d7ddab343e1d2da4b4a24e9'),
    'pad.spice': ('gf180mcu_ocd_io.tar.zst', 'libs.ref/gf180mcu_ocd_io/spice/gf180mcu_ocd_io.spice',
                  'b2f09400e286a12bd8741a441320add35636ca78a1c3ac2cb46ece3942894667'),
}
CORNERS = {
    'ss': ('125', '125C', '3.00', '2.97', 's', 'slow_slow',
           'f3e14150a9a48e5d1c5e3459ca69c4000be2c00d809a09f31652be4eb225b471'),
    'ff': ('-40', 'n40C', '3.60', '3.63', 'f', 'fast_fast',
           '6a257d47ef43807b1e3901061e996d7e8cb11bade3878672b5482800b7b17399'),
}
STA = 'RUN_2026-12-04_08-15-34/24-openroad-stapostpnr'


def file_hash(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def member(archives, archive, path, digest):
    data = subprocess.check_output(['tar', '-xOf', str(archives/archive), f'gf180mcuD/{path}'])
    require(hashlib.sha256(data).hexdigest() == digest, f'unverified member: {path}')
    return data


def verify_corner(archives, model, name):
    temp, temp_tag, core, io, process, condition, pad_hash = CORNERS[name]
    roots = [name, f'res_{name}', f'diode_{name}', f'moscap_{name}']
    children = {}

    def visit(section):
        if section in children:
            return
        blocks = re.findall(rf'(?msi)^\.lib[ \t]+{section}[ \t]*\n(.*?)^\.endl[ \t]+{section}\s*$', model)
        require(len(blocks) == 1, f'missing or ambiguous SPICE section {section}')
        refs = re.findall(r"(?im)^\.lib\s+'([^']+)'\s+(\w+)\s*$", blocks[0])
        total = re.findall(r'(?im)^\.(?:lib|include)\b', blocks[0])
        require(len(refs) == len(total) and all(f == 'sm141064.spice' for f, _ in refs),
                f'unverified model dependency in {section}')
        children[section] = [s for _, s in refs]
        for child in children[section]:
            visit(child)

    for root in roots:
        visit(root)
    require({f'nfet_03v3_{process}', f'pfet_03v3_{process}', 'nfet_06v0_t', 'pfet_06v0_t',
             'nfet_06v0_nvt_t'} <= set(children[name]), f'unverified active models for {name}')
    core_view = f'{name}_{temp_tag}_{core.replace(".", "v")}'
    pad_view = f'{name}_{temp_tag}_{io.replace(".", "v")}'
    pad_lib = f'gf180mcu_ocd_io__{pad_view}.lib'
    core_lib = f'gf180mcu_fd_sc_mcu7t5v0__{core_view}.lib'
    log_path = f'{STA}/nom_{core_view}/sta.log'
    with zipfile.ZipFile(archives/'GDS.zip') as gds:
        log = gds.read(log_path).decode()
    evidence = []
    for lib in (core_lib, pad_lib):
        lines = [line for line in log.splitlines() if line.startswith('Reading cell library')
                 and f"for the 'nom_{core_view}' corner" in line and f"/{lib}'" in line]
        require(len(lines) == 1, f'missing verified draft view: {lib}')
        evidence.extend(lines)
    lib = member(archives, 'gf180mcu_ocd_io.tar.zst', f'libs.ref/gf180mcu_ocd_io/lib/{pad_lib}', pad_hash).decode()
    patterns = [r'\bnom_temperature\s*:\s*(-?[\d.]+)', r'\bnom_voltage\s*:\s*([\d.]+)',
                r'\bpower_rail\("VDD",\s*([\d.]+)\)', r'\bpower_rail\("DVDD",\s*([\d.]+)\)']
    readings = [re.findall(pattern, lib) for pattern in patterns]
    require(all(values and {float(v) for v in values} == {float(expected)}
                for values, expected in zip(readings, (temp, io, io, io)))
            and re.findall(r'default_operating_conditions\s*:\s*"(\w+)"', lib) == [condition],
            f'wrong packaged Liberty condition or rail for {name}')
    return dict(status='verified', temperature_C=temp, core_V=core, io_V=io,
                OE_50_V=f'{float(core)/2:.3f}', PAD_50_V=f'{float(io)/2:.3f}',
                release_band_A=f'{float(io)/10000:.6f}', sections=roots, model_dependencies=children,
                draft_log=log_path, core_and_pad_reads=evidence, pad_lib_sha256=pad_hash,
                pad_lib_condition=condition, pad_lib_VDD_V=io, pad_lib_DVDD_V=io)


def deck(template, corner, a, ps):
    core, io = corner['core_V'], corner['io_V']
    replacements = {'@A@': str(a), '@STEP@': f'{ps}p', '.temp 25': f'.temp {corner["temperature_C"]}',
                    'Vcore VDD 0 3.30': f'Vcore VDD 0 {core}', 'Vio DVDD 0 3.30': f'Vio DVDD 0 {io}',
                    '3.3*@A@': f'{core}*{a}', '3.3*(1-@A@)': f'{io}*(1-{a})',
                    'PULSE(0 3.30': f'PULSE(0 {core}', '(3.3 - v(pad))': f'({io} - v(pad))',
                    'v(oe) VAL=1.65': f'v(oe) VAL={corner["OE_50_V"]}',
                    'toward_a VAL=1.65': f'toward_a VAL={corner["PAD_50_V"]}',
                    '1.65': corner['PAD_50_V'], '0.00033': corner['release_band_A']}
    for typical, selected in zip(('typical', 'res_typical', 'diode_typical', 'moscap_typical'), corner['sections']):
        replacements[f'/models/sm141064.spice {typical}'] = f'/models/sm141064.spice {selected}'
    # Replace in a single pass: the emitted voltages and sections aren't scanned again.
    pattern = '|'.join(re.escape(k) for k in replacements)
    rendered = re.sub(pattern, lambda hit: replacements[hit[0]], template)
    require(not re.search(r'@\w+@', rendered), 'unexpanded deck placeholder')
    return rendered


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    archives, out = args.archives.resolve(), args.output.resolve()
    out.mkdir()  # Never overwrite a prior experiment.
    preflight = dict(TT_reference='3af9c47f17ec5c1f75c0a40e7ca4f14f72d20664', archive_sha256={},
                     member_sha256={}, corners={})
    incomplete = False
    with tempfile.TemporaryDirectory(dir=out, prefix='models-') as scratch:
        models = Path(scratch)
        try:
            for archive, expected in ARCHIVES.items():
                got = file_hash(archives/archive)
                require(got == expected, f'unverified archive: {archive} (got {got})')
                preflight['archive_sha256'][archive] = got
            for filename, (archive, path, digest) in MEMBERS.items():
                (models/filename).write_bytes(member(archives, archive, path, digest))
                preflight['member_sha256'][f'{archive}:gf180mcuD/{path}'] = digest
            preflight['nodeinfo_commit'] = json.loads((models/'nodeinfo.json').read_text())['commit']
            template_path = HERE.parent/'oe'/'handoff.cir.in'
            template_hash = file_hash(template_path)
            require(template_hash == '7a7849196dc707278e688505ed9f5f21a262eaee244c565564115abc8519bcae',
                    'unchanged TT template at 3af9c47 required')
            preflight['TT_template_sha256'] = template_hash
            template = template_path.read_text()
            model = (models/'sm141064.spice').read_text()
            for name in CORNERS:
                try:
                    preflight['corners'][name] = verify_corner(archives, model, name)
                except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                    preflight['corners'][name] = dict(status='blocked', reason=str(exc))
            identity = subprocess.check_output(['docker', 'image', 'inspect', '--format',
                                               '{{.Id}} {{.Os}}/{{.Architecture}}', IMAGE], text=True).strip()
            require(identity == f'{IMAGE} linux/arm64', f'missing pinned simulator: {identity}')
            preflight['image'] = identity
            preflight['ngspice_version'] = subprocess.check_output(DOCKER+[IMAGE, '--version'], text=True).strip()
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
            preflight['global_blocker'] = str(exc)
            for name in CORNERS:
                record = preflight['corners'].setdefault(name, {})
                if record.get('status') != 'blocked':
                    record.update(status='blocked', reason=str(exc))
        preflight['method_sha256'] = {name: file_hash(HERE/name) for name in
                                      ('README.md', 'run.py', 'measure.py', 'test_measure.py')}
        write_json(out/'preflight.json', preflight)
        for name, corner in preflight['corners'].items():
            print(name, corner['status'], corner.get('reason', ''), flush=True)
            if corner['status'] != 'verified':
                incomplete = True
                continue
            for a in (0, 1):
                for ps in (10, 5):
                    path = out/name/f'a{a}-{ps}p'
                    path.mkdir(parents=True)
                    (path/'handoff.cir').write_text(deck(template, corner, a, ps))
                    with (path/'ngspice.log').open('w') as log:
                        run = subprocess.run(DOCKER + ['-v', f'{models}:/models:ro', '-v', f'{path}:/out:rw',
                                                      '-w', '/out', IMAGE, '-n', '-b', 'handoff.cir'],
                                             stdout=log, stderr=subprocess.STDOUT)
                    wave = path/'wave.txt'
                    if wave.exists():
                        with wave.open('rb') as src, (path/'wave.txt.gz').open('wb') as dst:
                            with gzip.GzipFile(filename='', fileobj=dst, mode='wb', mtime=0) as gz:
                                shutil.copyfileobj(src, gz)
                        wave.unlink()
                    try:
                        require(run.returncode == 0, f'ngspice exit {run.returncode}; see ngspice.log')
                        result = check(path, a, ps, float(corner['core_V']), float(corner['io_V']))
                    except (OSError, ValueError, EOFError) as exc:
                        result = dict(status='invalid', reason=str(exc))
                    write_json(path/'measured.json', result)
                    print(path.relative_to(out), result['status'], result.get('reason', result.get('missing', '')), flush=True)
                    incomplete |= result['status'] != 'measured'
    files = sorted(p for p in out.rglob('*') if p.is_file())
    (out/'SHA256SUMS').write_text(''.join(f'{file_hash(p)}  {p.relative_to(out)}\n' for p in files))
    return int(incomplete)


if __name__ == '__main__':
    raise SystemExit(main())
