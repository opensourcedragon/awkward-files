from awkward_files._core import awkward


@awkward(
    "json",
    "damage",
    what="The file stops partway through, before the last text and brackets are closed.",
    seen="Interrupted downloads, full disks, and programs stopped while saving.",
    reader="Refuse it and say that the file ends too early. Don't return the part that arrived.",
    repair=lambda data: data + b'pped"}]}',
)
def json_cut_off() -> bytes:
    return b'{"orders": [{"id": 1, "status": "paid"}, {"id": 2, "status": "shi'
