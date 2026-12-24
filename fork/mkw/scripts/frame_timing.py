#!/usr/bin/env python3
"""Compare MKW frame timings from captures made with DM_NVN_TSV and DM_NVN_TSV_CALLS=0."""

import argparse
import csv
import math
from pathlib import Path
import statistics


def read_frames(path, start, end):
    frames = {}
    with path.open(newline='') as source:
        for row in csv.reader(source, delimiter='\t'):
            if len(row) != 3 or not row[0].isdigit() or not row[1].startswith('@') or not row[2]:
                continue
            frame = int(row[0])
            if start <= frame <= end:
                frames.setdefault(frame, {})[row[1]] = float(row[2])
    return {frame: metrics for frame, metrics in frames.items() if metrics.get('@frame_ms', 0) > 0}


def distribution(frames, key):
    values = sorted(row[key] for row in frames.values() if row.get(key, 0) > 0)
    if not values:
        return '0 | — | — | — | —'
    p95, p99 = [values[math.ceil(len(values) * p) - 1] for p in (0.95, 0.99)]
    return f'{len(values)} samples | {statistics.median(values):.2f} | {p95:.2f} | {p99:.2f} | {values[-1]:.2f}'


def report(path, start, end, top):
    frames = read_frames(path, start, end)
    if not frames:
        raise ValueError('no complete frame timing rows in the selected interval')
    durations = [row['@frame_ms'] for row in frames.values()]
    print(f'\n{path}\nFrames {min(frames)}–{max(frames)} | {len(frames)} frames | '
          f'{1000 / statistics.mean(durations):.2f} game frames/s | '
          f'{sum(ms > 50 for ms in durations)} over 50 ms | {sum(ms > 100 for ms in durations)} over 100 ms')
    print('\nTiming (ms) | Samples | P50 | P95 | P99 | Max')
    print('---|---|---:|---:|---:|---:')
    for label, key in (('Frame', '@frame_ms'), ('Presentation interval', '@presented_ms'), ('GPU command buffers', '@gpu_ms')):
        print(f'{label} | {distribution(frames, key)}')

    print('\nFrame | Wall | Submit wall | Submit CPU | Translation | Metal library | Pipeline | Upload | GPU sum | GPU span')
    print('---:|---:|---:|---:|---:|---:|---:|---:|---:|---:')
    print_order = sorted(frames, key=lambda frame: frames[frame]['@frame_ms'], reverse=True)
    for frame in print_order[:top]:
        row = frames[frame]
        phase_keys = (('@xl_sync_ms', '@xl_wait_ms'), ('@lib_ms', '@plib_wait_ms'), ('@pso_ms', '@pso_wait_ms'))
        phases = [sum(row.get(key, 0) for key in group) for group in phase_keys]
        span = row['@gpu_end_ms'] - row['@gpu_beg_ms'] if '@gpu_end_ms' in row and '@gpu_beg_ms' in row else None
        values = [row['@frame_ms'], row.get('@sub_wall_ms'), row.get('@sub_cpu_ms'), *phases,
                  row.get('@upload_ms'), row.get('@gpu_ms'), span]
        print(f'{frame} | ' + ' | '.join(f'{value:.2f}' if value is not None and value >= 0 else '—' for value in values))
    print('\nGPU sum adds command-buffer durations. GPU span includes gaps. Other timings can overlap.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('captures', type=Path, nargs='+')
    parser.add_argument('--frames', type=int, nargs=2, metavar=('START', 'END'), default=(1, math.inf))
    parser.add_argument('--top', type=int, default=8, help='number of worst frames to list')
    args = parser.parse_args()
    start, end = args.frames
    if not 1 <= start <= end or args.top < 0:
        parser.error('expected 1 <= START <= END and --top >= 0')
    for capture in args.captures:
        try:
            report(capture, start, end, args.top)
        except (OSError, ValueError) as error:
            parser.exit(1, f'{capture}: {error}\n')


if __name__ == '__main__':
    main()
