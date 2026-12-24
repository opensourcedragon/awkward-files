# Releasing

Publishing a release on GitHub starts `.github/workflows/release.yml`, which builds the package and uploads it to PyPI.
It uses [trusted publishing](https://docs.pypi.org/trusted-publishers/), so there is no password or token to store.

## Once, before the first release

1. Create an account at <https://pypi.org/account/register/> and turn on two-factor authentication.
2. Check that <https://pypi.org/project/awkward-files/> says the page isn't found. If there is a project there, the name
   has been taken, and this one needs a new name.
3. At <https://pypi.org/manage/account/publishing/>, add a pending publisher for GitHub:
   - PyPI project name: `awkward-files`
   - Owner: `opensourcedragon`
   - Repository name: `awkward-files`
   - Workflow name: `release.yml`
   - Environment name: `pypi`

   This doesn't reserve the name, so make the first release soon afterwards.
4. In the README, change the install command to `pip install pytest awkward-files`, and remove the two places that say the
   package isn't on PyPI and needs Git. Do this just before the release, because PyPI shows the README from the released
   version.

## Every release

1. Choose the version number. The first is `0.1.0`, which `pyproject.toml` already says. After that, change `version`
   there. New files need a new minor version, such as 0.2.0, because they can make people's tests fail.
2. If files or readers have changed, make the table again on Linux: `uv sync --upgrade`, then
   `uv run python tests/survey.py > docs/readers.md`. Look through the differences.
3. In `CHANGELOG.md`, add anything that is missing, and rename "Unreleased" to the version and today's date, such as
   `## 0.1.0 (2027-01-04)`. For the first release, also remove the line that says "which will be 0.1.0".
4. Commit, push to `main`, and wait for the CI workflow to pass. Look at the macOS workflow too.
5. On GitHub, go to **Releases > Draft a new release**. Under **Choose a tag**, type `v` and the version, such as
   `v0.1.0`, and create it on `main`. Paste in the changelog entry and click **Publish release**.
6. Watch the **Release** workflow under **Actions**. It stops before uploading if the tag and the version in
   `pyproject.toml` don't match.
7. Try it as a new user would:

   ```console
   uvx awkward-files list
   ```

If the upload fails with `invalid-publisher`, one of the details in step 3 of the first list doesn't match. Correct it
on PyPI and rerun the failed job. A version number can't be used twice on PyPI, even after deleting it. If a release is
broken, fix it and release the next number.
