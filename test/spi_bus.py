# SPDX-License-Identifier: Apache-2.0
"""Single-SPI bench devices and a passive pin scoreboard. All times are ps."""

from dataclasses import dataclass, field

FLASH_CS = 0x01
MOSI = 0x02
MISO = 0x04
SCK = 0x08
RAM_CS = 0x40


class _Memory:
    def __init__(self, select, delay_ps):
        if delay_ps < 0:
            raise ValueError('negative MISO delay')
        self.select = select
        self.delay_ps = delay_ps
        self.selected = False
        self.sck = False
        self.pending = None
        self.bit = None

    @property
    def launch_due_ps(self):
        return None if self.pending is None else self.pending[0]

    def miso(self, now_ps):
        if self.pending is not None and now_ps >= self.pending[0]:
            _, self.bit = self.pending
            self.pending = None
        return self.bit

    def observe(self, now_ps, out, reset_sampled=False):
        selected = not bool(out & self.select)
        sck = bool(out & SCK)
        self.miso(now_ps)
        if selected and not self.selected:
            self.count = self.word = 0
            self.payload = None
            self.aborted = False
        if self.selected:
            self.aborted |= reset_sampled
            if not selected:
                if not self.aborted:
                    self._finish()
                self.pending = self.bit = None
            elif not self.aborted:
                if sck and not self.sck:
                    self.count += 1
                    self.word = (self.word << 1) | bool(out & MOSI)
                    if self.count == 32:
                        self.payload = self._read(self.word >> 24, self.word & 0xFFFFFF)
                if not sck and self.sck and self.payload is not None:
                    i = self.count - 32
                    if 0 <= i < len(self.payload) * 8:
                        bit = (self.payload[i // 8] >> (7 - i % 8)) & 1
                        self.pending = now_ps + self.delay_ps, bit
        self.selected, self.sck = selected, sck

    def _finish(self):
        pass


class Flash(_Memory):
    def __init__(self, image, *, delay_ps=6000):
        super().__init__(FLASH_CS, delay_ps)
        self.image = bytes(image)

    def _read(self, opcode, addr):
        if opcode == 3 and addr < 0x2000 and not addr % 2:
            # Unprogrammed bytes read erased; do not alias an out-of-image address.
            return self.image[addr:addr + 4].ljust(4, b'\xff')
        return None


class RamA(_Memory):
    def __init__(self, initial=b'', *, delay_ps=5500):
        super().__init__(RAM_CS, delay_ps)
        if len(initial) > 256:
            raise ValueError('RAM A image exceeds 256 bytes')
        self.data = bytearray(initial.ljust(256, b'\0'))

    def _read(self, opcode, addr):
        if opcode == 3 and addr < 256:
            return bytes([self.data[addr]])
        return None

    def _finish(self):
        if self.count == 40 and self.word >> 32 == 2:
            addr = (self.word >> 8) & 0xFFFFFF
            if addr < 256:
                self.data[addr] = self.word & 0xFF


class SpiViolation(AssertionError):
    pass


def require(condition, message):
    if not condition:
        raise SpiViolation(message)


@dataclass
class Frame:
    device: str
    start_ps: int
    recovery_ps: int | None
    rises_ps: list[int] = field(default_factory=list)
    falls_ps: list[int] = field(default_factory=list)
    bits: list[int] = field(default_factory=list)
    miso_bits: list[int | None] = field(default_factory=list)
    end_ps: int | None = None
    aborted: bool = False
    continuation_address: int | None = None  # No header was transmitted for this word.

    @property
    def byte_address(self):
        if self.continuation_address is not None:
            return self.continuation_address
        return int.from_bytes(self.header[1:], 'big')

    @property
    def pulses(self):
        return len(self.rises_ps)

    @property
    def header(self):
        return self.mosi_bytes[:4] if self.continuation_address is None else b''

    @property
    def mosi_bytes(self):
        return bytes(int(''.join(map(str, self.bits[i:i+8])), 2)
                     for i in range(0, len(self.bits) - 7, 8))

    @property
    def first_rise_ps(self):
        return self.rises_ps[0] if self.rises_ps else None

    @property
    def last_rise_ps(self):
        return self.rises_ps[-1] if self.rises_ps else None

    @property
    def last_fall_ps(self):
        return self.falls_ps[-1] if self.falls_ps else None

    @property
    def setup_ps(self):
        return self.first_rise_ps - self.start_ps if self.rises_ps else None

    @property
    def hold_ps(self):
        return self.end_ps - self.last_fall_ps if self.falls_ps and self.end_ps is not None else None

    @property
    def low_ps(self):
        return self.end_ps - self.start_ps if self.end_ps is not None else None


class SpiMonitor:
    """Checks CPU-owned pins only; does not use device state or expected PC."""

    RAM_MAX_LOW_PS = 8_000_000

    def __init__(self, *, allow_pair=False):
        self.allow_pair = allow_pair
        self.frames = []
        self.active = None
        self.last_end_ps = None
        self.prev_out = 0xF1
        self.mosi_change_ps = self.mosi_sample_ps = None

    @property
    def watchdog_due_ps(self):
        if self.active and self.active.device == 'ram':
            # The bound is inclusive. Wake one simulator tick after it.
            return self.active.start_ps + self.RAM_MAX_LOW_PS + 1
        return None

    def watchdog(self, now_ps):
        due = self.watchdog_due_ps
        require(due is None or now_ps < due, 'RAM CS-low timeout (> 8000 ns)')

    @staticmethod
    def _phase(duration, label):
        require(45_000 <= duration <= 55_000, f'{label}: {duration} ps, expected 45–55 ns')

    def observe(self, now_ps, out, oe, reset_sampled=False, miso=None):
        self.watchdog(now_ps)
        require(oe == 0xFB, f'uio_oe = {oe:#04x}, expected 0xfb')
        require(out & 0xB4 == 0xB0, f'invalid SPI sidebands: {out:#04x}')
        selects = out & (FLASH_CS | RAM_CS)
        require(selects != 0, 'simultaneous flash and RAM selects')
        device = {RAM_CS: 'flash', FLASH_CS: 'ram'}.get(selects)
        sck = bool(out & SCK)
        old_sck = bool(self.prev_out & SCK)
        frame = self.active
        if frame:
            frame.aborted |= reset_sampled
            require(device is None or device == frame.device, 'select switched without recovery')
        if (out ^ self.prev_out) & MOSI:
            if self.mosi_sample_ps is not None:
                require(now_ps - self.mosi_sample_ps >= 2000, 'MOSI hold below 2 ns')
            self.mosi_change_ps = now_ps
        if frame is None and device:
            require(not reset_sampled, 'select asserted during sampled reset')
            require(not sck, 'SCK high at select assertion')
            recovery = None if self.last_end_ps is None else now_ps - self.last_end_ps
            require(recovery is None or recovery >= 100_000, 'CS recovery below 100 ns')
            frame = self.active = Frame(device, now_ps, recovery)
        if frame and sck != old_sck:
            if sck:
                require(device is not None and not frame.aborted, 'unexpected SCK rise at deselect/reset')
                self._rise(frame, now_ps, out, miso)
            else:
                self._phase(now_ps - frame.last_rise_ps, 'SCK high')
                frame.falls_ps.append(now_ps)
        if device is None:
            require(out == 0xF1, f'idle uio_out = {out:#04x}, expected 0xf1')
            if frame:
                self._end(frame, now_ps)
        self.prev_out = out

    def _rise(self, frame, now_ps, out, miso):
        if frame.pulses:
            self._phase(now_ps - frame.last_fall_ps, 'SCK low')
        else:
            self._phase(now_ps - frame.start_ps, 'CS setup')
        n = frame.pulses + 1
        limit = (64 if self.allow_pair else 48) if frame.device == 'flash' else 40
        require(n <= limit, 'extra SCK rising edge')
        if n == 49:
            opcode_bits = frame.miso_bits[32:40]
            mov = opcode_bits == [0, 0, 0, 0, 0, 1, 0, 1]
            ldi = opcode_bits[:4] == [0, 0, 0, 1]
            out_word = opcode_bits == [0, 1, 1, 0, 0, 0, 1, 1]
            require((mov or ldi or out_word) and frame.byte_address < 0x1FFE,
                    'continuation after non-MOV/LDI/OUT or wrap')
        if n <= 32 or frame.header[0] == 2:
            if self.mosi_change_ps is not None:
                require(now_ps - self.mosi_change_ps >= 2000, 'MOSI setup below 2 ns')
            self.mosi_sample_ps = now_ps
        frame.rises_ps.append(now_ps)
        frame.bits.append(int(bool(out & MOSI)))
        frame.miso_bits.append(miso)
        if n == 32:
            opcode, *addr_bytes = frame.header
            addr = int.from_bytes(addr_bytes, 'big')
            if frame.device == 'flash':
                require(opcode == 3 and addr < 0x2000 and addr % 2 == 0, 'invalid flash fetch header')
            else:
                require(opcode in (2, 3) and addr < 256, 'invalid RAM header')

    def _end(self, frame, now_ps):
        frame.end_ps = now_ps
        if not frame.aborted:
            expected = ((48, 64) if self.allow_pair else (48,)) if frame.device == 'flash' else (40,)
            require(frame.pulses == len(frame.falls_ps) and frame.pulses in expected, 'incomplete SPI frame')
            if self.allow_pair and frame.device == 'flash':
                require(frame.hold_ps >= 100_000, 'flash CS tail below 100 ns')
            if frame.device == 'ram':
                require(frame.hold_ps >= 100_000, 'RAM CS hold below 100 ns')
                if frame.header[0] == 3:
                    require(now_ps - frame.last_rise_ps >= 150_000, 'RAM read tail below 150 ns')
        self.frames.append(frame)
        self.active = None
        self.last_end_ps = now_ps


class CpuSpiMonitor:
    """Physical transactions in physical.frames; individual word/RAM events in frames.

    A continuation has 16 wire bits and NO header or CS recovery. Its address
    follows from the one observed physical header, never the expected PC.
    """
    def __init__(self):
        self.physical = SpiMonitor(allow_pair=True)
        self.frames = []

    @property
    def active(self):
        return self.physical.active

    @property
    def watchdog_due_ps(self):
        return self.physical.watchdog_due_ps

    def observe(self, now_ps, out, oe, reset_sampled=False, miso=None):
        f = self.active
        before = 0 if f is None else f.pulses
        self.physical.observe(now_ps, out, oe, reset_sampled, miso)
        if f is None:
            return
        if before == 48 and f.pulses == 49:
            self.frames.append(Frame('flash', f.start_ps, f.recovery_ps,
                                     f.rises_ps[:48], f.falls_ps[:48], f.bits[:48],
                                     f.miso_bits[:48], f.falls_ps[47]))
        if self.active is None:
            if f.device == 'flash' and f.pulses > 48:
                self.frames.append(Frame('flash', f.falls_ps[47], None,
                                         f.rises_ps[48:], f.falls_ps[48:], f.bits[48:],
                                         f.miso_bits[48:], f.end_ps, f.aborted, f.byte_address + 2))
            else:
                self.frames.append(f)
