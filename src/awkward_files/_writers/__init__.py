"""Simple writers for the binary formats, used to build the files.

They exist so that the bytes are the same on every computer. Compression libraries differ between
systems, so nothing here uses one to compress, and nothing uses the clock,
the locale or random numbers.
"""

ERROR_PAGE = (
    b"<!DOCTYPE html>\n<html><head><title>502 Bad Gateway</title></head>\n"
    b"<body><h1>502 Bad Gateway</h1></body></html>\n"
)
