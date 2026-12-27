#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Package only committed files, even when run from a developer's working tree.
set -euo pipefail
cd "$(dirname "$0")/.."
tag=${1:?Provide a version tag}
version='^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'
if ! [[ $tag =~ $version ]] || [[ $(git rev-parse "refs/tags/$tag^{commit}") != "$(git rev-parse HEAD)" ]]; then
    echo "Expected a stable vX.Y.Z tag pointing to HEAD" >&2
    exit 1
fi

name="link-controller-linux-$tag"
mkdir -p dist
git archive --format=zip --prefix="$name/" -o "dist/$name.zip" HEAD
(
    cd dist
    unzip -tq "$name.zip"
    sha256sum "$name.zip" > "$name.zip.sha256"
    sha256sum -c "$name.zip.sha256"
)

repo="https://github.com/${GITHUB_REPOSITORY:-snajdov/insta360-link-linux}"
download="$repo/releases/download/$tag"
notes="dist/$tag.md"
echo "## What changed" > "$notes"
echo >> "$notes"
previous=''
while read -r candidate; do
    if [[ $candidate =~ $version && $candidate != "$tag" ]]; then
        previous=$candidate
        break
    fi
done < <(git tag --merged HEAD --sort=-version:refname)
if [[ -n $previous ]]; then
    git log --no-merges --format='- %s' "$previous..HEAD" >> "$notes"
    printf '\n[Full changelog](%s/compare/%s...%s)\n' "$repo" "$previous" "$tag" >> "$notes"
else
    git log -1 --format='- %s' HEAD >> "$notes"
fi

cat >> "$notes" <<NOTES

## Install or upgrade

This free, unofficial app runs on x86-64 Linux desktops with glibc. Setup requires internet access. Link 2 Pro is hardware-tested. Link, Link 2, Link 2C and Link 2C Pro support is experimental.

1. Close the app and download [$name.zip]($download/$name.zip).
2. To verify the download, save the [SHA-256 checksum]($download/$name.zip.sha256) beside the ZIP and run \`sha256sum -c $name.zip.sha256\`.
3. Extract the ZIP into a fresh folder. In the folder containing \`install.sh\`, run \`bash install.sh\` as your regular desktop user. Upgrades keep your preferences and presets.
4. Open **Link Controller for Linux** from your applications menu or run \`~/.local/bin/link-controller\`.

**Optional virtual camera** — Click **Virtual camera** in the preview toolbar, then select **Link Virtual Camera** in your meeting app. This requires v4l2loopback. [Setup instructions]($repo/blob/$tag/README.md#link-virtual-camera)

The installer may request sudo for missing packages. It downloads and verifies the Insta360 SDK separately. Run \`~/.local/bin/link-controller --check\` to check the installation without opening the camera.

[Guide and screenshots]($repo/blob/$tag/README.md) · [Report a bug]($repo/issues/new/choose)

This independent project is unaffiliated with Insta360. Bugs may occur. Use at your own risk. [GPL-3.0-or-later]($repo/blob/$tag/LICENSE). The SDK is subject to its publisher’s terms.
NOTES
