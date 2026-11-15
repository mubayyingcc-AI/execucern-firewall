# Configure PyPI Trusted Publishing

This repository publishes through GitHub Actions using OpenID Connect (OIDC). No long-lived PyPI API token is stored in GitHub. PyPI matches the short-lived GitHub identity against a trusted-publisher configuration for the `execucern` project.

The official PyPI and GitHub documentation recommends the `pypa/gh-action-pypi-publish` action, the `id-token: write` permission, and a GitHub environment for an additional deployment boundary. See the references at the end of this guide.

## Repository values

Use these exact values when configuring PyPI:

| Field | Value |
| --- | --- |
| GitHub owner | `mubayyingcc-AI` |
| Repository | `execucern-firewall` |
| PyPI project name | `execucern` |
| Workflow filename | `publish.yml` |
| GitHub environment | `pypi` |
| Release trigger | Git tag matching `v*.*.*` |

The workflow is located at `.github/workflows/publish.yml`. It runs tests, the LangChain security simulation, package building, Twine validation, and a tag/version consistency check before the publish job.

## 1. Confirm package metadata

From the repository root:

```bash
grep -E '^(name|version)' pyproject.toml
```

The expected values are:

```text
name = "execucern"
version = "0.1.0"
```

The PyPI project name must match the normalized package name in the build metadata. If these names diverge, a pending publisher can fail to create the intended project.

## 2. Create the GitHub environment

In GitHub:

1. Open `https://github.com/mubayyingcc-AI/execucern-firewall`.
2. Select **Settings** → **Environments**.
3. Select **New environment**.
4. Name it exactly `pypi`.
5. Save the environment.
6. Recommended: add a required reviewer or deployment rule so a release cannot publish without an explicit maintainer decision.
7. Recommended: restrict deployment to the `main` branch or the intended release tags if your GitHub plan exposes those controls.

The workflow references this environment in the `publish` job:

```yaml
environment:
  name: pypi
  url: https://pypi.org/p/execucern
```

The environment name is part of the identity PyPI checks when it is included in the trusted-publisher configuration. Spelling and capitalization must match.

## 3. Register the publisher on PyPI

Because `execucern` may not exist on PyPI yet, use a **pending publisher**. A pending publisher can create the project on its first successful publish and then becomes a normal publisher. It does not reserve the project name until it is used, so complete this step close to the first release.

1. Sign in to [PyPI](https://pypi.org/).
2. Open your account menu and choose **Publishing**. For an existing project, this is also available under the project's **Manage** → **Publishing** settings.
3. Choose **GitHub** as the trusted publisher.
4. For a new project, enter the pending project name `execucern`.
5. Enter:
   - **Owner:** `mubayyingcc-AI`
   - **Repository name:** `execucern-firewall`
   - **Workflow name:** `publish.yml`
   - **Environment name:** `pypi`
6. Select **Add**.
7. Confirm that the publisher appears in the pending-publishers list.

If the project already exists, add the same publisher from `https://pypi.org/manage/project/execucern/settings/publishing/` instead of creating a pending publisher.

Do not enter a PyPI username, password, or API token into this repository. The workflow intentionally omits `username` and `password` from the publish action.

## 4. Inspect the workflow permissions

The publish workflow contains:

```yaml
permissions:
  contents: read
  id-token: write
```

The `id-token: write` permission is required for GitHub Actions to request an OIDC token. The publish action exchanges that identity with PyPI. The workflow also uses:

```yaml
uses: pypa/gh-action-pypi-publish@release/v1
```

The workflow is tag-gated. It will not publish from an ordinary push to `main` or from a pull request.

## 5. Run the release checks locally

Create an isolated environment and run the same core checks:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test,audit]'
python -m pytest -q
python audit/langchain_security_simulation.py
pip install build twine
python -m build
python -m twine check dist/*
```

The current audit intentionally reports two layers: the raw firewall blocks or escalates the tool-policy attacks, while the optional DLP overlay catches the synthetic embedded-secret pattern. The base package does not claim complete DLP.

## 6. Create and push the release tag

The package metadata is currently `0.1.0`, so the matching tag is `v0.1.0`:

```bash
git checkout main
git pull --ff-only origin main
git tag -a v0.1.0 -m "Release v0.1.0"
git push origin v0.1.0
```

The workflow verifies that the tag name equals `v` plus the version in `pyproject.toml`. A mismatch fails before publishing.

## 7. Verify the run

In GitHub:

1. Open the repository's **Actions** tab.
2. Open the **Publish to PyPI** run for `v0.1.0`.
3. Confirm that `test-build` passes.
4. Confirm that the `pypi` environment approval is satisfied if protection is enabled.
5. Confirm that the publish job completes.
6. Open `https://pypi.org/project/execucern/` and verify the release.
7. Test installation in a clean environment:

```bash
python -m venv /tmp/execucern-pypi-check
source /tmp/execucern-pypi-check/bin/activate
python -m pip install --upgrade pip
pip install execucern==0.1.0
python -c 'from execucern import Firewall, Rule; print("Execucern installed")'
```

## Troubleshooting

**`invalid-publisher` or `invalid-pending-publisher`:** Check all four identity fields. The repository owner, repository name, workflow filename, and environment must match the PyPI configuration exactly. A repository rename or workflow rename requires updating the PyPI publisher.

**No OIDC token or permission error:** Confirm `id-token: write` is present in the workflow permissions and that the publish job has not overridden it with a narrower permission set.

**The workflow runs but PyPI does not match it:** Confirm the job uses the `pypi` environment and that the PyPI publisher was configured with the same environment. The workflow must be the top-level `.github/workflows/publish.yml` workflow, not an unsupported reusable-workflow arrangement.

**Project creation fails:** Confirm the pending publisher name is `execucern` and that `pyproject.toml` declares the same normalized project name. PyPI does not reserve a pending project name before first use.

**The workflow fails on a pull request:** That is expected. This workflow only publishes from a version tag. Do not weaken the trigger or use dangerous triggers such as `pull_request_target` for publishing.

**The package version already exists:** PyPI does not allow replacing an existing release file with the same version. Increase the version in `pyproject.toml`, update the changelog/release notes, commit, and create the matching new tag.

## References

- [PyPI: Publishing with a Trusted Publisher](https://docs.pypi.org/trusted-publishers/using-a-publisher/)
- [PyPI: Creating a project through OIDC](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
- [PyPI: Trusted Publisher troubleshooting](https://docs.pypi.org/trusted-publishers/troubleshooting/)
- [GitHub: Configuring OpenID Connect in PyPI](https://docs.github.com/actions/deployment/security-hardening-your-deployments/configuring-openid-connect-in-pypi)
