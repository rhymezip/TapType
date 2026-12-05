class Taptype < Formula
  desc "Terminal typing dojo (LEARN) & minimal speed test (PRACTICE)"
  homepage "https://github.com/rhymezip/TapType"
  url "https://files.pythonhosted.org/packages/source/t/taptype/taptype-1.2.0.tar.gz"
  sha256 "REPLACE_WITH_PYPI_SDIST_SHA256"
  license "MIT"

  livecheck do
    url "https://pypi.org/simple/taptype/"
    regex(%r{href=.*?/taptype[._-]v?(\d+(?:\.\d+)+)\.t}i)
  end

  def install
    libexec.install "taptype"
    if (buildpath/"assets/sounds").exist?
      (libexec/"taptype/assets").install "assets/sounds"
    end

    (bin/"taptype").write <<~EOS
      #!/bin/sh
      set -e
      PY=""
      for candidate in \
        python3 \
        "#{HOMEBREW_PREFIX}/bin/python3" \
        "#{HOMEBREW_PREFIX}/opt/python@3.15/bin/python3.15" \
        "#{HOMEBREW_PREFIX}/opt/python@3.14/bin/python3.14" \
        "#{HOMEBREW_PREFIX}/opt/python@3.13/bin/python3.13" \
        "#{HOMEBREW_PREFIX}/opt/python@3.12/bin/python3.12" \
        "#{HOMEBREW_PREFIX}/opt/python@3.11/bin/python3.11" \
        "#{HOMEBREW_PREFIX}/opt/python@3.10/bin/python3.10" \
        "#{HOMEBREW_PREFIX}/opt/python@3.9/bin/python3.9" \
        /usr/bin/python3
      do
        if command -v "$candidate" >/dev/null 2>&1; then
          if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
            PY="$candidate"
            break
          fi
        fi
      done
      if [ -z "$PY" ]; then
        echo "taptype requires Python 3.8 or newer. Install one with: brew install python" >&2
        exit 1
      fi
      export PYTHONPATH="#{libexec}${PYTHONPATH:+:$PYTHONPATH}"
      exec "$PY" -m taptype "$@"
    EOS
    chmod 0755, bin/"taptype"
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/taptype --version")
  end
end
