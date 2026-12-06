"""Split-rail adaptation of ../oe/measure.py at 3af9c47. Samples use SI units."""
import gzip
import json
import math
import re
import sys
from pathlib import Path

class Missing(ValueError):
    """No resolved endpoint, distinct from an invalid waveform or cross-check."""


def interpolate(left, right, col, level, target=0):
    f = (level - left[col]) / (right[col] - left[col])
    if not 0 <= f <= 1:
        raise ValueError('unbracketed crossing')
    return left[target] + f * (right[target] - left[target])


def edge(rows, col, level, rising):
    hits = [interpolate(p, q, col, level) for p, q in zip(rows, rows[1:])
            if (p[col] < level <= q[col] if rising else p[col] > level >= q[col])]
    if len(hits) != 1:
        raise Missing(f'expected one crossing, column={col}, level={level}, rising={rising}: got {len(hits)}')
    return hits[0]


def released(samples, start, band):
    """Return (time, PAD voltage, signed threshold) at sustained final entry."""
    if abs(samples[-1][2]) >= band:
        raise Missing('terminal current outside release band at end of capture')
    for p, q in zip(reversed(samples[:-1]), reversed(samples[1:])):
        if abs(p[2]) >= band:
            level = math.copysign(band, p[2])
            t = interpolate(p, q, 2, level)
            if t < start:
                break
            if samples[-1][0] - t < 5e-9:
                raise Missing('less than 5 ns observation after entry')
            return t, interpolate(p, q, 2, level, target=1), level
    raise Missing('no bracketed entry after OE fell')


def log_delays(log, key):
    return [float(v) for v in re.findall(rf'(?im)^\s*{key}\s*=\s*([+0-9.e-]+)', log)]


def compare(log, key, seconds):
    found = log_delays(log, key)
    if len(found) != 1 or seconds <= 0 or abs(found[0]-seconds) > 0.1e-12:
        raise ValueError(f'{key}: waveform {seconds} s vs ngspice {found}')


def release_delay(samples, down, log, band):
    t, pad, level = released(samples, down, band)
    delay = t - down
    key, other = ('release_pos', 'release_neg') if level > 0 else ('release_neg', 'release_pos')
    compare(log, key, delay)
    # A rebound may reach the opposite signed threshold as well. It cannot be later.
    if any(x > delay + .1e-12 for x in log_delays(log, other)):
        raise ValueError(f'{other} follows claimed final entry')
    return delay*1e9, pad, level*1e3


def check(folder, a, step, core, io):
    if a not in (0, 1) or step not in (5, 10):
        raise ValueError('expected A in {0,1} and timestep 5 or 10 ps')
    if not all(math.isfinite(v) and v > 0 for v in (core, io)):
        raise ValueError('invalid rails')
    band = io/10000
    # Deliberately open only the manifest-named file; an unpacked copy is not evidence.
    with gzip.open(folder / 'wave.txt.gz', 'rt') as f:
        if f.readline().split() != ['time', 'v(oe)', 'v(a)', 'v(bias)', 'v(pad)', 'i(vsense)', 'v(y)']:
            raise ValueError('unexpected columns')
        rows = [list(map(float, line.split())) for line in f]
    if not rows or any(len(r) != 7 or not all(map(math.isfinite, r)) for r in rows):
        raise ValueError('empty or nonfinite waveform')
    if not (0 <= rows[0][0] < step*1e-12 and abs(rows[-1][0]-180e-9) < 1e-14):
        raise ValueError('partial transient')
    if any(not 0 < q[0]-p[0] <= step*1.001e-12 for p, q in zip(rows, rows[1:])):
        raise ValueError('nonmonotonic time or sample gap larger than requested step')
    if any(abs(r[2]-core*a) > 1e-6 or abs(r[3]-io*(1-a)) > 1e-6 for r in rows):
        raise ValueError('A or opposite bias not as specified')
    log = (folder / 'ngspice.log').read_text()
    if re.search(r'(?im)^\s*(?:error:|run simulation\(s\) aborted|doAnalyses:|fatal)', log):
        raise ValueError('error in ngspice log')
    counts = re.findall(r'No\. of Data Rows\s*:\s*(\d+)', log)
    if counts != [str(len(rows))]:
        raise ValueError(f'transient row count mismatch: log={counts}, wave={len(rows)}')
    for rising in (True, False):
        slew = abs(edge(rows, 1, .9*core, rising)-edge(rows, 1, .1*core, rising))
        if abs(slew - .5e-9) > 0.1e-12:
            raise ValueError('unexpected OE slew')
    up, down = (edge(rows, 1, core/2, rising) for rising in (True, False))
    if abs(up-20.3125e-9) > .1e-12 or abs(down-60.9375e-9) > .1e-12:
        raise ValueError('wrong OE pulse timing')

    # Report endpoints separately: a missing release need not erase a valid enable.
    missing = {}
    def pad_delay(name, rising, reference):
        try:
            delay = edge(rows, 4, io/2, rising) - reference
        except Missing as exc:
            missing[name] = str(exc)
            return None
        compare(log, name, delay)
        return delay*1e9

    enable = pad_delay('enable50', bool(a), up)
    ret = pad_delay('return50', not a, down)
    try:
        release, vi, threshold = release_delay([(r[0], r[4], r[5]) for r in rows], down, log, band)
    except Missing as exc:
        missing['release'] = str(exc)
        release = vi = threshold = None

    def at(ns):
        return min(rows, key=lambda r: abs(r[0] - ns*1e-9))

    plateau_issues = []
    for ns, on in ((10, False), (55, True), (178, False)):
        _, oe, _, bias, pad, current, y = at(ns)
        high = a if on else 1-a
        if abs(oe - core*on) > 1e-6:
            raise ValueError(f'wrong OE state at {ns} ns')
        if abs(pad-high*io) > .1*io or abs(y-high*core) > .01*core:
            plateau_issues.append(f'wrong PAD/Y state at {ns} ns')
        if abs(current - (pad-bias)/1000) > 1e-5:
            plateau_issues.append(f'current inconsistent with settled resistor at {ns} ns')
        if on and current*(2*a-1) < .9*io/1000:
            plateau_issues.append('missing loaded current of expected sign')
        if not on and abs(current) > 1e-5:
            plateau_issues.append(f'non-negligible terminal current at {ns} ns')
    if plateau_issues and not missing:
        raise ValueError('; '.join(plateau_issues))

    # Both branches have the same DC current. Check the capacitor charge as well.
    residuals = []
    for begin, end in ((10, 55), (55, 178)):
        segment = [r for r in rows if begin*1e-9 <= r[0] <= end*1e-9]
        cap_i = [r[5] - (r[4]-r[3])/1000 for r in segment]
        charge = sum((q[0]-p[0])*(i+j)/2 for p, q, i, j in
                     zip(segment, segment[1:], cap_i, cap_i[1:]))
        residual = charge - 10e-12*(segment[-1][4]-segment[0][4])
        if abs(residual) > .01*10e-12*io:
            raise ValueError(f'probe, resistor and capacitor charge disagree ({begin}–{end} ns)')
        residuals.append(residual*1e12)
    return {'status': 'missing' if missing else 'measured', 'missing': missing,
            'plateau_issues': plateau_issues, 'a': a, 'max_step_ps': step, 'rows': len(rows),
            'core_V': core, 'io_V': io, 'oe_threshold_V': core/2, 'pad_threshold_V': io/2,
            'release_band_mA': band*1000, 'enable_ns': enable, 'release_ns': release,
            'pad_at_release_V': vi, 'release_observation_ns': None if release is None else
            (rows[-1][0]-down)*1e9-release,
            'terminal_mA_at_release': threshold, 'bias_return_ns': ret,
            'driven_pad_V_at_55ns': at(55)[4], 'terminal_mA_at_55ns': at(55)[5]*1e3,
            'terminal_uA_at_178ns': at(178)[5]*1e6,
            'on_charge_residual_pC': residuals[0], 'off_charge_residual_pC': residuals[1]}


if __name__ == '__main__':
    if len(sys.argv) != 6:
        sys.exit('usage: measure.py CAPTURE_DIR A STEP_PS CORE_V IO_V')
    try:
        result = check(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]),
                       float(sys.argv[4]), float(sys.argv[5]))
    except (OSError, ValueError, EOFError) as exc:
        result = {'status': 'invalid', 'reason': str(exc)}
    print(json.dumps(result, indent=2, allow_nan=False))
    sys.exit(0 if result['status'] == 'measured' else 1)
