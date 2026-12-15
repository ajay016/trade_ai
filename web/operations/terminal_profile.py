"""MT5's separate roaming data for one verified, private Windows installation."""
import hashlib
import os
from pathlib import Path
import stat


def profile_path(appdata, installation):
    # MT5 uses this ID even for /portable LiveUpdate downloads. It is a
    # locator only, never proof of ownership or a source of deletion paths.
    key = str(installation).upper().encode('utf-16-le')
    name = hashlib.md5(key, usedforsecurity=False).hexdigest().upper()
    return Path(appdata) / 'MetaQuotes' / 'Terminal' / name


def _check_entry(info, *, directory):
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    if (getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not expected_type(info.st_mode)):
        raise ValueError('Unsafe MT5 profile entry')


def _verify_origin(profile, installation):
    marker = profile / 'origin.txt'
    try:
        info = marker.lstat()
    except FileNotFoundError:
        # An interrupted final rmdir can leave an empty directory.
        if not any(profile.iterdir()):
            return None
        raise ValueError('Missing MT5 profile origin') from None
    _check_entry(info, directory=False)
    if info.st_nlink != 1 or info.st_size > 4096:
        raise ValueError('Invalid MT5 profile origin')
    with marker.open('rb') as stream:
        raw = stream.read(4097)
    if len(raw) != info.st_size or not raw.startswith(b'\xff\xfe'):
        raise ValueError('Invalid MT5 profile origin')
    origin = raw.decode('utf-16').rstrip('\0')
    if os.path.normcase(origin) != os.path.normcase(installation):
        raise ValueError('MT5 profile belongs to another installation')
    return marker


def _contents(folder, marker):
    # Preflight the tree before deleting anything. Never descend through
    # junctions or other reparse points into a peer or shared installation.
    with os.scandir(folder) as entries:
        for entry in entries:
            path = folder / entry.name
            if path == marker:
                continue
            info = entry.stat(follow_symlinks=False)
            directory = stat.S_ISDIR(info.st_mode)
            _check_entry(info, directory=directory)
            if directory:
                yield from _contents(path, marker)
            yield path, directory


def remove_private_profile(installation):
    """Called only after the host has fenced and stopped this private terminal."""
    appdata = os.environ.get('APPDATA')
    if not appdata:
        if os.name == 'nt':
            raise OSError('Worker roaming data location unavailable')
        return
    profile = profile_path(appdata, installation)
    if (not installation.is_absolute() or '..' in installation.parts
            or not profile.is_absolute() or '..' in profile.parts or str(profile).startswith(('\\\\', '//'))
            or installation.is_relative_to(profile) or profile.is_relative_to(installation)):
        raise ValueError('Invalid MT5 profile location')
    try:
        for folder in (*reversed(profile.parents), profile):
            _check_entry(folder.lstat(), directory=True)
    except FileNotFoundError:
        return

    marker = _verify_origin(profile, installation)
    if marker is not None:
        contents = list(_contents(profile, marker))
        # Keep origin.txt until every other file is gone. A locked download
        # can then be retried even after the private executable has gone.
        for path, directory in contents:
            if directory:
                path.rmdir()
            else:
                path.unlink()
        marker.unlink()
    profile.rmdir()
