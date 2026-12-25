#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")/.."
revision=2dd2c78186b0335a530042ae49accbef249d6a95
if [[ $(uname -sm) != 'Linux x86_64' ]]; then
    echo "The Insta360 Link SDK requires x86-64 Linux." >&2
    exit 1
fi
if [[ ! -e sdk ]]; then
    tmp=$(mktemp -d .sdk-build.XXXXXXXX)
    trap 'rm -rf -- "$tmp"' EXIT
    git init -q "$tmp/sdk"
    git -C "$tmp/sdk" fetch --depth=1 https://github.com/Insta360Develop/Link-SDK.git "$revision"
    git -C "$tmp/sdk" checkout -q --detach "$revision"
    (cd "$tmp" && sha256sum --check --quiet ../scripts/sdk.sha256)
    mv -T "$tmp/sdk" sdk
fi
sha256sum --check --quiet scripts/sdk.sha256 || {
    echo 'SDK files differ from the pinned release. Move sdk/ aside and rebuild.' >&2
    exit 1
}
