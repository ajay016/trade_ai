"""Content-free incident history, independent of replace-based status snapshots."""
import json
import os
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path


def log_directory(path):
    for parent in Path(path).resolve().parents:
        if parent.name == 'p2' and parent.parent.name == 'data':
            return parent / 'logs'
    return Path(path).parent / 'logs'


def failure_diagnostics(error):
    locations = []
    for frame in traceback.extract_tb(error.__traceback__):
        parts = Path(frame.filename).parts
        if 'trading_app' in parts:
            index = len(parts)-1-list(reversed(parts)).index('trading_app')
            locations.append('/'.join(parts[index:]) + ':' + str(frame.lineno))
    result = {'error_type': type(error).__name__, 'code_locations': locations[-8:],
              'os_error_number': getattr(error, 'errno', None),
              'windows_error_number': getattr(error, 'winerror', None)}
    # Only paths attached by our file writer are eligible; never RPC filenames,
    # exception text, stack locals, session paths, message bodies or account IDs.
    path = getattr(error, 'p2_path', None)
    if path:
        absolute = Path(path).resolve()
        for parent in absolute.parents:
            if parent.name == 'p2' and parent.parent.name == 'data':
                result['affected_file'] = 'data/p2/' + absolute.relative_to(parent).as_posix()
                break
    operation = getattr(error, 'p2_operation', None)
    if operation:
        result['operation'] = operation
    from trading_app.p2.telegram_gateway.recorder_source import RetryableSourceError
    if isinstance(error, RetryableSourceError) and error.code in (
        'DISCONNECTED', 'RATE_LIMITED', 'SERVER_UNAVAILABLE'
    ):
        result['source_error_code'] = error.code
        result['retry_after_seconds'] = error.retry_after
    cause = error.__cause__ or error.__context__
    if cause is not None:
        result['cause_type'] = type(cause).__name__
        result['cause_os_error_number'] = getattr(cause, 'errno', None)
        result['cause_windows_error_number'] = getattr(cause, 'winerror', None)
    return result


def record_error(directory, operation, error):
    record = {'at': datetime.now(UTC).isoformat(), 'operation': operation,
              **failure_diagnostics(error)}
    line = json.dumps(record, ensure_ascii=True) + '\n'
    try:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        # One file per process avoids parent/worker rotation and append races.
        path = directory / f'errors-{os.getpid()}.jsonl'
        if path.exists() and path.stat().st_size > 2_000_000:
            os.replace(path, path.with_suffix('.previous.jsonl'))
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
            stream.flush()
            os.fsync(stream.fileno())
        return True
    except OSError:
        # Disk failure must not erase the original exception. Redirected stderr
        # is a second independent sink; all emitted fields are content-free.
        print('P2_ERROR_LOG_WRITE_FAILED ' + line, file=sys.stderr, flush=True)
        return False
