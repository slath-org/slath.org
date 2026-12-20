#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Erich Seifert <dev@erichseifert.de>
# SPDX-License-Identifier: CC-BY-SA-4.0
#
# Takes the website's screenshots of a Slath release:
#
#   screenshots/run.sh 0.4.0
#
# Downloads the release's Compose bundle and checks it like the docs
# workflow does (its checksum in SHA256SUMS, and build provenance from the
# Slath release workflow at that tag), starts its agent sandbox with the
# sample data of seed.toml, pushes the sample monorepo and Lin's stack,
# opens the merge request, captures the shots in light and dark, and writes
# them as WebP to assets/screenshots/, with the version to
# assets/screenshots/VERSION. Everything it started is removed at the end.
#
# Needs: docker (or podman) with compose, gh, git, jj, python3, node with
# `npm ci` run in this folder, openssl, and cwebp.
set -euo pipefail

v=${1:?usage: screenshots/run.sh <version>, such as 0.4.0}
[[ "$v" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]] || { echo "not a version: $v" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
site=$(dirname "$here")
source_repo=slath-org/slath
compose=${COMPOSE:-docker compose}
project=slath-screenshots
export SANDBOX_HTTP_PORT=${SANDBOX_HTTP_PORT:-3480}
export SANDBOX_SSH_PORT=${SANDBOX_SSH_PORT:-2480}
export SLATH_URL="http://127.0.0.1:$SANDBOX_HTTP_PORT"

WORK=$(mktemp -d)
export WORK
sandbox="$WORK/compose/agent-sandbox"
export SECRETS="$sandbox/secrets"
cleanup() {
    if [ -f "$sandbox/compose.yml" ]; then
        (cd "$sandbox" && $compose -p "$project" down -v --remove-orphans >/dev/null 2>&1) || true
    fi
    rm -rf "$WORK"
}
trap cleanup EXIT

echo "Downloading and checking the Compose bundle of Slath $v"
gh release download "v$v" --repo "$source_repo" --dir "$WORK/dl" \
    --pattern "slath-compose-$v.tar.gz" --pattern SHA256SUMS
grep -q " slath-compose-$v.tar.gz\$" "$WORK/dl/SHA256SUMS"
(cd "$WORK/dl" && sha256sum --check --ignore-missing --strict SHA256SUMS)
gh attestation verify "$WORK/dl/slath-compose-$v.tar.gz" --repo "$source_repo" \
    --signer-workflow "$source_repo/.github/workflows/release.yml" \
    --source-ref "refs/tags/v$v" >/dev/null
tar -xzf "$WORK/dl/slath-compose-$v.tar.gz" -C "$WORK"

echo "Starting the sandbox with the sample data"
cat "$here/seed.toml" >> "$sandbox/seed.toml"
for user in lin sam noor; do
    openssl rand -hex 16 > "$SECRETS/$user-password"
done
(cd "$sandbox" && SLATH_VERSION="$v" $compose -p "$project" up -d --quiet-pull)
if ! (cd "$sandbox" && $compose -p "$project" wait seed >/dev/null); then
    (cd "$sandbox" && $compose -p "$project" logs seed) >&2
    exit 1
fi
status=$(cd "$sandbox" && $compose -p "$project" ps -a --format '{{.ExitCode}}' seed)
if [ "$status" != 0 ]; then
    (cd "$sandbox" && $compose -p "$project" logs seed) >&2
    echo "seeding failed" >&2
    exit 1
fi

echo "Pushing the sample monorepo, the stack, and the merge request"
sh "$here/seed-repo.sh"
sh "$here/seed-stack.sh"
python3 "$here/seed-mr.py"

echo "Capturing"
node "$here/capture.mjs" "$WORK/png"
mkdir -p "$site/assets/screenshots"
for png in "$WORK"/png/*.png; do
    cwebp -quiet -q 90 -m 6 -metadata none "$png" \
        -o "$site/assets/screenshots/$(basename "$png" .png).webp"
done
echo "$v" > "$site/assets/screenshots/VERSION"
# The page reserves each screenshot's space by its size.
python3 - "$WORK/png" "$site/index.html" <<'PY'
import pathlib, re, struct, sys
pngs, page = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
html = page.read_text()
for png in sorted(pngs.glob("*.png")):
    width, height = struct.unpack(">II", png.read_bytes()[16:24])
    src = f'src="assets/screenshots/{png.stem}.webp"'
    html, n = re.subn(re.escape(src) + r' width="\d+" height="\d+"',
                      f'{src} width="{width}" height="{height}"', html)
    if n == 0:
        sys.exit(f"index.html doesn't show {png.stem}.webp")
page.write_text(html)
PY
ls -l "$site/assets/screenshots"
