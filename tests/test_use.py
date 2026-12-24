"""The Python functions, the pytest decorator and the command."""

import copy
import hashlib
import json
import os
import pickle
import re
import subprocess
import sys
from pathlib import Path

import pytest

from awkward_files import FORMATS, AwkwardFile, _core, each, find, get
from awkward_files._cli import main

pytest_plugins = ["pytester"]

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
CONTRIBUTING = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
COMMAND = Path(sys.executable).parent / "awkward-files"


def test_get() -> None:
    file = get("csv-utf-16")
    assert (file.format, file.kind, file.valid) == ("csv", "encoding", True)
    assert file.data.decode("utf-16").startswith("name,city")


def test_get_unknown() -> None:
    with pytest.raises(KeyError, match="is called 'nope', `awkward-files list` shows them all"):
        get("nope")
    with pytest.raises(KeyError, match=r"did you mean 'csv-semicolons'\?"):
        get("csv-semicolon")


def test_find() -> None:
    assert get("csv-utf-16") in find(format="csv")
    assert {file.format for file in find(format="csv")} == {"csv"}
    assert {file.kind for file in find(kind="damage")} == {"damage"}
    assert {file.valid for file in find(valid=False)} == {False}
    assert len(find(valid=True)) + len(find(valid=False)) == len(find())


def test_find_unknown() -> None:
    with pytest.raises(ValueError, match="unknown format 'cvs', choose from: csv"):
        find(format="cvs")
    with pytest.raises(ValueError, match=r"unknown format \['csv', 'json'\], choose from: csv"):
        find(format=["csv", "json"])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="valid must be True, False or None, not 'yes'"):
        find(valid="yes")  # type: ignore[arg-type]


@pytest.mark.parametrize("mistake", ["csv", test_get])
def test_each_without_named_choices(mistake: object) -> None:
    with pytest.raises(TypeError, match=r"write @each\(\) for every file, or name the choices"):
        each(mistake)  # type: ignore[arg-type]


def test_each_refuses_to_run_nothing() -> None:
    with pytest.raises(ValueError, match="no awkward file has format='csv', kind='damage'"):
        each(format="csv", kind="damage", valid=True)


def test_content_cant_be_changed_by_a_test() -> None:
    get("csv-utf-16").content.clear()
    assert get("csv-utf-16").content


def test_read_with_cant_be_changed_by_a_test() -> None:
    get("csv-utf-16").read_with.clear()
    assert get("csv-utf-16").read_with == {"encoding": "utf-16"}


def test_registering_needs_content_or_repair() -> None:
    with pytest.raises(ValueError, match="give content for a valid file, or repair"):
        _core.awkward("csv", "encoding", what=".", seen=".", reader=".")(lambda: b"")


def test_registering_refuses_unknown_settings() -> None:
    register = _core.awkward(
        "csv", "encoding", what=".", seen=".", reader=".", content=[], read_with={"quote": "'"}
    )
    with pytest.raises(ValueError, match="unknown setting 'quote', choose from: encoding, delim"):
        register(lambda: b"")


def test_a_new_file_needs_one_function(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_core, "_registered", {})

    @_core.awkward("image", "empty", what="A.", seen="B.", reader="C.", content=1, extension=".ico")
    def tiny_icon() -> bytes:
        return b"icon"

    file = _core._registered["tiny-icon"]
    assert (file.filename, file.valid, file.data) == ("tiny-icon.ico", True, b"icon")
    with pytest.raises(ValueError, match="two files called 'tiny-icon'"):
        _core.awkward("image", "empty", what="A.", seen="B.", reader="C.", content=1)(tiny_icon)


def test_content_can_be_null() -> None:
    assert get("json-just-null").valid
    assert get("json-just-null").content is None


def test_files_can_be_put_in_a_set_and_copied() -> None:
    assert set(find()) == {get(file.id) for file in find()}
    assert copy.deepcopy(get("csv-utf-16")) is get("csv-utf-16")


@each()
def test_files_can_be_sent_to_another_process(awkward_file: AwkwardFile) -> None:
    assert pickle.loads(pickle.dumps(awkward_file)) is awkward_file


def test_only_the_big_numbers_get_rounded_in_javascript() -> None:
    """JavaScript stores every number as a float, so the README has a warning about that file."""

    def rounded(value: object) -> bool:
        if isinstance(value, dict | list):
            return any(map(rounded, value.values() if isinstance(value, dict) else value))
        return isinstance(value, int) and int(float(value)) != value

    assert [file.id for file in find() if rounded(file.describe())] == ["json-big-numbers"]
    assert b"9007199254740993" in get("json-big-numbers").data


def test_save(tmp_path: Path) -> None:
    path = get("json-cut-off").save(tmp_path)
    assert path == tmp_path / "json-cut-off.json"
    assert path.read_bytes() == get("json-cut-off").data


def test_list(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list", "--broken"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == len(find(valid=False))
    assert any(line.startswith("json-cut-off  (broken)  The file stops") for line in lines)


@pytest.mark.parametrize("command", [["list"], ["list", "--json"], ["export", "new"]])
def test_no_file_matches(
    command: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main([*command, "--format", "csv", "--kind", "metadata"]) == 1
    assert capsys.readouterr() == ("", "awkward-files: no file matches all of those choices\n")
    assert not list(tmp_path.iterdir())


def test_export(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "new" / "folder"
    assert main(["export", str(folder)]) == 0
    entries = json.loads((folder / "awkward-files.json").read_bytes())
    assert [entry["id"] for entry in entries] == [file.id for file in find()]
    for entry in entries:
        data = (folder / entry["filename"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry["sha256"]
    assert len(list(folder.iterdir())) == len(entries) + 1


def test_export_to_a_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "taken").touch()
    assert main(["export", str(tmp_path / "taken")]) == 1
    assert "can't write the files" in capsys.readouterr().err


def test_export_needs_a_folder_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """As in `awkward-files export "$FOLDER"` when FOLDER isn't set."""
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="2"):
        main(["export", ""])
    assert "the folder has no name" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


def test_exported_files_survive_git(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """With the README's line, and the setting that Git for Windows suggests."""

    def git(*arguments: str) -> None:
        who = ["-c", "user.name=test", "-c", "user.email=test@example.invalid"]
        settings = ["-c", "core.autocrlf=true", "-c", "commit.gpgsign=false", *who]
        subprocess.run(["git", *settings, *arguments], cwd=tmp_path, check=True)

    (line,) = [block for block in readme_blocks("text") if "-text" in block]
    (tmp_path / ".gitattributes").write_text(line, encoding="utf-8")
    folder = tmp_path / "some-folder"
    assert main(["export", str(folder)]) == 0
    git("init", "--quiet")
    git("add", ".")
    git("commit", "--quiet", "--message", "Add the files")
    for path in folder.iterdir():
        path.unlink()
    git("checkout", "--quiet", "--", "some-folder")
    for file in find():
        assert (folder / file.filename).read_bytes() == file.data, file.id


def readme_blocks(language: str) -> list[str]:
    return re.findall(rf"```{language}\n(.*?)```", README, re.S)


def failures(result: pytest.RunResult) -> set[str]:
    return set(re.findall(r"^FAILED \S+?::(\S+)", result.stdout.str(), re.M))


@pytest.fixture
def utf_8_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """pytester reads the output as UTF-8, but Windows would print it in another encoding."""
    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")


@pytest.mark.usefixtures("utf_8_output")
def test_readme_quick_start(pytester: pytest.Pytester) -> None:
    """The first reader fails on the files that the README names, and the second on none."""
    example, fixed, *_ = readme_blocks("python")
    output = readme_blocks("text")[0]
    named = set(re.findall(r"^FAILED test_people.py::(\S+)", output, re.M))
    assert named
    pytester.makepyfile(test_people=example)
    assert failures(pytester.runpytest_subprocess("-q")) == named
    reader = re.compile(r"def read_table.*?\n\n\n", re.S)
    pytester.makepyfile(test_people=reader.sub(lambda _: fixed + "\n\n", example))
    count = len(find(format="csv", valid=True))
    pytester.runpytest_subprocess("-q").assert_outcomes(passed=count)


@pytest.mark.usefixtures("utf_8_output")
def test_readme_broken_files(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(test_settings=readme_blocks("python")[2])
    failed = failures(pytester.runpytest_subprocess("-q"))
    assert failed == {"test_refuses_broken_json[json-not-a-number]"}


@pytest.mark.usefixtures("utf_8_output")
def test_readme_skipping(pytester: pytest.Pytester) -> None:
    example, _, _, skipping, *_ = readme_blocks("python")
    before_the_test = example[: example.index("@each")]
    pytester.makepyfile(test_people=before_the_test + skipping)
    result = pytester.runpytest_subprocess("-q")
    assert result.parseoutcomes()["skipped"] == 1
    assert "test_read_table[csv-long-field]" not in failures(result)


def test_readme_lookups() -> None:
    """The comment after each line of the README's last example is what the line returns."""
    names: dict[str, object] = {}
    checked = 0
    for line in readme_blocks("python")[4].splitlines():
        code, _, comment = line.partition("  # ")
        if comment:
            assert repr(eval(code, names)) == comment.strip()
            checked += 1
        else:
            exec(code, names)
    assert checked


def test_readme_table_of_formats() -> None:
    assert re.findall(r"^\| `(\w+)` \|", README, re.M) == list(FORMATS)
    assert len(find()) > int(re.search(r"more than (\d+) files", README)[1])  # type: ignore[index]


def test_readme_links_work_on_pypi() -> None:
    """PyPI shows the README without the files next to it, so links need the whole address."""
    links = re.findall(r"\]\(([^)]+)\)", README)
    ours = "https://github.com/opensourcedragon/awkward-files/blob/main/"
    assert all(link.startswith("https://") for link in links)
    files = [link.removeprefix(ours) for link in links if link.startswith(ours)]
    assert files
    assert all((ROOT / file).is_file() for file in files)


def test_contributing_shows_a_real_file() -> None:
    (example,) = re.findall(r"```python\n(.*?)```", CONTRIBUTING, re.S)
    assert example in (ROOT / "src/awkward_files/catalogue/csv_files.py").read_text("utf-8")


@pytest.mark.parametrize("arguments", [["list"], ["list", "--json"]])
def test_list_when_the_terminal_lacks_a_letter(arguments: list[str]) -> None:
    environment = {**os.environ, "PYTHONIOENCODING": "ascii"}
    result = subprocess.run([COMMAND, *arguments], capture_output=True, env=environment)
    assert (result.returncode, result.stderr) == (0, b"")
    assert result.stdout.isascii()


def test_list_when_nobody_reads_to_the_end() -> None:
    with subprocess.Popen(
        [COMMAND, "list", "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE
    ) as process:
        assert process.stdout and process.stderr
        process.stdout.readline()
        process.stdout.close()
        assert process.stderr.read() == b""


@pytest.mark.skipif(sys.platform == "win32", reason="needs a Unix shell")
def test_list_when_the_output_is_closed() -> None:
    result = subprocess.run(["sh", "-c", '"$0" list >&-', COMMAND], capture_output=True)
    assert (result.returncode, result.stderr) == (0, b"")


@pytest.mark.skipif(sys.platform != "linux", reason="only Linux has /dev/full")
def test_list_when_the_disk_is_full() -> None:
    with open("/dev/full", "wb") as full:
        result = subprocess.run([COMMAND, "list"], stdout=full, stderr=subprocess.PIPE)
    assert result.returncode == 1
    assert result.stderr.startswith(b"awkward-files: can't write the output: ")
    assert result.stderr.count(b"\n") == 1


def test_command_is_installed() -> None:
    result = subprocess.run([COMMAND, "list", "--json"], capture_output=True, check=True)
    assert len(json.loads(result.stdout)) == len(find())
