#!/usr/bin/env python3
"""Exercise the MKW depth, .FTZ and first-invocation store fixes through dmsh_xlate."""

import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile


EXIT = (0x000fea0003800000, 0x794d)
FSET = (0x000fe2000381d000, 0x800000141306720a)
FSETP = (0x000fca0003f1d000, 0x800000141300720b)
FSEL = (0x000fe40000000000, 0x0000001413067208)


def code(*instructions):
    return b''.join(struct.pack('<QQ', low, high) for high, low in instructions)


def mov_immediate(register, bits):
    return 0x000fe20000000f00, bits << 32 | register << 16 | 0x7802


def depth_fixture():
    header = bytearray(0x80)
    struct.pack_into('<I', header, 0, 0x000c5482)
    struct.pack_into('<II', header, 0x48, 0x10f, 2)
    return header + code(mov_immediate(6, 0x3e800000), mov_immediate(9, 0x3f400000), EXIT)


def compare_fixture(*comparison):
    # Keep both operands live by reading the thread ID and storing the result.
    s2r = [(0x000e260000002100, 0x7919 | register << 16) for register in (9, 19, 20)]
    store = (0x000fe8000000c800, 0x0000080609008388)
    return code(*s2r, *((hi | 0x3f << 52, lo) for hi, lo in (*comparison, store)), EXIT)


def grass_fixture(bank=1, offset=0, escapes=False):
    # Adapted from nxnative e7946ec1 (MIT). The guarded block writes one word
    # of the SSBO whose byte offset comes from c[1]; a later store stays on the GPU.
    preamble = [
        (0x000fe20000000a00, 0x0000040000047ab9),  # ULDC.64 UR4, c[0][0x10]
        (0x000e260000002500, 0x00017919),          # S2R R1, CTAID.X
        (0x000e260000002100, 0x00027919),          # S2R R2, TID.X
        (0x03ffe20000000eff, 0x0501037819),        # SHL R3, R1, 5
        (0x03ffe200007e00ff, 0x0203047210),        # IADD3 R4, R3, R2, RZ
        (0x03ffe20003f05000, 0xff0400720c),        # ISETP.NE P0, R4, RZ
    ]
    if escapes:
        preamble.append(mov_immediate(6, 0))
    later_store = (0x000fe20008000804, 0x0606007986 if escapes else 0x1004ff007986)
    return code(
        *preamble,
        (0x0000000003800000, 8 << 34 | 0xff000947),   # @P0 BRA past the two guarded instructions
        (0x000fe20000000f00, bank << 54 | offset << 38 | 0x67a02),
        (0x000fe20008000804, 0xff06007986),          # STG [UR4 + R6], RZ
        later_store,
        EXIT,
    )


def run(build):
    with tempfile.TemporaryDirectory(prefix='mkw-shader-alignment-') as folder:
        work = Path(folder)
        jobs = []

        def add(key, data, stage='cs', **settings):
            path = work / f'{key}.code'
            path.write_bytes(data)
            jobs.append(dict(key=key, stage=stage, arch='sm86', code=str(path), **settings))

        add('depth', depth_fixture(), stage='ps')
        add('fset_ftz', compare_fixture(FSET), shared=0x1000)
        add('fsetp_ftz', compare_fixture(FSETP, FSEL), shared=0x1000)
        add('fsetp_plain', compare_fixture((FSETP[0] & ~(1 << 16), FSETP[1]), FSEL), shared=0x1000)
        add('fsetp_zero', compare_fixture((FSETP[0], 0x000000ff1300720b), FSEL), shared=0x1000)
        c1 = struct.pack('<4I', 8, 0, 0, 0).hex()
        grass = dict(local=[32, 1, 1], nvn2_cs=[0, 1, 0, 0x20, 0])
        add('grass_debug', grass_fixture(), c1=c1, debug=True, **grass)
        add('grass_optimized', grass_fixture(), c1=c1, debug=False, **grass)
        add('grass_missing', grass_fixture(), c1='', **grass)
        add('grass_out_of_range', grass_fixture(offset=16), c1=c1, **grass)
        add('grass_mutable', grass_fixture(bank=3), c1=c1, **grass)
        add('grass_escapes', grass_fixture(escapes=True), c1=c1, **grass)
        request = work / 'jobs.json'
        request.write_text(json.dumps(jobs))
        subprocess.run([build / 'dmsh_xlate/dmsh_xlate', request, work], check=True, timeout=30)

        def msl(key):
            return subprocess.check_output(
                [build / 'spirv-cross/spirv-cross', work / f'{key}.spv',
                 '--msl', '--msl-version', '20300', '--msl-argument-buffers'],
                text=True, timeout=15,
            )

        assert 'gl_FragDepth = 0.75;' in msl('depth')
        for key, comparisons in (('fset_ftz', 2), ('fsetp_ftz', 2), ('fsetp_plain', 0), ('fsetp_zero', 1)):
            source = msl(key)
            assert source.count('1.1754943508222875') == comparisons, key
        for job in jobs[5:]:
            key = job['key']
            reflection = json.loads((work / f'{key}.res.json').read_text())
            expected = [{'reg': 0, 'word': 2, 'value': 0}] if key in ('grass_debug', 'grass_optimized') else None
            assert reflection.get('first_store') == expected, (key, reflection.get('first_store'))
        print(f'PASS: {len(jobs)} NVN2 shader alignment cases')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path, help='external MKW build directory containing shader tools')
    run(parser.parse_args().build.resolve())
