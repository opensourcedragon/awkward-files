import zlib

from awkward_files._core import awkward
from awkward_files._writers.zips import SIZES_AFTER_DATA, Entry, zip_file

HELLO = Entry(b"hello.txt", b"Hello!\n")
NOTES = Entry(b"notes/today.txt", b"Buy tea.\n")


@awkward(
    "zip",
    "empty",
    what="There are no files in it. The whole archive is a 22-byte end record.",
    seen="Backups and exports of an empty folder.",
    reader="Return no files. Don't call it damaged.",
    content=[],
)
def zip_empty() -> bytes:
    return zip_file([])


@awkward(
    "zip",
    "encoding",
    what="File names are in the old DOS character set, which is the default for ZIP.",
    seen="Archives made by older Windows and DOS programs.",
    reader="Read names as code page 437 unless they are marked as UTF-8.",
    content=[["café.txt", "Two teas.\n"], ["10½.txt", "Shoe size.\n"]],
)
def zip_old_dos_names() -> bytes:
    return zip_file(
        [
            Entry("café.txt".encode("cp437"), b"Two teas.\n"),
            Entry("10½.txt".encode("cp437"), b"Shoe size.\n"),
        ]
    )


@awkward(
    "zip",
    "encoding",
    what="File names are in UTF-8, but the mark that says so is missing.",
    seen="Archives made by some versions of the Mac's Finder and by simple scripts.",
    reader="Let the caller choose the encoding of names. By the rules, 東京 is read as garbage.",
    read_with={"encoding": "utf-8"},
    content=[["東京.txt", "Tokyo\n"], ["Kraków.txt", "Krakow\n"]],
)
def zip_unmarked_utf_8_names() -> bytes:
    return zip_file(
        [Entry("東京.txt".encode(), b"Tokyo\n"), Entry("Kraków.txt".encode(), b"Krakow\n")]
    )


@awkward(
    "zip",
    "structure",
    what="Two files inside have exactly the same name, with different text.",
    seen="Archives that a script added to twice, such as rebuilt packages.",
    reader="Report both. Extracted to a folder, one of them silently replaces the other.",
    content=[["report.txt", "First version.\n"], ["report.txt", "Second version.\n"]],
)
def zip_repeated_name() -> bytes:
    return zip_file(
        [Entry(b"report.txt", b"First version.\n"), Entry(b"report.txt", b"Second version.\n")]
    )


@awkward(
    "zip",
    "structure",
    what="Two names differ only in capital letters.",
    seen="Archives of projects made on Linux.",
    reader="Keep both. Extracted on Windows or a Mac, one usually replaces the other.",
    content=[["README.txt", "Capitals.\n"], ["readme.txt", "Small letters.\n"]],
)
def zip_names_differ_by_case() -> bytes:
    return zip_file(
        [Entry(b"README.txt", b"Capitals.\n"), Entry(b"readme.txt", b"Small letters.\n")]
    )


@awkward(
    "zip",
    "metadata",
    what="There is other data in front of the archive.",
    seen="Self-extracting archives, and Python programs packed into one file.",
    reader="Find the archive from its end, and don't insist that the file starts with PK.",
    content=[["hello.txt", "Hello!\n"]],
)
def zip_data_in_front() -> bytes:
    return zip_file([HELLO], before=b"This line isn't part of the archive.\n")


@awkward(
    "zip",
    "metadata",
    what="A 60,000-letter comment at the end hides the record that readers look for there.",
    seen="Licence texts and build details stored as an archive comment, though usually shorter.",
    reader="Search back up to 65,557 bytes from the end. Don't look only at the last few.",
    content=[["hello.txt", "Hello!\n"]],
)
def zip_long_comment() -> bytes:
    return zip_file([HELLO], comment=b"remark " * 8_571 + b"end")


@awkward(
    "zip",
    "structure",
    what="The sizes come after each file's data, and the header in front of it says zero.",
    seen="Archives written straight to a network connection, without knowing the sizes first.",
    reader="Take sizes from the directory at the end. Don't return empty files.",
    content=[["hello.txt", "Hello!\n"], ["notes/today.txt", "Buy tea.\n"]],
)
def zip_sizes_after_data() -> bytes:
    entries = (HELLO, NOTES)
    return zip_file([Entry(e.name, e.data, flags=SIZES_AFTER_DATA) for e in entries])


@awkward(
    "zip",
    "structure",
    what="It's tiny, but uses the ZIP64 layout meant for archives over 4 GB.",
    seen="Archives from programs that always use ZIP64, in case the archive gets big.",
    reader="Read the ZIP64 records. Don't take the filler values for real sizes.",
    content=[["hello.txt", "Hello!\n"], ["notes/today.txt", "Buy tea.\n"]],
)
def zip_small_zip64() -> bytes:
    return zip_file([HELLO, NOTES], zip64=True)


@awkward(
    "zip",
    "metadata",
    what="The files are dated day 0 of month 0, because no date was filled in.",
    seen="Archives from build tools that leave dates out so that every build is the same.",
    reader="Read the files, and treat the date as unknown. Making a date of it fails.",
    content=[["hello.txt", "Hello!\n"]],
)
def zip_no_dates() -> bytes:
    return zip_file([Entry(HELLO.name, HELLO.data, date=0)])


@awkward(
    "zip",
    "structure",
    what="Next to the real file are hidden ones that a Mac added.",
    seen="Many archives made with 'Compress' on a Mac.",
    reader="Return all of them, but don't take what's in the __MACOSX folder for the user's files.",
    content=[
        ["prices.csv", "item,price\ntea,2\n"],
        ["__MACOSX/._prices.csv", "\0\5\x16\7\0\2\0\0Mac OS X        \0\0"],
    ],
)
def zip_mac_extras() -> bytes:
    return zip_file(
        [
            Entry(b"prices.csv", b"item,price\ntea,2\n"),
            Entry(b"__MACOSX/._prices.csv", b"\0\5\x16\7\0\2\0\0Mac OS X        \0\0"),
        ]
    )


@awkward(
    "zip",
    "damage",
    what="A file inside doesn't match its checksum, because one letter has changed.",
    seen="Failing disks and faulty transfers.",
    reader="Refuse that file and name it. Don't return the changed text.",
    repair=lambda data: data.replace(b"Owed: 900", b"Owed: 100"),
)
def zip_wrong_checksum() -> bytes:
    checksum = zlib.crc32(b"Owed: 100\n")
    return zip_file([HELLO, Entry(b"bill.txt", b"Owed: 900\n", checksum=checksum)])


@awkward(
    "zip",
    "damage",
    what="The end is missing, and the directory that lists the files with it.",
    seen="Interrupted downloads and uploads.",
    reader="Refuse it and say that the file ends too early.",
    repair=lambda data: zip_file([HELLO, NOTES]),
)
def zip_cut_off() -> bytes:
    return zip_file([HELLO, NOTES])[:90]
