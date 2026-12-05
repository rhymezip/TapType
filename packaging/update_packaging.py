#!/usr/bin/env python3
"""Generate release-ready Homebrew Formula, AUR PKGBUILD, and .SRCINFO files."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional, Sequence

HOMEBREW_TEMPLATE = """\
class Taptype < Formula
  include Language::Python::Virtualenv

  desc "Terminal typing dojo (LEARN) & minimal speed test (PRACTICE)"
  homepage "https://github.com/{repo}"
  url "{pypi_url}"
  sha256 "{pypi_sha256}"
  license "MIT"

  depends_on "python@3.12"

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match version.to_s, shell_output("#{{bin}}/taptype --version")
  end
end
"""

PKGBUILD_TEMPLATE = """\
# Maintainer: taptype <https://github.com/{repo}>
pkgname=taptype
pkgver={version}
pkgrel=1
pkgdesc="Terminal typing dojo (LEARN) & minimal speed test (PRACTICE) with zero runtime bloat"
arch=('any')
url="https://github.com/{repo}"
license=('MIT')
depends=('python')
makedepends=('python-build' 'python-installer' 'python-hatchling' 'python-wheel')
source=("$pkgname-$pkgver.tar.gz::https://github.com/{repo}/archive/refs/tags/v$pkgver.tar.gz")
sha256sums=('{github_sha256}')

build() {{
  cd "{repo_name}-$pkgver"
  python -m build --wheel --no-isolation
}}

package() {{
  cd "{repo_name}-$pkgver"
  python -m installer --destdir="$pkgdir" dist/*.whl
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}}
"""

SRCINFO_TEMPLATE = """\
pkgbase = taptype
\tpkgdesc = Terminal typing dojo (LEARN) & minimal speed test (PRACTICE) with zero runtime bloat
\tpkgver = {version}
\tpkgrel = 1
\turl = https://github.com/{repo}
\tarch = any
\tlicense = MIT
\tmakedepends = python-build
\tmakedepends = python-installer
\tmakedepends = python-hatchling
\tmakedepends = python-wheel
\tdepends = python
\tsource = taptype-{version}.tar.gz::https://github.com/{repo}/archive/refs/tags/v{version}.tar.gz
\tsha256sums = {github_sha256}

pkgname = taptype
"""


def render_packaging_files(
    *,
    version: str,
    pypi_sha256: str,
    github_sha256: str,
    repo: str = "rhymezip/TapType",
    out_dir: Path,
) -> None:
    """Write updated Homebrew formula and AUR PKGBUILD/.SRCINFO into `out_dir`."""
    clean_ver = version.lstrip("v").strip()
    repo_name = repo.split("/")[-1]
    pypi_url = (
        f"https://files.pythonhosted.org/packages/source/t/taptype/taptype-{clean_ver}.tar.gz"
    )

    homebrew_dir = out_dir / "homebrew"
    aur_dir = out_dir / "aur"
    homebrew_dir.mkdir(parents=True, exist_ok=True)
    aur_dir.mkdir(parents=True, exist_ok=True)

    (homebrew_dir / "taptype.rb").write_text(
        HOMEBREW_TEMPLATE.format(
            repo=repo,
            pypi_url=pypi_url,
            pypi_sha256=pypi_sha256,
        ),
        encoding="utf-8",
    )
    (aur_dir / "PKGBUILD").write_text(
        PKGBUILD_TEMPLATE.format(
            repo=repo,
            repo_name=repo_name,
            version=clean_ver,
            github_sha256=github_sha256,
        ),
        encoding="utf-8",
    )
    (aur_dir / ".SRCINFO").write_text(
        SRCINFO_TEMPLATE.format(
            repo=repo,
            version=clean_ver,
            github_sha256=github_sha256,
        ),
        encoding="utf-8",
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render Homebrew & AUR packaging files.")
    parser.add_argument("--version", required=True, help="Release version (e.g. 1.2.0 or v1.2.0).")
    parser.add_argument("--pypi-sha256", required=True, help="SHA256 of the PyPI sdist tarball.")
    parser.add_argument(
        "--github-sha256",
        default="SKIP",
        help="SHA256 of the GitHub tag archive tarball (default: SKIP).",
    )
    parser.add_argument(
        "--repo",
        default="rhymezip/TapType",
        help="GitHub owner/repo (default: rhymezip/TapType).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("packaging"),
        help="Output directory (default: packaging).",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    render_packaging_files(
        version=args.version,
        pypi_sha256=args.pypi_sha256,
        github_sha256=args.github_sha256,
        repo=args.repo,
        out_dir=args.out_dir,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
