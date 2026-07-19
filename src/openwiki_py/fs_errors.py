import errno

def is_file_not_found_error(error: Exception) -> bool:
    return isinstance(error, FileNotFoundError) or (
        isinstance(error, OSError) and error.errno == errno.ENOENT
    )

def is_expected_snapshot_race_error(error: Exception) -> bool:
    if not isinstance(error, OSError):
        return False
    return error.errno in (errno.EISDIR, errno.ENOENT, errno.ENOTDIR)
