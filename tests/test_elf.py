"""Check the Android loader requirements without needing a cross toolchain."""
import struct
import unittest

from scripts.package import verify_elf


def library(alignment=16384, addr=16384, kind=1):
    data = bytearray(64 + 2 * 56)
    data[:7] = b"\x7fELF\x02\x01\x01"
    struct.pack_into("<HH", data, 16, 3, 183)
    struct.pack_into("<Q", data, 32, 64)
    struct.pack_into("<HH", data, 54, 56, 2)
    struct.pack_into("<II6Q", data, 64, kind, 4, 0, 0, 0, 64, 64, 16384)
    struct.pack_into("<II6Q", data, 120, kind, 5, 0, addr, 0, 64, 64, alignment)
    return data


class AndroidELF(unittest.TestCase):
    def test_android(self):
        verify_elf(library())
        verify_elf(library(65536, 65536))

    def test_invalid(self):
        for data in (library(4096), library(addr=4096), library(kind=4),
                     library()[:-1], library(24576, 24576)):
            with self.assertRaises(ValueError):
                verify_elf(data)

    def test_layout_markers(self):
        from scripts.package import verify_layout
        markers = [b'Radix/A840 via=%s hal=%d pitch=%llu result=%s',
                   b'AIMapper_loadIMapper', b'mapper5', b'linear-only', b'cpu-linear',
                   b'gmsm-8998']
        verify_layout(b'\0'.join(markers))
        for marker in markers:
            with self.assertRaises(ValueError):
                verify_layout(b'\0'.join(x for x in markers if x != marker))
        with self.assertRaises(ValueError):
            verify_layout(b'Radix/A840 format-flags')
