"""Measure one OE pulse from PAD voltage and signed cell terminal current (SI)."""
import gzip
import json
import math
import re
import sys
from pathlib import Path

V = 3.30
BAND = 0.00033


def interpolate(left, right, col, level, target=0):
    f = (level - left[col]) / (right[col] - left[col])
    if not 0 <= f <= 1:
        raise ValueError('unbracketed crossing')
    return left[target] + f * (right[target] - left[target])


def edge(rows, col, level, rising):
    hits = [interpolate(p, q, col, level) for p, q in zip(rows, rows[1:])
            if (p[col] < level <= q[col] if rising else p[col] > level >= q[col])]
    if len(hits) != 1:
        raise ValueError(f'expected one crossing, column={col}, level={level}, rising={rising}: {hits}')
    return hits[0]


def released(samples, start):
    """Return (seconds, volts) at last signed ±BAND crossing into the band."""
    # samples = (time, pad, i). Linear interpolation is on signed I, not |I|:
    # a segment can cross both limits during one reversal.
    if abs(samples[-1][2]) >= BAND:
        raise ValueError('current never settled below the release criterion')
    for p, q in zip(reversed(samples[:-1]), reversed(samples[1:])):
        if abs(p[2]) >= BAND:
            level = math.copysign(BAND, p[2])
            t = interpolate(p, q, 2, level)
            if t < start or samples[-1][0] - t < 5e-9:
                break
            return t, interpolate(p, q, 2, level, target=1)
    raise ValueError('no sustained, bracketed release after OE fell')


def check(folder, a, step):
    if a not in (0, 1) or step not in (5, 10):
        raise ValueError('expected A in {0,1} and timestep 5 or 10 ps')
    wave = folder / 'wave.txt'
    with (wave.open() if wave.exists() else gzip.open(folder / 'wave.txt.gz', 'rt')) as f:
        if f.readline().split() != ['time', 'v(oe)', 'v(a)', 'v(bias)', 'v(pad)', 'i(vsense)', 'v(y)']:
            raise ValueError('unexpected columns')
        rows = [list(map(float, line.split())) for line in f]
    if not rows or any(len(r) != 7 or not all(map(math.isfinite, r)) for r in rows):
        raise ValueError('empty or nonfinite waveform')
    if not (0 <= rows[0][0] < step*1e-12 and abs(rows[-1][0]-180e-9) < 1e-14):
        raise ValueError('partial transient')
    if any(not 0 < q[0]-p[0] <= step*1.001e-12 for p, q in zip(rows, rows[1:])):
        raise ValueError('nonmonotonic time or sample gap larger than requested step')
    if any(abs(r[2]-V*a) > 1e-6 or abs(r[3]-V*(1-a)) > 1e-6 for r in rows):
        raise ValueError('A or opposite bias not as specified')
    log = (folder / 'ngspice.log').read_text()
    if re.search(r'(?im)^\s*(?:error:|run simulation\(s\) aborted|doAnalyses:|fatal)', log):
        raise ValueError('error in ngspice log')
    counts = re.findall(r'No\. of Data Rows\s*:\s*(\d+)', log)
    if counts != [str(len(rows))]:
        raise ValueError(f'transient row count mismatch: log={counts}, wave={len(rows)}')

    def at(ns):
        return min(rows, key=lambda r: abs(r[0] - ns*1e-9))

    for ns, on in ((10, False), (55, True), (178, False)):
        _, oe, _, bias, pad, current, y = at(ns)
        target = a*V if on else bias
        if abs(oe - V*on) > 1e-6 or abs(pad-target) > .1*V or abs(y-target) > .01*V:
            raise ValueError(f'wrong OE/PAD/Y state at {ns} ns')
        if abs(current - (pad-bias)/1000) > 1e-5:
            raise ValueError(f'current inconsistent with resistor on plateau at {ns} ns')
        if on and current*(2*a-1) < .00297:
            raise ValueError('missing loaded current of expected sign')
        if not on and abs(current) > 1e-5:
            raise ValueError(f'non-negligible terminal current on off plateau at {ns} ns')
    # Integrating KCL distinguishes the cell probe from measuring Rpull current:
    # both have the same steady value, but only the probe sees Cpad charging.
    residuals = []
    for begin, end in ((10, 55), (55, 178)):
        segment = [r for r in rows if begin*1e-9 <= r[0] <= end*1e-9]
        cap_i = [r[5] - (r[4]-r[3])/1000 for r in segment]
        charge = sum((q[0]-p[0])*(i+j)/2 for p, q, i, j in
                     zip(segment, segment[1:], cap_i, cap_i[1:]))
        residual = charge - 10e-12*(segment[-1][4]-segment[0][4])
        if abs(residual) > .01*10e-12*V:
            raise ValueError(f'probe, resistor and capacitor charge disagree ({begin}–{end} ns)')
        residuals.append(residual*1e12)
    for rising in (True, False):
        slew = abs(edge(rows, 1, .9*V, rising)-edge(rows, 1, .1*V, rising))
        if abs(slew - .5e-9) > 0.1e-12:
            raise ValueError('unexpected OE slew')
    up, down = (edge(rows, 1, V/2, rising) for rising in (True, False))
    if abs(up-20.3125e-9) > .1e-12 or abs(down-60.9375e-9) > .1e-12:
        raise ValueError('wrong OE pulse timing')
    enable = edge(rows, 4, V/2, bool(a)) - up
    ret = edge(rows, 4, V/2, not a) - down
    ti, vi = released([(r[0], r[4], r[5]) for r in rows], down)
    for key, seconds in [('enable50', enable), ('release_i', ti - down), ('return50', ret)]:
        m = re.findall(rf'(?im)^\s*{key}\s*=\s*([+0-9.e-]+)', log)
        if len(m) != 1 or seconds <= 0 or abs(float(m[0])-seconds) > 0.1e-12:
            raise ValueError(f'{key}: waveform {seconds} s vs ngspice {m}')
    return {'a': a, 'max_step_ps': step, 'rows': len(rows), 'enable_ns': enable*1e9,
            'release_ns': (ti-down)*1e9, 'pad_at_release_V': vi,
            'bias_return_ns': ret*1e9, 'driven_pad_V_at_55ns': at(55)[4],
            'terminal_mA_at_55ns': at(55)[5]*1e3, 'terminal_uA_at_178ns': at(178)[5]*1e6,
            'on_charge_residual_pC': residuals[0], 'off_charge_residual_pC': residuals[1]}


if __name__ == '__main__':
    print(json.dumps(check(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])), indent=2))
