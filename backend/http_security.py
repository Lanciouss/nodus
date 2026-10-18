"""Confined static reads and response protections for the Linux controller."""
import os
from pathlib import Path
import stat


SECURITY_HEADERS = (
    ("Content-Security-Policy", "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; frame-src 'none'; form-action 'self'"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()"),
)


def open_web_file(root: Path, relative: str):
    parts = Path(relative).parts
    if not parts or Path(relative).is_absolute() or ".." in parts or "\0" in relative:
        raise FileNotFoundError("Invalid static path")
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    leaf = None
    try:
        for part in parts[:-1]:
            following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
            os.close(directory)
            directory = following
        name = parts[-1]
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
        try:
            leaf = os.open(name, flags, dir_fd=directory)
        except FileNotFoundError:
            if Path(name).suffix:
                raise
            name += ".html"
            leaf = os.open(name, flags, dir_fd=directory)
        if stat.S_ISDIR(os.fstat(leaf).st_mode):
            following = os.open("index.html", flags, dir_fd=leaf)
            os.close(leaf)
            leaf = following
            name = "index.html"
        if not stat.S_ISREG(os.fstat(leaf).st_mode):
            raise FileNotFoundError("Static content must be a regular file")
        handle = os.fdopen(leaf, "rb")
        leaf = None
        return handle, name
    finally:
        if leaf is not None:
            os.close(leaf)
        os.close(directory)
