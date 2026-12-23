#!/usr/bin/env python3
"""Build and test the standalone MKW host using only synthetic inputs."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'scripts'))
import build_mkw as port


def check(work, gpu):
    work = port.outside_source(work)
    logs = work / 'logs/check'
    port.pinned_deps(*port.DEPS)
    tree = port.prepare_work(work, sys.executable, logs)
    python = tree / '.venv/bin/python'
    subprocess.run([python, '-B', '-m', 'unittest', 'discover', '-s', 'tests', '-v'], cwd=tree, check=True)
    port.run(['make', f'-j{min(os.cpu_count() or 4, 8)}', 'binary'], logs / 'binary.log', cwd=tree)
    port.compile_launcher(tree, logs)
    gfx = Path('third_party/d2r_gfx/gfx')
    texture_sources = [gfx / path for path in ('nvn/nvn_tex.c', 'tex/nvn_deswizzle.c')]
    for name, sources, flags in (
        ('nvn2', ['tests/nvn2_shader.c'], []),
        ('switch-left', ['tests/switch_left/probe.c'], ['-Iruntime']),
        ('deswizzle-rows', ['tests/deswizzle_rows.c', *texture_sources], ['-DGAME_MKW=1']),
    ):
        exe = tree / 'build' / f'check-{name}'
        port.run(['xcrun', 'clang', '-Wall', '-Wextra', '-Werror', *flags, *sources, '-o', exe],
                 logs / f'{name}.log', cwd=tree)
        subprocess.run([exe], cwd=tree, check=True, timeout=30)
    if gpu:
        exe = tree / 'build/check-traffic-palette'
        port.run(['xcrun', 'clang', '-fobjc-arc', '-Wall', '-Wextra', '-Werror',
                  'tests/traffic_palette.m', '-framework', 'Foundation', '-framework', 'Metal', '-o', exe],
                 logs / 'traffic-palette.log', cwd=tree)
        subprocess.run([exe], cwd=tree, check=True, timeout=30)
        sources = [*texture_sources, gfx / 'tex/nvn_deswizzle_gpu.m']
        for name, extra in (('switch2_gob', []), ('sparse_tex', [gfx / 'tex/nvn_sparse_tex.m'])):
            exe = tree / 'build' / f'check-{name}'
            port.run(['xcrun', 'clang', '-mmacosx-version-min=26.0', '-DGAME_MKW=1', '-fobjc-arc',
                      f'-I{gfx / "nvn/include"}', f'tests/{name}.m', *sources, *extra,
                      '-framework', 'Foundation', '-framework', 'Metal', '-o', exe],
                     logs / f'{name}.log', cwd=tree)
            subprocess.run([exe], cwd=tree, check=True, timeout=120)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--gpu', action='store_true')
    args = parser.parse_args()
    try:
        check(args.work, args.gpu)
    except (OSError, ValueError, subprocess.SubprocessError, port.BuildError) as error:
        sys.exit(str(error))
