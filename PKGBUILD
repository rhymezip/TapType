# Maintainer: taptype <https://github.com/rhymezip/TapType>
pkgname=taptype
pkgver=1.2.1
pkgrel=1
pkgdesc="Terminal typing dojo (LEARN) & minimal speed test (PRACTICE) with zero runtime bloat"
arch=('any')
url="https://github.com/rhymezip/TapType"
license=('MIT')
depends=('python')
makedepends=('python-build' 'python-installer' 'python-hatchling' 'python-wheel')
source=("$pkgname-$pkgver.tar.gz::https://github.com/rhymezip/TapType/archive/refs/tags/v$pkgver.tar.gz")
sha256sums=('SKIP')

build() {
  cd "TapType-$pkgver"
  python -m build --wheel --no-isolation
}

package() {
  cd "TapType-$pkgver"
  python -m installer --destdir="$pkgdir" dist/*.whl
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
