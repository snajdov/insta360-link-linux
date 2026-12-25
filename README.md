<div align="center">

<img src="resources/icons/io.github.snajdov.LinkController.svg" width="88" alt="Link Controller camera icon">

# Link Controller for Linux

[![Latest version](https://img.shields.io/github/v/release/snajdov/insta360-link-linux?label=version&color=ffd132)](https://github.com/snajdov/insta360-link-linux/releases/latest)
[![Linux build status](https://github.com/snajdov/insta360-link-linux/actions/workflows/linux.yml/badge.svg?branch=main)](https://github.com/snajdov/insta360-link-linux/actions/workflows/linux.yml)
[![License GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-5796de)](LICENSE)

**Control your Insta360 Link webcam from Linux.**

Adjust your framing, image and microphone before a call or while another app uses the camera, where the driver allows.

**Link 2 Pro** is hardware-tested. **Link, Link 2, Link 2C and Link 2C Pro** support is experimental. [Compare models](#compatibility).

<a href="https://github.com/snajdov/insta360-link-linux/releases/latest"><img src="docs/assets/install.svg" height="48" alt="Download"></a> &nbsp; <a href="#app-tour"><img src="docs/assets/controls.svg" height="48" alt="App tour"></a>

[Installation](#install) · [Compatibility](#compatibility) · [Privacy](#privacy-and-camera-access) · [Troubleshooting](#troubleshooting) · [Development](#development) · [License](#license-and-disclaimer)

</div>

> [!IMPORTANT]
> **Unofficial community project.** This is not an official Insta360 application. The project is independent and is not affiliated with, sponsored by, endorsed by, or supported by Insta360. It is **free to use**. Bugs and errors may occur. **Use it at your own risk.** See [license and disclaimer](#license-and-disclaimer).

<p align="center">
  <img src="docs/screenshots/preview.png" width="1000" alt="Link Controller on Linux with preview off, gimbal arrows, speed, zoom, three position presets and four camera modes">
</p>

## Install

You need **one [supported Insta360 Link webcam](#compatibility)**, an **x86-64 Linux desktop** with glibc, and an internet connection for the initial download.

> [!NOTE]
> Releases up to and including v1.0.2 only detect the Link 2 Pro. For the other four models, use a newer release or [download the main branch ZIP](https://github.com/snajdov/insta360-link-linux/archive/refs/heads/main.zip), extract it and continue with step 2.

1. Open the [latest release](https://github.com/snajdov/insta360-link-linux/releases/latest). Under **Assets**, download the versioned `link-controller-linux-vX.Y.Z.zip` file and extract it.
2. Open a terminal in the folder containing `install.sh` and run this command as your regular desktop user.

   ```bash
   bash install.sh
   ```

3. Connect the camera by USB. Open **Link Controller for Linux** from your applications menu or run `~/.local/bin/link-controller`.
4. Choose **Start preview**. Try **1920 × 1080 at 30 fps** first. Use **Stop preview** to release the stream for your meeting app.

<details>
<summary><strong>What gets installed?</strong></summary>

The [installer](install.sh) checks dependencies. If any are missing, it uses your distribution’s package manager and may request `sudo` for that step. Review the proposed changes before accepting. The app itself runs as your desktop user.

The build fetches a [pinned Insta360 SDK revision](https://github.com/Insta360Develop/Link-SDK/tree/2dd2c78186b0335a530042ae49accbef249d6a95), verifies the [library and header checksums](scripts/sdk.sha256), then compiles the helper locally. The SDK contains a prebuilt third-party library.

The app is copied to `${XDG_DATA_HOME:-$HOME/.local/share}/link-controller-linux`. The installer also creates a desktop entry, an icon in the user’s hicolor theme, and a launcher in `~/.local/bin`. You can delete the extracted folder after installation.

</details>

<details>
<summary><strong>Update or uninstall</strong></summary>

Close the app, download and extract the [latest release](https://github.com/snajdov/insta360-link-linux/releases/latest), and rerun `bash install.sh` to update. To remove the installed app and its launchers, run the following command as the same desktop user.

```bash
~/.local/bin/link-controller --uninstall
```

Uninstall keeps your preferences, presets and shared system packages. It does not reset the camera.

</details>

## App tour

The examples below show the **Link 2 Pro**. The header identifies the connected model. The app hides or disables controls that the model or firmware does not expose.

| Mode | When to use it | How to get started |
| --- | --- | --- |
| **Standard** | Set up a fixed shot. | Tap an arrow to nudge the camera or hold to move. Adjust speed from 1 to 10. The center button returns the gimbal to zero. |
| **AI Tracking** | Follow one speaker or keep a group in frame. | Choose **One person** or **Group** under **View → Subject**. Change subjects during tracking to switch immediately. |
| **DeskView** | Show a sketch, document or demonstration. | The lens tilts down. Switch directly back to **Standard** in the same session to restore pan, tilt and zoom. |
| **Whiteboard** | Share a board during a presentation. | Point the camera at the board, select **Whiteboard**, then check the framing in preview. |

**On gimbal models**, save a view with any of the three **+** buttons. Click a saved view to recall it, or right-click to replace or clear it. Presets are stored separately by camera model. Manual gimbal speed and AI tracking speed are independent.

<table>
<tr>
<th width="33%">Image</th>
<th width="34%">Audio</th>
<th width="33%">Device</th>
</tr>
<tr>
<td valign="top"><img src="docs/screenshots/image.png" alt="Image panel with exposure, HDR, white balance and color adjustments"></td>
<td valign="top"><img src="docs/screenshots/audio.png" alt="Audio panel showing Standard, Wide, Focus and Original microphone pickup zones"></td>
<td valign="top"><img src="docs/screenshots/device.png" alt="Device panel with palm, L and V gestures, mirroring and portrait orientation"></td>
</tr>
<tr>
<td valign="top">Turn off automatic adjustment to set focus, exposure or white balance manually.</td>
<td valign="top">Use Wide for a group or Focus for a nearby speaker. Select the camera microphone in your calling app.</td>
<td valign="top">Enable gestures, flip the image, switch to portrait or adjust horizontal correction.</td>
</tr>
</table>

<sub>These screenshots show the app with simulated camera settings. The pickup diagrams illustrate approximate coverage.</sub>

## Compatibility

One installer covers the five cameras in the [Insta360 Linux SDK guide](https://github.com/Insta360Develop/Insta360-Developer_Docs/blob/main/docs/en/sdk/link/uvc/guide.md). Connect one camera at a time. The app detects the model by USB product ID.

| Camera | USB ID | Framing | Microphone modes | Verification |
| --- | --- | --- | --- | --- |
| Link 2 Pro | `2e1a:4c06` | Gimbal, AI Tracking, group framing | Standard, Wide, Focus, Original | **Hardware-tested** |
| Link 2C Pro | `2e1a:4c05` | Fixed lens, Auto Framing | Standard, Wide, Focus, Original | **Experimental** |
| Link 2 | `2e1a:4c04` | Gimbal, AI Tracking, group framing | Near, Far, Live broadcast | **Experimental** |
| Link 2C | `2e1a:4c03` | Fixed lens, Auto Framing | Near, Far, Live broadcast | **Experimental** |
| Link | `2e1a:4c01` | Gimbal, single-person AI Tracking | Noise reduction if reported | **Experimental** |

**Experimental** means the app has been tested with simulated settings for that model. Physical hardware verification is still needed. Available controls depend on firmware. Please [report your results](https://github.com/snajdov/insta360-link-linux/issues/new/choose) with the model, firmware, distribution and which controls worked. Omit serial numbers and camera footage.

On **Link 2C and Link 2C Pro**, Auto Framing uses digital cropping. Tilt the mount manually for DeskView and use the physical privacy shutter. Motor controls, position presets and automatic gimbal restoration are unavailable.

Multiple simultaneous cameras, ARM and musl-based systems are unsupported. The app does not provide filters, virtual camera output or firmware updates.

### Linux distributions

| Distribution | Installer | Verification |
| --- | --- | --- |
| Ubuntu 26.04 | APT | Desktop and Link 2 Pro hardware testing |
| Ubuntu 24.04 | APT | Container build, install and tests |
| Debian 12 | APT | Container build, install and tests |
| Fedora 44 | DNF | Container build, install and tests |
| Arch Linux | Pacman | Container build, install and tests |

The [Linux workflow](.github/workflows/linux.yml) runs offscreen without a webcam. Camera firmware, USB bandwidth, desktop sessions and distribution packages can affect availability and behavior.

<details>
<summary><strong>Other distributions and manual dependencies</strong></summary>

Use Bash, Git, CA certificates, GNU Make, a C++17 compiler (`g++`), Python 3.10+ at `/usr/bin/python3`, PyQt6, Qt SVG/JPEG and desktop platform plugins, and FFmpeg with V4L2 input. Install these first, then run `bash install.sh --no-deps`.

See the [package recipes](scripts/dependencies.sh). On Ubuntu, check that Universe is enabled if PyQt6 is unavailable. On Arch, update the system first. On Fedora, the installer uses `ffmpeg-free` if FFmpeg is missing.

</details>

## Privacy and camera access

- **Preview starts off.** The app uses a local FFmpeg pipe to display video. Its preview code does not save frames or send them to a server. Presets and gimbal speed are stored locally in your user settings.
- **Stopping preview releases this app’s stream.** Other apps may still have access to the camera or microphone. The **Privacy** button sends a command to the device. **Wake & start preview** can move the gimbal and open the stream.
- **Check your shot before going live.** Moving the camera or switching to DeskView can reveal people, screens or documents. Check the preview and audio input in the app that is broadcasting. Do not rely on a software indicator alone for confidentiality. Disconnect the camera when you need to prevent capture.

## Troubleshooting

Run this check to load Qt and the SDK helper and check FFmpeg’s V4L2 support without opening the camera.

```bash
~/.local/bin/link-controller --check
```

| Problem | Try this |
| --- | --- |
| Camera missing | Check the USB data cable and desktop camera permissions. Your user needs read/write access to the capture node. Do not run the GUI as root. |
| Preview unavailable | Close other camera apps and try 1080p at 30 fps. The selected format needs MJPEG support and enough USB bandwidth. |
| Camera points down | Select **Wake & start preview** if parked. The camera may park automatically when idle. |
| AI Tracking won't start | Start preview or open the camera in your call, then select **AI Tracking**. Allow up to three seconds for the camera to confirm the mode. |
| Settings look stale | Refresh after using another controller. Disable automatic controls to unlock manual adjustments. |

**Found a bug?** Open an issue with your distribution, desktop session, app revision, reproduction steps and what you expected. Remove usernames, private paths, serial numbers, meeting details and identifiable images. For sensitive reports, follow [SECURITY.md](SECURITY.md).

## Development

With dependencies installed, run `make` and launch the checkout with `./link-controller`. Run `make test` for offscreen tests with simulated camera data and synthetic video. No webcam is required.

See [Contributing](CONTRIBUTING.md) for the project layout, clean installation tests, SDK updates and pull request guidance.

## License and disclaimer

The application code is free software under the [GNU General Public License, version 3 or later](LICENSE). You may use, modify and redistribute it under those terms. The separately downloaded [Insta360 Link SDK](https://github.com/Insta360Develop/Link-SDK) is governed by its own terms. This repository does not distribute the SDK or grant rights to it.

**Use this software at your own risk.** It is provided as is, without warranty to the extent permitted by applicable law. Bugs may cause unexpected camera movement, incorrect settings, interrupted calls or unintended exposure of video or audio. Compatibility, continued maintenance and support are not guaranteed. See sections 15–17 of the [license](LICENSE) for warranty and liability terms, including applicable exceptions.

Insta360 and its product names and trademarks belong to their respective owners. They are used here to identify compatible hardware. This project has no affiliation with Insta360.

[Official SDK guide](https://insta360develop.github.io/Insta360-Developer_Docs/en/link/uvc/guide/) · [Official camera documentation](https://onlinemanual.insta360.com/link2pro/en-us/tutorial/advanced-use/deskview-mode) · [Back to top](#link-controller-for-linux)
