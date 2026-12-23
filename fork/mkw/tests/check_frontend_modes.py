#!/usr/bin/env python3
"""Replay a JSON array of local Ampere requests through both shader frontend modes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from shader_tools import service_command


def run(requests, out, mode):
    env = dict(os.environ, MKW_XLATE_FRONTEND=mode)
    payload = ''.join(json.dumps(request) + '\n' for request in requests)
    started = time.monotonic()
    result = subprocess.run(service_command(out, 'mkw-sm86-frontend-test'), input=payload,
                            text=True, capture_output=True, env=env, check=True, timeout=240)
    replies = [json.loads(line) for line in result.stdout.splitlines()]
    return replies, time.monotonic() - started


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('requests', type=Path)
    args = parser.parse_args()
    requests = json.loads(args.requests.read_text())
    assert requests

    with TemporaryDirectory(prefix='mkw-frontend-') as work:
        persistent, isolated = (Path(work) / name for name in ('persistent', 'process'))
        failure = dict(variant='missing-code-probe', arch='sm86', stage='cs', local=[1, 1, 1],
                       code=str(Path(work) / 'missing.code'))
        middle = len(requests) // 2
        replay = requests[:middle] + [failure] + requests[middle:]
        for folder, mode in ((persistent, 'in-process'), (isolated, 'process')):
            replies, elapsed = run(replay, folder, mode)
            assert len(replies) == len(replay)
            for request, reply in zip(replay, replies):
                if request is failure:
                    assert not reply['ok'] and 'FileNotFoundException' in reply['error'], reply
                else:
                    assert reply['ok'], (request['variant'], reply)
            print(f'{mode}: {len(requests)} translations in {elapsed:.2f} s')
        for request in requests:
            for suffix in ('.spv', '.res.json', '_b.metal', '_b.json'):
                name = request['variant'] + suffix
                assert (persistent / name).read_bytes() == (isolated / name).read_bytes(), name
        print('SPIR-V, both reflection files and Metal source match byte-for-byte')


if __name__ == '__main__':
    main()
