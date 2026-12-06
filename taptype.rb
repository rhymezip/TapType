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

  def self.find_python38_plus
    dirs = [ENV["HOMEBREW_PREFIX"], "/opt/homebrew", "/usr/local", "/usr"]
      .compact
      .map { |p| File.join(p, "bin") }
    dirs.concat(ENV["PATH"].to_s.split(File::PATH_SEPARATOR))
    candidates = []
    dirs.uniq.each do |dir|
      next unless File.directory?(dir)

      Dir.children(dir).each do |name|
        next unless name.match?(/\Apython3(?:\.\d+)?\z/)

        candidates << File.join(dir, name)
      end
    end
    candidates.uniq!
    candidates.sort_by! do |exe|
      m = File.basename(exe).match(/\Apython3\.(\d+)\z/)
      [m ? -m[1].to_i : 0, exe]
    end
    candidates.each do |exe|
      next unless File.executable?(exe)
      if Kernel.system(
        exe,
        "-c",
        "import sys, venv, ensurepip; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)",
      )
        return exe
      end
    end
    nil
  end

  depends_on "python@3.12" if find_python38_plus.nil?

  def install
    py = self.class.find_python38_plus || Formula["python@3.12"].opt_bin/"python3.12"
    system py, "-m", "venv", libexec
    system libexec/"bin/python", "-m", "pip", "install",
           "--no-cache-dir", "--disable-pip-version-check", buildpath
    bin.install_symlink libexec/"bin/taptype"
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/taptype --version")
  end
end
