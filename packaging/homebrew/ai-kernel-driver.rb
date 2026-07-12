# Homebrew formula for AI-Kernel-Driver.
#
# The core tool is pure-Python and dependency-free, so this formula installs it into an
# isolated virtualenv and exposes the `aikd` command on your PATH. It intentionally does NOT
# bundle psutil (the optional `live` extra) — the demo stream and consistency scorer work with
# zero third-party dependencies. Add live monitoring afterwards with:
#   "$(brew --prefix ai-kernel-driver)/libexec/bin/pip" install "psutil>=5.9"
#
# Install directly from this file (no tap needed):
#   brew install --build-from-source ./packaging/homebrew/ai-kernel-driver.rb
#
# Bump `url`/`sha256` to a release tarball + its checksum when cutting a tagged release.
class AiKernelDriver < Formula
  include Language::Python::Virtualenv

  desc "AI-Enhanced Kernel Monitoring: rolling anomaly detection + LLM self-consistency scoring"
  homepage "https://github.com/waleedsworld/AI-Kernel-Driver"
  url "https://github.com/waleedsworld/AI-Kernel-Driver/archive/refs/tags/v0.2.0.tar.gz"
  sha256 "0000000000000000000000000000000000000000000000000000000000000000"
  license "MIT"
  head "https://github.com/waleedsworld/AI-Kernel-Driver.git", branch: "main"

  depends_on "python@3.12"

  def install
    virtualenv_install_with_resources
  end

  test do
    # The dependency-free demo stream is the smoke test: 4 samples, exit cleanly.
    output = shell_output("#{bin}/aikd monitor --demo --samples 4")
    assert_match "summary:", output
    assert_match version.to_s, shell_output("#{bin}/aikd --version")
  end
end
