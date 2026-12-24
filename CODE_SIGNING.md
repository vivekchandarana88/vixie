# Code signing policy

**Status: vixie is not signed yet.** Windows cannot verify its publisher, so it may warn you or block the installer. Every download can be checked against the SHA-256 fingerprint in [version.json](version.json). vixie does this by itself before it installs an update.

The rules below apply to every signed release, once there is one.

## Who does what

| Role | Who |
|---|---|
| Committers and reviewers | [Vivek Chandarana](https://github.com/vivekchandarana88) |
| Approvers of each signed release | [Vivek Chandarana](https://github.com/vivekchandarana88) |

Changes from anyone else are reviewed before they are merged. Everyone with a role uses two-factor authentication.

## What is signed

Only `vixie.exe` and the installer, built by [this public workflow](.github/workflows/release.yml) from the source in this repository. Libraries by others are included as their makers publish them, see [THIRD_PARTY.md](THIRD_PARTY.md). Nobody can sign a file built elsewhere.

## Privacy

See the [privacy policy](PRIVACY.md).
