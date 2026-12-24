# Changelog

Changes that users will notice. Version numbers follow [semantic versioning](https://semver.org). A new minor version may
add files, which can make a test that uses `each` or `find` fail. Before 1.0, it may also change or remove files.

## Unreleased

The first version, which will be 0.1.0.

- 97 awkward files: CSV, JSON, plain text, XLSX, ZIP, PDF and images. Each has a description, and each valid one the
  content that a good reader should return.
- `each` runs a pytest test once per file. `find` and `get` look files up. A file can be sent to another process, for
  example to stop a reader that hangs.
- `awkward-files list` shows the files, and `awkward-files export` writes them to a folder for use from other languages.
