# vixie. Copyright (C) 2026 Vivek Chandarana <https://vivekchandarana.in>
# SPDX-License-Identifier: GPL-3.0-only
# This notice must be preserved in all copies and modified versions. Additional terms: see NOTICE.
"""Prepares the folder that becomes vixie's Microsoft Store package.

    python store/make_layout.py <built app> <output folder>

The identity below was assigned by Partner Center (Product identity). It is public: every Store app shows it.
"""
import os
import shutil
import sys
from xml.sax.saxutils import escape, quoteattr

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from vixie_update import APP_VERSION

app, out = sys.argv[1], sys.argv[2]
name = "VivekChandarana.vixie"
publisher = "CN=DEEA9A0C-4DD1-4133-827A-65743337EAD7"
publisher_name = "Vivek Chandarana"

if os.path.exists(out) and os.listdir(out):
    sys.exit(f"{out} is not empty")
shutil.copytree(app, out, dirs_exist_ok=True)

icon = Image.open(os.path.join(ROOT, "vixie_icon.png")).convert("RGBA")
icon = icon.crop(icon.getbbox())
assets = os.path.join(out, "Assets")
os.makedirs(assets)


def tile(file, width, height, part):
    """The icon centred on a transparent tile, filling `part` of its height."""
    size = max(1, round(min(width, height) * part))
    small = icon.copy()
    small.thumbnail((size, size), Image.LANCZOS)
    pic = Image.new("RGBA", (width, height))
    pic.alpha_composite(small, ((width - small.width) // 2, (height - small.height) // 2))
    pic.save(os.path.join(assets, file), optimize=True)


for scale in (100, 125, 150, 200, 400):
    k = scale / 100
    tile(f"Square150x150Logo.scale-{scale}.png", round(150 * k), round(150 * k), 0.62)
    tile(f"Square44x44Logo.scale-{scale}.png", round(44 * k), round(44 * k), 0.92)
    tile(f"Wide310x150Logo.scale-{scale}.png", round(310 * k), round(150 * k), 0.62)
    tile(f"StoreLogo.scale-{scale}.png", round(50 * k), round(50 * k), 0.92)
for size in (16, 20, 24, 30, 32, 36, 40, 48, 64, 96, 256):  # taskbar and lists, without a coloured plate
    for kind in ("", "_altform-unplated", "_altform-lightunplated"):
        tile(f"Square44x44Logo.targetsize-{size}{kind}.png", size, size, 1.0)

manifest = f'''<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:desktop="http://schemas.microsoft.com/appx/manifest/desktop/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         IgnorableNamespaces="uap desktop rescap">
  <Identity Name={quoteattr(name)} Publisher={quoteattr(publisher)} Version="{APP_VERSION}.0" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>vixie</DisplayName>
    <PublisherDisplayName>{escape(publisher_name)}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="en-us" />
  </Resources>
  <Applications>
    <Application Id="vixie" Executable="vixie.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="vixie" Description="Speak, and clean text appears where your cursor is"
                          BackgroundColor="transparent" Square150x150Logo="Assets\\Square150x150Logo.png" Square44x44Logo="Assets\\Square44x44Logo.png">
        <uap:DefaultTile Wide310x150Logo="Assets\\Wide310x150Logo.png" />
      </uap:VisualElements>
      <Extensions>
        <desktop:Extension Category="windows.startupTask" Executable="vixie.exe" EntryPoint="Windows.FullTrustApplication">
          <desktop:StartupTask TaskId="vixie" Enabled="false" DisplayName="vixie" />
        </desktop:Extension>
      </Extensions>
    </Application>
  </Applications>
  <Capabilities>
    <Capability Name="internetClient" />
    <rescap:Capability Name="runFullTrust" />
    <DeviceCapability Name="microphone" />
  </Capabilities>
</Package>
'''
with open(os.path.join(out, "AppxManifest.xml"), "w", encoding="utf-8") as f:
    f.write(manifest)
print(f"{name} {APP_VERSION}.0 by {publisher}: {len(os.listdir(assets))} pictures")
