#!/usr/bin/env python3
"""Talk to a Double 1 (maybe 2) base over Bluetooth serial, from Linux. No iPad.

  double.py test             check the packet code against a recorded exchange, no robot needed
  double.py info  <address>  firmware, serial number, battery, charging, kickstands, pole
  double.py watch <address>  the same status once a second

Read-only on purpose: nothing here moves the robot. Not tried on a real base yet.

Protocol worked out and confirmed on a Double 1 by c-base:
https://github.com/c-base/double-robot-rs (MIT or Apache-2.0). This is a separate Python version.
"""
import socket, sys, time

FIRE, ASK, ACK = 1, 2, 3
STATUS_REQ, STATUS, VERSION_REQ, VERSION = 0x1f, 0x20, 0x25, 0x26
# Never send: balance constants, or the bootloader (0x13 0x15 0x17 0x19 0x1b).
STANDS = {1: 'down', 2: 'up', 3: 'up', **dict.fromkeys((4, 5, 6), 'going down'), **dict.fromkeys(range(7, 12), 'going up')}

def body(kind, cmd, data=b''):
    n = len(data) + 6
    return bytes([n >> 8, n & 255, kind, cmd]) + data

def encode(kind, cmd, data=b''):
    b = body(kind, cmd, data)
    return b'\0\0' + b''.join(bytes([1, x]) for x in b + bytes([sum(b) & 255]))

class Decoder:
    """Feed it bytes as they arrive, in any chunks. Gives back (kind, command, data, checksum)."""
    def __init__(self): self.half = None; self.raw = None
    def feed(self, chunk):
        for x in chunk:
            if self.half is None:
                self.half = x; continue
            mark, self.half = self.half, None
            if mark == 0 and x == 0: self.raw = bytearray(); continue
            if mark != 1:                       # out of step: treat this byte as the start of a pair
                self.raw, self.half = None, x; continue
            if self.raw is None: continue
            self.raw.append(x)
            if len(self.raw) >= 2:
                n = self.raw[0] << 8 | self.raw[1]
                if not 6 <= n <= 512: self.raw = None
                elif len(self.raw) == n - 1:
                    r, self.raw = bytes(self.raw), None
                    if sum(r[:-1]) & 255 == r[-1]: yield r[2], r[3], r[4:-1], r[-1]

def status(d):
    return dict(battery=d[0], pole=d[1], kickstands=STANDS.get(d[2], f'unknown ({d[2]})'), charging=bool(d[3]),
                full=bool(d[8]) if len(d) > 8 else None, raw=d.hex(' '))

class Base:
    def __init__(self, address, channel=1):
        self.s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        self.s.settimeout(20); self.s.connect((address, channel)); self.s.settimeout(.2); self.dec = Decoder()
    def ask(self, kind, cmd, want, wait=3):
        for _ in range(3):
            self.s.sendall(encode(kind, cmd)); end = time.time() + wait
            while time.time() < end:
                try: chunk = self.s.recv(256)
                except socket.timeout: continue
                if not chunk: raise ConnectionError('the base closed the link')
                for k, c, d, key in self.dec.feed(chunk):
                    if k == ASK: self.s.sendall(encode(ACK, c, bytes([key])))
                    if c == want and k != ACK: return d
        raise TimeoutError(f'no answer to command {cmd:#04x}')
    def version(self):
        d = self.ask(ASK, VERSION_REQ, VERSION)
        return dict(hardware=d[0], firmware=d[1], bootloader=d[2], serial=d[3:].decode('ascii', 'replace'))
    def status(self): return status(self.ask(FIRE, STATUS_REQ, STATUS))

def test():
    assert encode(FIRE, STATUS_REQ).hex() == '0000010001060101011f0126'
    assert encode(ASK, VERSION_REQ).hex() == '00000100010601020125012d'
    rx = bytes.fromhex('0000 0100 0107 0103 0125 012d 015c 0000 0100 0112 0102 0126 0104 0116 0103 0131 0130 012d 0130 0130 0134 0139 0138 0132 011c'
                       '0000 0100 0115 0102 0120 0118 0100 0101 0101 0101 0100 0100 0100 0100 0100 0100 0100 0100 0101 0100 0153')
    for size in (1, 2, 3, 7, 999):
        d = Decoder(); got = [p for i in range(0, len(rx), size) for p in d.feed(rx[i:i + size])]
        assert [g[:2] for g in got] == [(ACK, 0x25), (ASK, 0x26), (ASK, 0x20)], got
        assert got[1][2][3:] == b'10-004982' and got[1][2][1] == 22
        s = status(got[2][2]); assert s['battery'] == 24 and s['charging'] and s['kickstands'] == 'down' and s['full'] is False
    bad = bytearray(rx[:14]); bad[9] ^= 1; assert list(Decoder().feed(bytes(bad))) == []
    d = Decoder(); assert [g[1] for g in d.feed(b'\x01\x55\x01' + rx)][-2:] == [0x26, 0x20]   # starts out of step: back in step by the next packet
    print('packet code: ok')

if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['test']: test()
    elif len(a) == 2 and a[0] in ('info', 'watch'):
        b = Base(a[1]); v = b.version(); print(v)
        if v['firmware'] == 0: print('Firmware 0: the base is in its reduced mode. Do not try to drive it.')
        print(b.status())
        while a[0] == 'watch': time.sleep(1); print(b.status())
    else: print(__doc__)
