# Maintaining the fork

[Mario Kart World](mkw/README.md) builds from `fork/mkw` with its own runtime and tests. The original
`games/mkw/scripts/build_mkw.py` entry points into that module. The fork workflow builds it separately from the
upstream game list. The Launcher source archive excludes these sources.

The four shared runtime files used by MKW are checked in with their source revision and content digests in
[`upstream-sources.json`](mkw/upstream-sources.json). To update them, replace the affected files and their pins together,
then run the MKW checks. The codec libraries and .NET SDK still come from the repository's pinned `tools/deps` recipes.

Use the [nxnative comparison](mkw/tools/NXNATIVE_SYNC.md) when updating MKW's shader frontend or Metal runtime. It
records the reviewed nxnative revision, the matching local code and the checks for each candidate.

## Replay an upstream update

`upstream/main` tracks the upstream repository. `fork/base` records the accepted upstream commit and `fork/patches`
holds the linear topics for MKW, shared accounts, Tomodachi compatibility, and fork maintenance. Keep published
release history on `main`.

```sh
git fetch upstream
target=$(git rev-parse upstream/main)
python3.14 fork/sync.py /path/to/candidate --upstream "$target"
```

The command resolves both revisions and replays only the topic commits in a detached worktree. If a patch conflicts,
inspect that worktree and continue the cherry-pick there after resolving it. A patch that has already landed upstream
may become empty. Review the upstream change before dropping that patch.

## Validate the candidate

Run the checks from the candidate checkout. The MKW check prepares its own Python environment and external build folder.

```sh
python3.14 -B -m unittest discover -s fork/tests -v
python3.14 fork/mkw/check.py /path/to/external/MKW-check
python3.14 -m venv /path/to/external/Tomodachi-check
/path/to/external/Tomodachi-check/bin/python -m pip install -r games/tomodachi/requirements.txt
/path/to/external/Tomodachi-check/bin/python -B games/tomodachi/tests/run_tests.py
```

Use `--gpu` on the MKW check when testing on an Apple silicon Mac with Metal access. A release that changes the runtime
or shader chain also needs a gameplay check with your own game data.

## Record an accepted update

From a clean `main`, verify that the current release still matches `fork/patches`. Move any direct changes on `main`
into their topic and regenerate the candidate before publishing. The command block records the validated candidate tree
in one integration commit and advances the two fork refs for the next replay. Use the same `target` as in the replay.

```sh
test "$(git branch --show-current)" = main &&
test -z "$(git status --porcelain)" &&
git diff --exit-code main fork/patches &&
previous=$(git rev-parse main) &&
old_base=$(git rev-parse fork/base) &&
old_topics=$(git rev-parse fork/patches) &&
candidate=$(git -C /path/to/candidate rev-parse HEAD) &&
git merge-base --is-ancestor "$target" "$candidate" &&
integration=$(git commit-tree "${candidate}^{tree}" -p "$previous" -p "$candidate" -m "Integrate verified fork topics") &&
git merge --ff-only "$integration" &&
printf 'update refs/heads/fork/base %s %s\nupdate refs/heads/fork/patches %s %s\n' \
  "$target" "$old_base" "$candidate" "$old_topics" | git update-ref --stdin
```
