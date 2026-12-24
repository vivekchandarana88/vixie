# Code signing policy

**Status: vixie is not signed yet.** It is being prepared for free code signing by SignPath.io, with a certificate by SignPath Foundation. Until a release says that it is signed, Windows cannot verify its publisher.

Once vixie is accepted, this applies to every release:

> Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org)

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
