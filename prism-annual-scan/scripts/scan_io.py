"""Strict local JSON I/O shared by the scanner and the offline renderer."""
import json
import math
import os
from pathlib import Path
import tempfile


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('JSON 对象存在重复键。')
    return obj


def _finite(token):
    number = float(token)
    if not math.isfinite(number):
        raise ValueError('JSON 中不能使用非有限数值。')
    return number


_decoder = json.JSONDecoder(object_pairs_hook=_unique, parse_constant=_finite, parse_float=_finite)


def parse_json(text):
    try:
        return _decoder.decode(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f'JSON 格式错误，行 {exc.lineno}，列 {exc.colno}。') from None
    except RecursionError:
        raise ValueError('JSON 嵌套过深。') from None


def read_json(path):
    return parse_json(Path(path).read_text(encoding='utf-8-sig'))


def reject_aliases(inputs, outputs):
    """Keep inputs intact, even when different names share one inode."""
    used = {Path(item).resolve() for item in inputs if item is not None}
    for item in outputs:
        if item is None:
            continue
        path = Path(item)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('输出位置必须是普通文件，不能是符号链接或目录。')
        resolved = path.resolve()
        if resolved in used or (path.exists() and any(
                src.exists() and path.samefile(src) for src in used)):
            raise ValueError('请为各项输出指定独立路径，不能覆盖输入文件或其他输出。')
        if any(src in resolved.parents or resolved in src.parents for src in used):
            raise ValueError('文件路径不能同时用作目录。')
        used.add(resolved)


def write_json(path, obj, *, compact=False):
    """Publish only a complete private file. Leave the previous version intact on error."""
    path = Path(path)
    reject_aliases([], [path])
    missing = []
    for directory in path.parents:
        if directory.exists():
            break
        missing.append(directory)
    for directory in reversed(missing):
        directory.mkdir(mode=0o700, exist_ok=True)
    fd, staged = tempfile.mkstemp(dir=path.parent, prefix='.prism-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(obj, stream, ensure_ascii=False, allow_nan=False, indent=None if compact else 2,
                      separators=(',', ':') if compact else None)
            stream.write('\n')
        os.replace(staged, path)
    finally:
        Path(staged).unlink(missing_ok=True)
