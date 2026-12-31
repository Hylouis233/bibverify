import json
import tomllib
from pathlib import Path

from tools.generate_channel_metadata import REPOSITORY, generate

ROOT = Path(__file__).resolve().parents[1]


def test_license_metadata_matches_source():
    license_text = (ROOT / "LICENSE").read_bytes()
    assert b"SPDX-License-Identifier: LicenseRef-MITNC-1.0" in license_text
    assert (ROOT / "npm/LICENSE").read_bytes() == license_text

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["license"] == "LicenseRef-MITNC-1.0"
    assert project["license-files"] == ["LICENSE"]

    package = json.loads((ROOT / "npm/package.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "npm/package-lock.json").read_text(encoding="utf-8"))
    assert package["license"] == lock["packages"][""]["license"] == "SEE LICENSE IN LICENSE"

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert 'org.opencontainers.image.licenses="LicenseRef-MITNC-1.0"' in dockerfile
    for filename in ("README.md", "README_CN.md"):
        readme = (ROOT / filename).read_text(encoding="utf-8")
        assert "license-MITNC--1.0-blue.svg" in readme
        assert "[MIT License](LICENSE)" not in readme


def test_generated_manifests_use_version_specific_custom_license(tmp_path):
    version = "9.9.9"
    release_dir = tmp_path / "release"
    release_dir.mkdir()
    for target in ("windows-x64", "macos-x64", "macos-arm64", "linux-x64", "linux-arm64"):
        suffix = ".exe" if target.startswith("windows") else ".tar.gz"
        (release_dir / f"bibverify-{version}-{target}{suffix}").write_bytes(b"fixture")

    output = tmp_path / "metadata"
    generate(release_dir, output, version)
    url = f"{REPOSITORY}/blob/v{version}/LICENSE"
    formula = (output / "bibverify.rb").read_text(encoding="utf-8")
    assert "license :cannot_represent" in formula
    assert url in formula
    scoop = json.loads((output / "bibverify.json").read_text(encoding="utf-8"))
    assert scoop["license"] == url
    winget = (output / "Hylouis233.Bibverify.locale.en-US.yaml").read_text(encoding="utf-8")
    assert "License: MITNC-1.0\n" in winget
    assert f"LicenseUrl: {url}\n" in winget
