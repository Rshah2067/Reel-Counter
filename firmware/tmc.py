"""TMC2209 set-up over its one-wire UART (address 0)."""


def crc8(data):
    c = 0
    for b in data:
        for _ in range(8):
            c = ((c << 1) ^ 0x07) & 0xFF if ((c >> 7) ^ (b & 1)) else (c << 1) & 0xFF
            b >>= 1
    return c


def write_frame(reg, value, addr=0):
    d = bytes([5, addr, reg | 0x80, value >> 24 & 255, value >> 16 & 255, value >> 8 & 255, value & 255])
    return d + bytes([crc8(d)])


def read_frame(reg, addr=0):
    d = bytes([5, addr, reg])
    return d + bytes([crc8(d)])


def parse_reply(buf, reg):
    """Finds the reply to a read in what came back (our own bytes are echoed first)."""
    for i in range(len(buf) - 7):
        f = buf[i:i + 8]
        if f[0] == 5 and f[1] == 0xFF and f[2] == reg and crc8(f[:7]) == f[7]:
            return f[3] << 24 | f[4] << 16 | f[5] << 8 | f[6]
    return None


GCONF, IFCNT, IHOLD_IRUN, TPOWERDOWN, CHOPCONF = 0x00, 0x02, 0x10, 0x11, 0x6C
SETUP = (
    (GCONF, 0x1C0),             # UART on, microsteps from the register, quiet mode, internal reference
    (CHOPCONF, 0x14010053),     # 16 microsteps, smoothed to 256
    (IHOLD_IRUN, 6 << 16 | 31 << 8 | 8),    # run at full scale: 0.47 A RMS with the 0.47 ohm sense resistors
    (TPOWERDOWN, 20),
)


def setup(uart, sleep_ms):
    """True when the driver took every setting."""
    def ask(reg):
        while uart.any():
            uart.read()
        uart.write(read_frame(reg))
        sleep_ms(5)
        return parse_reply(uart.read() or b"", reg)
    before = ask(IFCNT)
    for reg, val in SETUP:
        uart.write(write_frame(reg, val))
        sleep_ms(2)
    after = ask(IFCNT)
    return before is not None and after is not None and (after - before) & 255 == len(SETUP)
