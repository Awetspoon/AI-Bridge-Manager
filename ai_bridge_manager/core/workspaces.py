"""Shared bounded local-file operations for the manager's development adapters."""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import uuid

from .paths import DATA_DIR, source_roots

ROOT = DATA_DIR / "workspaces" / "development"
SOURCE_ROOTS = [*source_roots(), ROOT]

def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def no_links(path: Path) -> Path:
    p = path.absolute()
    for part in [p, *p.parents]:
        if part.exists() and (part.is_symlink() or part.is_junction()):
            raise ValueError('Linked paths are not accepted: ' + str(part))
    return p.resolve()

def beneath(path: Path, root: Path) -> Path:
    p, r = no_links(path), no_links(root)
    if not p.is_relative_to(r):
        raise ValueError('Path escapes the selected workspace')
    return p

def source_path(value: str, suffixes: set[str] | None = None) -> Path:
    p = no_links(Path(value))
    if not any(p.is_relative_to(no_links(r)) for r in SOURCE_ROOTS):
        raise ValueError('Source must be inside a source_roots folder in your local settings')
    if not p.exists():
        raise ValueError('Source does not exist')
    if suffixes and p.suffix.lower() not in suffixes:
        raise ValueError('Unsupported input file type')
    return p

def atomic_json(path: Path, value: dict) -> None:
    beneath(path, ROOT)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    os.replace(tmp, path)

def create_workspace(kind: str, name: str) -> tuple[str, Path]:
    if not isinstance(name, str) or not 1 <= len(name) <= 80:
        raise ValueError('Workspace name must contain 1-80 characters')
    ident = uuid.uuid4().hex[:12]
    folder = beneath(ROOT / kind / ident, ROOT)
    folder.mkdir(parents=True)
    atomic_json(folder / 'workspace.json', {'schema': 1, 'id': ident, 'kind': kind, 'name': name})
    return ident, folder

def workspace(kind: str, ident: str) -> Path:
    if not re.fullmatch('[a-f0-9]{12}', ident):
        raise ValueError('Invalid workspace ID')
    folder = beneath(ROOT / kind / ident, ROOT)
    manifest = json.loads((folder / 'workspace.json').read_text(encoding='utf-8'))
    if manifest.get('kind') != kind or manifest.get('id') != ident:
        raise ValueError('Workspace manifest mismatch')
    return folder

def list_workspaces(kind: str) -> dict:
    records = []
    for p in (ROOT / kind).glob('*/workspace.json'):
        try:
            f = workspace(kind, p.parent.name)
            records.append({**json.loads(p.read_text(encoding='utf-8')), 'path': str(f)})
        except (OSError, ValueError):
            continue
    return {'count': len(records), 'workspaces': records[:100]}

@contextmanager
def locked(folder: Path):
    marker = folder / '.operation.lock'
    fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.close(fd)
        yield
    finally:
        marker.unlink(missing_ok=True)

def run(command: list[str | Path], cwd: Path | None = None, timeout: int = 120, stdin: str | None = None, env: dict | None = None) -> dict:
    completed = subprocess.run([str(x) for x in command], cwd=cwd, input=stdin, capture_output=True,
                               text=True, encoding='utf-8', errors='replace', timeout=timeout, env=env,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    return {'ok': completed.returncode == 0, 'exit_code': completed.returncode,
            'stdout': completed.stdout[-24000:], 'stderr': completed.stderr[-5000:]}

def copy_project(source: Path, destination: Path, max_bytes: int = 600_000_000, include_top: set[str] | None = None) -> dict:
    """Copy a source project, without build/cache folders or player-save files."""
    files = []
    total = 0
    ignored = {'.git', 'node_modules', '.venv', '__pycache__', 'build', 'out', 'dist', 'save', 'saves'}
    source = no_links(source)
    destination = beneath(destination, ROOT)
    for base, dirs, names in os.walk(source, followlinks=False):
        dirs[:] = [d for d in dirs if d not in ignored]
        if include_top is not None and Path(base) == source:
            dirs[:] = [d for d in dirs if d in include_top]
        for d in dirs:
            entry = Path(base) / d
            info = entry.stat(follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                raise ValueError('Project contains a linked directory')
        for name in names:
            p = Path(base) / name
            if p.suffix.lower() in {'.sav', '.srm', '.ss0', '.ss1', '.ss2', '.state', '.gba', '.gbc', '.gb', '.exe', '.dll', '.zip', '.7z'}:
                continue
            info = p.stat(follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                raise ValueError('Project contains a linked file')
            total += info.st_size
            if total > max_bytes or len(files) > 50000:
                raise ValueError('Project copy exceeds the bounded copy budget')
            files.append((p, p.relative_to(source)))
    destination.mkdir()
    if include_top is not None and os.name == 'nt':
        # Native multithreaded copying avoids tens of thousands of individual
        # Python metadata round trips for decomp graphics/map trees.
        for top in sorted(include_top):
            if not (source / top).is_dir():
                continue
            cmd = ['robocopy', str(source / top), str(destination / top), '/E', '/MT:8', '/R:0', '/W:0', '/XJ', '/SL', '/NFL', '/NDL', '/NJH', '/NJS', '/NP',
                   '/XD', *sorted(ignored), '/XF', '*.sav', '*.srm', '*.ss?', '*.state', '*.exe', '*.dll', '*.zip', '*.7z']
            copied = run(cmd, timeout=240)
            if copied['exit_code'] >= 8:
                raise ValueError('Native project copy failed: ' + copied['stdout'][-1000:])
        for src, rel in files:
            if len(rel.parts) == 1:
                shutil.copyfile(src, destination / rel, follow_symlinks=False)
        for src, rel in files:
            if not (destination / rel).is_file():
                # Windows wildcard/short-name matching can exclude legitimate
                # native assets. Complete only the exact prevalidated file list.
                dst = destination / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst, follow_symlinks=False)
        return {'files': len(files), 'bytes': total, 'source': str(source)}
    created_dirs = {destination}
    for src, rel in files:
        dst = destination / rel
        if dst.parent not in created_dirs:
            dst.parent.mkdir(parents=True, exist_ok=True)
            no_links(dst.parent)
            created_dirs.add(dst.parent)
        if dst.exists() or dst.is_symlink():
            raise ValueError('Refusing to overwrite a project copy file')
        shutil.copyfile(src, dst, follow_symlinks=False)
    return {'files': len(files), 'bytes': total, 'source': str(source)}
