#!/usr/bin/env python3
"""Read-only nine-corner SPI budget analysis; not stage/sign-off evidence.

Uses the pinned LibreLane image's OpenSTA, read-only layout/liberty mounts,
no remapping, no physical changes. Output directory must be new.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

IMAGE = 'ghcr.io/librelane/librelane:3.0.14'
TOP = 'tt_um_starhopp3r_smolcpu'
PVTS = ('tt_025C_3v30', 'ss_125C_3v00', 'ff_n40C_3v60')


def section(text, name):
    marker = f'=== {name} ===\n'
    assert text.count(marker) == 1, name
    return text.split(marker)[1].split('===')[0]


def slacks(text):
    result = [float(x) for x in re.findall(r'(-?[\d.]+)\s+slack \((?:MET|VIOLATED)\)', text)]
    assert len(result) == 2, 'expected min and max paths'
    assert 'Path Type: min' in text and 'Path Type: max' in text
    return result  # hold, setup


def receive_pin(netlist, signal):
    # Re-discover after synthesis; numeric instance names are not stable.
    cells = re.findall(r'gf180mcu_fd_sc_mcu7t5v0__(dffnq_\d+)\s+(\S+)\s*\((.*?)\);', netlist, re.S)
    hits = [name + '/D' for _, name, ports in cells
            if re.search(r'\.Q\(\\' + re.escape(signal) + r'\s*\)', ports)]
    assert len(hits) == 1, (signal, hits)
    return hits[0]


def analyze(text, recovery):
    assert not re.search(r'^Error:', text, re.M), 'STA error'
    delays = {}
    for port in ('sck', 'mosi', 'flash', 'ram'):
        for mode in ('min_rise', 'max_rise', 'min_fall', 'max_fall'):
            b = section(text, f'generic {port} {mode}')
            arrival = float(re.search(r'([\d.]+)\s+data arrival time', b)[1])
            edge = float(re.search(r'([\d.]+)\s+clock clk \((?:rise|fall) edge\)', b)[1])
            delays[port, mode] = arrival - edge
    def d(port, mode):
        return delays[port, mode]
    gate_h, gate_s = slacks(section(text, 'gate'))
    # Full MOSI required-clock path must really traverse the physical SCK gate.
    mosi = section(text, 'MOSI')
    assert 'sck_gate/Q' in mosi and 'clock spi_sck (rise edge)' in mosi
    h, s = slacks(mosi)
    out = dict(gate_setup_ns=gate_s, gate_hold_ns=gate_h,
               mosi_max_external_skew_ns=s+20-2,
               mosi_min_external_skew_ns=20+2-h)
    for device, valid in [('FLASH', 6.0), ('RAM', 5.5)]:
        b = section(text, 'MISO '+device)
        assert 'clock spi_sck (fall edge)' in b
        assert 'clock network delay (propagated)' in b
        h, s = slacks(b)
        out[device.lower()+'_miso_max_roundtrip_ns'] = s+20-valid
        out[device.lower()+'_miso_min_roundtrip_ns'] = 20-h-1.5
    # Independent earliest/latest bounds, no common-path correlation credit.
    out.update(
        high_min_ns=50+d('sck','min_fall')-d('sck','max_rise'),
        high_max_ns=50+d('sck','max_fall')-d('sck','min_rise'),
        low_min_ns=50+d('sck','min_rise')-d('sck','max_fall'),
        low_max_ns=50+d('sck','max_rise')-d('sck','min_fall'),
        flash_select_setup_ns=50+d('sck','min_rise')-d('flash','max_fall'),
        ram_select_setup_ns=50+d('sck','min_rise')-d('ram','max_fall'),
        ram_last_rise_to_release_ns=150+d('ram','min_rise')-d('sck','max_rise'),
        ram_last_fall_to_release_ns=100+d('ram','min_rise')-d('sck','max_fall'),
        flash_last_fall_to_release_ns=100+d('flash','min_rise')-d('sck','max_fall'),
        ram_cs_low_max_ns=4100+d('ram','max_rise')-d('ram','min_fall'),
        flash_to_ram_min_ns=200+d('ram','min_fall')-d('flash','max_rise'),
        ram_to_flash_min_ns=100*recovery+d('flash','min_fall')-d('ram','max_rise'))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final', type=Path, required=True)
    parser.add_argument('--lib-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ram-recovery-cycles', type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    final, libs, dest = args.final.resolve(), args.lib_dir.resolve(), args.output.resolve()
    script = Path(__file__).with_suffix('.tcl')
    netlist = final / 'nl' / (TOP+'.nl.v')
    sdc = final / 'sdc' / (TOP+'.sdc')
    assert re.search(r'create_clock -name clk -period 100\.0+ ', sdc.read_text()), '100 ns only'
    assert 'set_clock_uncertainty 0.2500 clk' in sdc.read_text()
    pins = {device: receive_pin(netlist.read_text(), sig)
            for device, sig in [('FLASH', 'instruction[0]'), ('RAM', 'ram_rx[0]')]}
    files = [netlist, sdc, script, Path(__file__)]
    files += [final/'spef'/rc/f'{TOP}.{rc}.spef' for rc in ('min','nom','max')]
    files += [libs/f'gf180mcu_fd_sc_mcu7t5v0__{pvt}.lib' for pvt in PVTS]
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    dest.mkdir(parents=True, exist_ok=False)
    image = subprocess.check_output(['docker','image','inspect',IMAGE,'--format','{{.Id}}'], text=True).strip()
    manifest = dict(image=IMAGE, image_id=image, hashes=hashes, receive_pins=pins,
                    ram_recovery_cycles=args.ram_recovery_cycles, signoff=False)
    (dest/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    results = {}
    for rc in ('min','nom','max'):
        for pvt in PVTS:
            corner = rc+'_'+pvt
            cmd = ['docker','run','--rm','-i','--pull=never',
                   '-v',f'{final}:/layout:ro','-v',f'{libs}:/libpdk:ro',
                   '-e',f'RC={rc}','-e',f'PVT={pvt}']
            for device, pin in pins.items():
                cmd += ['-e',f'{device}_D={pin}']
            cmd += [IMAGE,'sta','-exit','/dev/stdin']
            proc = subprocess.run(cmd, input=script.read_text(), text=True, capture_output=True)
            text = proc.stdout + proc.stderr
            (dest/(corner+'.rpt')).write_text(text)
            assert proc.returncode == 0, (corner, proc.returncode)
            results[corner] = analyze(text, args.ram_recovery_cycles)
            print(corner, 'RAM->flash lower bound:', results[corner]['ram_to_flash_min_ns'])
    (dest/'budgets.json').write_text(json.dumps(results, indent=2)+'\n')
    assert all(hashlib.sha256(p.read_bytes()).hexdigest() == hashes[str(p)] for p in files)
    print('Unchanged inputs verified. External paths remain UNRESOLVED; see reports.')


if __name__ == '__main__':
    main()
