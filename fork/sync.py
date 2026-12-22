#!/usr/bin/env python3
"""Replay the fork topics onto a fetched upstream commit in a new detached worktree."""
import argparse
from pathlib import Path
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]


def git(repo, *args):
    return subprocess.check_output(['git', '-C', repo, *args], text=True).strip()


def replay(destination, upstream, base_ref, patch_ref):
    target = git(REPO, 'rev-parse', '--verify', '--end-of-options', f'{upstream}^{{commit}}')
    base = git(REPO, 'rev-parse', '--verify', '--end-of-options', f'{base_ref}^{{commit}}')
    tip = git(REPO, 'rev-parse', '--verify', '--end-of-options', f'{patch_ref}^{{commit}}')
    if git(REPO, 'merge-base', target, base) != base:
        raise ValueError(f'{upstream} must descend from the recorded upstream base {base_ref}.')
    if git(REPO, 'merge-base', tip, base) != base:
        raise ValueError(f'{patch_ref} must descend from the recorded upstream base {base_ref}.')
    commits = f'{base}..{tip}'
    if git(REPO, 'rev-list', '--merges', commits):
        raise ValueError(f'{patch_ref} must contain a linear topic series. Use fork/patches instead of main.')
    topics = git(REPO, 'rev-list', '--reverse', commits).splitlines()
    if not topics:
        raise ValueError(f'{patch_ref} has no topics to replay onto {upstream}.')

    destination = destination.expanduser().resolve()
    worktrees = git(REPO, 'worktree', 'list', '--porcelain', '-z').split('\0')
    roots = [Path(item.removeprefix('worktree ')).resolve() for item in worktrees if item.startswith('worktree ')]
    if any(destination.is_relative_to(root) for root in roots):
        raise ValueError(f'The candidate must be outside existing worktrees: {destination}')

    print(f'Replaying {len(topics)} topic commits onto {target} in {destination}', flush=True)
    subprocess.run(['git', '-C', REPO, 'worktree', 'add', '--detach', '--quiet', destination, target], check=True)
    result = subprocess.run(['git', '-C', destination, 'cherry-pick', '-x', *topics], stdout=subprocess.PIPE, text=True)
    if result.returncode:
        print(result.stdout, end='', file=sys.stderr)
        raise ValueError(f'Replay stopped in {destination}. Inspect git status there and resolve the stopped cherry-pick.')
    print(f'Candidate: {git(destination, "rev-parse", "HEAD")}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worktree', type=Path)
    parser.add_argument('--upstream', default='upstream/main')
    parser.add_argument('--base', default='fork/base')
    parser.add_argument('--patch-ref', default='fork/patches')
    args = parser.parse_args()
    try:
        replay(args.worktree, args.upstream, args.base, args.patch_ref)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
