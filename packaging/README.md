# Packaging & Release Setup (`pip` / Homebrew / AUR)

`taptype` includes automated GitHub Actions release workflows (`.github/workflows/release.yml`) and templates for PyPI, Homebrew, and Arch Linux AUR.

## How a Release Works

1. Bump the version in `pyproject.toml` and `taptype/__init__.py` (and move `CHANGELOG.md` entries under the new version).
2. Create and push a version tag:
   ```bash
   git tag v1.2.0
   git push origin v1.2.0
   ```
3. `.github/workflows/release.yml` runs automatically:
   - Verifies tag version parity, `ruff`, `mypy`, `pytest`, wheel/sdist build, and `twine check`.
   - Creates a GitHub Release with `.whl`, `.tar.gz`, `taptype.rb`, `PKGBUILD`, and `.SRCINFO`.
   - Publishes to PyPI (`pip install taptype`).
   - Updates your Homebrew tap formula (if configured).
   - AUR publishing job is prepared and disabled by default until AUR membership is active.

---

## 1. PyPI (`pip install taptype`)

Recommended: **PyPI Trusted Publishing (OIDC)** — no long-lived API token required.
1. On PyPI → *Your projects* → *Publishing* (or *Add a new pending publisher*):
   - **PyPI Project Name:** `taptype`
   - **Owner:** `rhymezip`
   - **Repository name:** `TapType`
   - **Workflow name:** `release.yml`
   - **Environment name:** `pypi`
2. In GitHub repo Settings → *Environments*, create an environment named `pypi`.

*(Alternative: If you prefer an API token instead of Trusted Publishing, set `PYPI_API_TOKEN` in the `pypi` environment secrets and uncomment the `password:` line in `.github/workflows/release.yml`.)*

---

## 2. Homebrew (`brew install <owner>/tap/taptype`)

1. Create a public GitHub repository named `homebrew-tap` (e.g., `rhymezip/homebrew-tap`).
2. In this repo's Settings → *Secrets and variables* → *Actions*:
   - **Variable** `HOMEBREW_TAP_REPO`: `rhymezip/homebrew-tap`
   - **Secret** `HOMEBREW_TAP_TOKEN`: GitHub PAT with `contents: write` on `homebrew-tap`
3. On each release, `publish-homebrew` automatically updates `Formula/taptype.rb` in that tap repository.

---

## 3. Arch Linux AUR (`yay -S taptype`) — Currently Disabled

`packaging/aur/PKGBUILD`, `packaging/aur/.SRCINFO`, and the `publish-aur` job in `.github/workflows/release.yml` are ready to use, with publishing intentionally disabled (`if: false && ...`) while AUR membership is pending.

When your AUR account is active:
1. Add your SSH public key to your AUR account and add these repository secrets:
   - `AUR_SSH_PRIVATE_KEY`
   - `AUR_USERNAME`
   - `AUR_EMAIL`
2. Add repository variable `AUR_ENABLED=true`.
3. Remove `false && ` from the `publish-aur` job condition in `.github/workflows/release.yml`.
