"""Portable account journals for an enrolled Windows worker handover."""
import hashlib
import io
import json
from pathlib import PureWindowsPath
from pathlib import Path
import os
import re
from tempfile import TemporaryDirectory
from uuid import UUID
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

CHUNK = 32768
MAX_BYTES = 64 * 1024 * 1024
FILES = frozenset(('binding.json','engine.json','native.json','messages.jsonl','recorder.json',
    'controller.json','proof.json','owner_close_all.json','close_runtime.json','engine.stop',
    'worker.stop','no-orders.acceptance','concurrency_approval.json','group_capacity_approval.json',
    'concurrency_migration.json','native.external-test.json','native.groups.json','native.groups.equity.json',
    'native.groups.concurrent.json','native.movements.json','native.management.json','native.provisional.json'))
DIAGNOSTICS = {'logs','recovery.json','runtime.json','native.snapshot-check.json'}


def checked(path):
    path = Path(path)
    if not path.is_absolute() or '..' in path.parts or any(
            p.is_symlink() or p.is_junction() for p in (path,*path.parents)):
        raise ValueError('TRANSFER_PATH_INVALID')
    return path


def portable(name):
    return name in FILES or re.fullmatch(r'native\.workflow-[0-9a-f]{16}\.json',name) is not None


def validate_binding(files, account, fingerprint, settings_digest):
    if not {'binding.json','native.json'} <= files.keys():
        raise ValueError('TRANSFER_LEDGER_MISSING')
    binding = json.loads(files['binding.json'])
    if (binding.get('version'),binding.get('account_id'),binding.get('identity_fingerprint'),
            binding.get('settings_digest')) != (1,str(UUID(str(account))),fingerprint,settings_digest):
        raise ValueError('TRANSFER_BINDING_MISMATCH')


def archive_workspace(workspace,account,fingerprint,settings_digest):
    # The caller holds the account session lock throughout the snapshot.
    folder = checked(Path(workspace)/str(UUID(str(account))))
    contents = {}
    total = 0
    for path in sorted(folder.iterdir()):
        checked(path)
        if path.name in DIAGNOSTICS or path.name.endswith('.lock') or re.fullmatch(r'\.transfer-[0-9a-f-]{36}',path.name):
            continue
        if not portable(path.name) or not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError('TRANSFER_UNKNOWN_WORKSPACE_FILE')
        total += path.stat().st_size
        if total > MAX_BYTES or len(contents) >= 256:
            raise ValueError('TRANSFER_WORKSPACE_TOO_LARGE')
        contents[path.name] = path.read_bytes()
    validate_binding(contents,account,fingerprint,settings_digest)
    data = io.BytesIO()
    with ZipFile(data,'w') as archive:
        for name,raw in contents.items():
            archive.writestr(ZipInfo(name),raw,compress_type=ZIP_DEFLATED)
    if data.tell() > MAX_BYTES:
        raise ValueError('TRANSFER_WORKSPACE_TOO_LARGE')
    return data.getvalue()


def install_workspace(workspace,account,move,digest,raw,fingerprint,settings_digest,*,relocated_paths=None):
    root = checked(workspace)
    folder = checked(root/str(UUID(str(account))))
    marker = checked(folder/('.transfer-'+str(UUID(str(move)))))
    if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError('TRANSFER_ARCHIVE_DAMAGED')
    if folder.exists():
        if marker.is_file() and marker.read_text(encoding='ascii')==digest:
            return folder
        raise ValueError('TRANSFER_DESTINATION_WORKSPACE_EXISTS')
    contents = {}
    with ZipFile(io.BytesIO(raw)) as archive:
        entries=archive.infolist()
        if len(entries)>256 or sum(item.file_size for item in entries)>MAX_BYTES:
            raise ValueError('TRANSFER_WORKSPACE_TOO_LARGE')
        for item in entries:
            if not portable(item.filename) or item.filename in contents:
                raise ValueError('TRANSFER_UNKNOWN_WORKSPACE_FILE')
            contents[item.filename]=archive.read(item)
    validate_binding(contents,account,fingerprint,settings_digest)
    if relocated_paths:
        old, target = relocated_paths
        manifest = json.loads(contents['binding.json'])
        if PureWindowsPath(manifest['terminal_path'])!=PureWindowsPath(old):
            raise ValueError('TRANSFER_BINDING_MISMATCH')
        manifest['terminal_path']=str(checked(target).resolve())
        contents['binding.json']=json.dumps(manifest).encode()
    root.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=root) as scratch:
        stage = Path(scratch)/'account'
        stage.mkdir()
        for name,content in contents.items():
            with (stage/name).open('xb') as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
        (stage/marker.name).write_text(digest,encoding='ascii')
        stage.rename(folder)
    return folder
