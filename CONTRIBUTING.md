# Contributing to Link Controller for Linux

For bugs, include the distribution, desktop session and steps needed to reproduce the problem. For sensitive issues, follow [SECURITY.md](SECURITY.md).

## Run from source

Use an x86-64 Linux system with the [build and runtime dependencies](README.md#compatibility). From the repository root, run the following commands as a regular user.

```bash
make
./link-controller --check
./link-controller
```

The first build downloads the pinned Insta360 SDK. The startup check runs offscreen without opening a camera. Launching the desktop app starts device discovery with preview off.

## Project layout

| Path | Purpose |
| --- | --- |
| `src/link_controller/` | Python package. The entry point is `__main__.py`. The controller manages the window, widgets draw custom controls, and transport handles SDK requests and video. |
| `native/bridge.cpp` | C++ helper that talks to the SDK. Its output records start with `@` so vendor diagnostics stay separate. |
| `resources/` | Runtime Qt stylesheet and SVG icons. Qt resolves the `linkicons:` prefix from the application directory. |
| `docs/` | README artwork and screenshots. Use synthetic data and exclude personal information. |
| `scripts/` | System dependencies, pinned SDK download, checksums and user installation manifest. |
| `tests/` | Offscreen tests, installer smoke test and container build recipe. |
| `.github/` | Linux workflow and issue template. |

The root launchers are the public entry points. Both the source checkout and installed copy use the same relative layout. When adding a module or asset, update the file list in [scripts/install.py](scripts/install.py) and check the [Docker build context](.dockerignore).

The build creates `build/link-sdk` and downloads vendor files to `sdk/`. Both directories are ignored. To change the SDK version, review the upstream revision, update [scripts/sdk.sh](scripts/sdk.sh) and [scripts/sdk.sha256](scripts/sdk.sha256) together, then test a fresh build. Move an existing `sdk/` aside before rebuilding with a new revision.

## Test changes

```bash
make test
bash tests/smoke.sh
```

The smoke test installs in a temporary home directory with spaces in its path, checks the launcher from outside the checkout, reinstalls and uninstalls. Your desktop installation stays separate.

To exercise the complete setup in a clean container, run the command below. The [CI matrix](.github/workflows/linux.yml) lists the other base images.

```bash
docker build --output=type=cacheonly -f tests/Dockerfile --build-arg BASE=debian:bookworm-slim .
```

## Before opening a pull request

- Keep each change focused. Include a regression test for a bug fix when possible.
- State which checks you ran. Distinguish simulated tests from tests with a physical Link 2 Pro.
- For gimbal changes, verify that release, focus loss and closing the app stop movement. Test away from active calls.
- Review staged files with `git diff --cached --stat` and `git diff --cached`. Keep credentials, personal paths, real camera frames, logs and vendor binaries out of commits.

## Publish a release

Push one new stable version tag in the form `vMAJOR.MINOR.PATCH` on the commit you want to release. Use a commit that includes the release workflow. For example, after updating your local `main` and reviewing the changes since the last release, replace the example version below with the next version.

```bash
git tag -a v1.0.2 -m "Link Controller for Linux v1.0.2"
git push origin refs/tags/v1.0.2
```

The [Linux workflow](.github/workflows/linux.yml) tests the tagged commit on Debian, Ubuntu, Fedora and Arch Linux. Once all four jobs pass, it publishes the source ZIP, a SHA-256 checksum, installation instructions and a list of non-merge commit subjects since the previous stable tag. Write commit subjects with release readers in mind. The ZIP contains only tracked files from the tagged commit. The SDK is downloaded during installation.

Branch pushes, pull requests, manual runs and prerelease tags such as `v1.0.2-rc.1` cannot publish. For a transient failure, rerun the failed jobs on the original tag push. For a code fix, push a new version tag after committing the fix.

To preview the ZIP, checksum and notes locally, check out the tagged commit with full history and run `bash scripts/package-release.sh v1.0.2` with the matching version. The files go to `dist/`. This command does not publish anything.
