"""Cross-check ngspice .meas delays against independent 50% waveform crossings."""
import gzip
import json
import math
import re
import sys
from pathlib import Path

VDD = 3.3


def edge(rows, col, threshold, rising):
    crossings = []
    for left, right in zip(rows, rows[1:]):
        a, b = left[col], right[col]
        crossed = a < threshold <= b if rising else a > threshold >= b
        if crossed:
            crossings.append(left[0] + (right[0] - left[0]) * (threshold - a) / (b - a))
    if len(crossings) != 1:
        raise ValueError(f'column {col}: expected one {threshold:g} V crossing, rising={rising}; got {len(crossings)}')
    return crossings[0]


def check(folder):
    wave = folder / 'wave.txt'
    if wave.exists():
        lines = wave.read_text().splitlines()
    else:
        with gzip.open(folder / 'wave.txt.gz', 'rt') as stream:
            lines = stream.read().splitlines()
    if lines[0].split() != ['time', 'v(a)', 'v(pad0)', 'v(pad1)', 'v(y0)', 'v(y1)']:
        raise ValueError('unexpected waveform columns')
    rows = [list(map(float, line.split())) for line in lines[1:]]
    if not rows or any(len(row) != 6 or not all(map(math.isfinite, row)) for row in rows):
        raise ValueError('missing or nonfinite data')
    if rows[-1][0] < 79.99e-9 or any(b[0] <= a[0] for a, b in zip(rows, rows[1:])):
        raise ValueError('incomplete or nonmonotonic waveform')
    log = (folder / 'ngspice.log').read_text()
    if re.search(r'(?im)^\s*(?:error:|run simulation\(s\) aborted|doAnalyses:)', log):
        raise ValueError('ngspice reported an error; do not use its measurements')
    # Sanity checks on the applied pulse, both driven pads, and the enabled receiver.
    for ns, expected in ((15, 0), (40, VDD), (75, 0)):
        sample = min(rows, key=lambda row: abs(row[0] - ns * 1e-9))
        if abs(sample[4]) > 0.01 * VDD:
            raise ValueError(f'IE=0 receiver did not remain low near {ns} ns')
        if any(abs(sample[col] - expected) > 0.01 * VDD for col in (1, 2, 3, 5)):
            raise ValueError(f'unsettled or wrong level near {ns} ns: {sample}')
    result = {}
    for rising in (True, False):
        direction = 'rise' if rising else 'fall'
        slew = abs(edge(rows, 1, 0.9 * VDD, rising) - edge(rows, 1, 0.1 * VDD, rising))
        if not math.isclose(slew, 0.5e-9, abs_tol=0.1e-12, rel_tol=0):
            raise ValueError(f'incorrect {direction} A slew: {slew} s')
        a50 = edge(rows, 1, VDD / 2, rising)
        for ie, col in ((0, 2), (1, 3)):
            key = f'delay_{direction}_ie{ie}'
            seconds = edge(rows, col, VDD / 2, rising) - a50
            found = re.findall(rf'(?im)^\s*{key}\s*=\s*([+0-9.e-]+)', log)
            if len(found) != 1 or seconds <= 0 or not math.isclose(float(found[0]), seconds, abs_tol=0.1e-12, rel_tol=0):
                raise ValueError(f'{key}: waveform {seconds} s disagrees with .meas {found}')
            result[key + '_ns'] = seconds * 1e9
    return result


if __name__ == '__main__':
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
