"""The Python functions, the pytest decorator and the command."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from awkward_files import _core, each, find, get
from awkward_files._cli import main

pytest_plugins = ["pytester"]


def test_get() -> None:
    file = get("csv-utf-16")
    assert (file.format, file.kind, file.valid) == ("csv", "encoding", True)
    assert file.data.decode("utf-16").startswith("name,city")


def test_get_unknown() -> None:
    with pytest.raises(KeyError, match="no awkward file is called 'nope'"):
        get("nope")


def test_find() -> None:
    assert get("csv-utf-16") in find(format="csv")
    assert {file.format for file in find(format="csv")} == {"csv"}
    assert {file.kind for file in find(kind="damage")} == {"damage"}
    assert {file.valid for file in find(valid=False)} == {False}
    assert len(find(valid=True)) + len(find(valid=False)) == len(find())


def test_find_unknown() -> None:
    with pytest.raises(ValueError, match="unknown format 'cvs', choose from: csv"):
        find(format="cvs")


def test_each_refuses_to_run_nothing() -> None:
    with pytest.raises(ValueError, match="no awkward file has format='csv', kind='damage'"):
        each(format="csv", kind="damage", valid=True)


def test_content_cant_be_changed_by_a_test() -> None:
    get("csv-utf-16").content.clear()
    assert get("csv-utf-16").content


def test_registering_needs_content_or_repair() -> None:
    with pytest.raises(ValueError, match="give content for a valid file, or repair"):
        _core.awkward("csv", "encoding", what=".", seen=".", reader=".")(lambda: b"")


def test_save(tmp_path: Path) -> None:
    path = get("json-cut-off").save(tmp_path)
    assert path == tmp_path / "json-cut-off.json"
    assert path.read_bytes() == get("json-cut-off").data


def test_list(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list", "--broken"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == len(find(valid=False))
    assert any(line.startswith("json-cut-off  (broken)  The file stops") for line in lines)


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


def test_readme_example(pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch) -> None:
    """The README's test runs as written, and catches a reader that ignores the encoding."""
    # pytester reads the output as UTF-8, but Windows would print it in another encoding.
    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")
    readme = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
    (example,) = re.findall(r"```python\n(.*?)```", readme, re.S)
    good = "import csv\ndef read_table(path, encoding):\n"
    good += "    with open(path, newline='', encoding=encoding) as f:\n"
    good += "        return list(csv.reader(f))\n"
    pytester.makepyfile(test_example=example, my_app=good)
    count = len(find(format="csv", valid=True))
    pytester.runpytest_subprocess().assert_outcomes(passed=count)
    pytester.makepyfile(my_app=good.replace("encoding=encoding", "encoding='latin-1'"))
    assert pytester.runpytest_subprocess().parseoutcomes()["failed"] >= 1


def test_command_is_installed() -> None:
    command = Path(sys.executable).parent / "awkward-files"
    result = subprocess.run([command, "list", "--json"], capture_output=True, check=True)
    assert len(json.loads(result.stdout)) == len(find())
