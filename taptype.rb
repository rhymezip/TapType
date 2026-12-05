class Taptype < Formula
  include Language::Python::Virtualenv

  desc "Terminal typing dojo (LEARN) & minimal speed test (PRACTICE)"
  homepage "https://github.com/rhymezip/TapType"
  url "https://files.pythonhosted.org/packages/source/t/taptype/taptype-1.2.0.tar.gz"
  sha256 "REPLACE_WITH_PYPI_SDIST_SHA256"
  license "MIT"

  depends_on "python@3.12"

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/taptype --version")
  end
end
