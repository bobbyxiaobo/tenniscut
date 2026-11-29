#!/usr/bin/env python3
"""Choose local tennis videos or a folder. Inspect only the chosen sources."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time

VIDEO_SUFFIXES = {'.mp4', '.mov', '.m4v', '.mkv', '.avi', '.webm', '.mts', '.m2ts', '.mpg', '.mpeg'}
LIST_BUDGET = 3.0

MAC_PANEL = """ObjC.import('AppKit');
function run(argv) {
    const kind = argv[0];
    const app = $.NSApplication.sharedApplication;
    app.setActivationPolicy($.NSApplicationActivationPolicyAccessory);
    app.activateIgnoringOtherApps(true);
    const panel = $.NSOpenPanel.openPanel;
    panel.canChooseFiles = kind !== 'folder';
    panel.canChooseDirectories = kind !== 'files';
    panel.allowsMultipleSelection = kind !== 'folder';
    panel.canCreateDirectories = false;
    if (kind !== 'folder') panel.allowedFileTypes = $(argv[1].split(','));
    panel.message = kind === 'source' ? '选择一个或多个网球视频，或选择一个文件夹' :
                    kind === 'files' ? '选择网球视频（可多选）' : '选择网球视频所在的文件夹';
    if (argv[2]) panel.directoryURL = $.NSURL.fileURLWithPath(argv[2]);
    if (panel.runModal !== $.NSModalResponseOK) return '[]';
    const urls = panel.URLs;
    const paths = [];
    for (let i = 0; i < urls.count; i++) paths.push(ObjC.unwrap(urls.objectAtIndex(i).path));
    return JSON.stringify(paths);
}"""

WINDOWS_SCRIPT = """$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Windows.Forms
$initial = $env:TENNISCUT_PICKER_INITIAL_DIR
if ($env:TENNISCUT_PICKER_KIND -eq 'files') {
    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Multiselect = $true
    $dialog.Filter = 'Videos|' + $env:TENNISCUT_PICKER_EXTENSIONS
    if ($initial) { $dialog.InitialDirectory = $initial }
} else {
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = 'Select the folder containing your tennis videos'
    $dialog.ShowNewFolderButton = $false
    if ($initial) { $dialog.SelectedPath = $initial }
}
try {
    if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
        if ($env:TENNISCUT_PICKER_KIND -eq 'files') {
            [Console]::Write((ConvertTo-Json -Compress -InputObject @($dialog.FileNames)))
        } else { [Console]::Write($dialog.SelectedPath) }
    }
} finally { $dialog.Dispose() }"""


class SelectionError(Exception):
    pass


def available_backends():
    system = platform.system()
    backends = []
    if system == 'Darwin' and shutil.which('osascript'):
        backends.append('macos')
    elif system == 'Windows' and any(shutil.which(x) for x in ['powershell.exe', 'powershell', 'pwsh']):
        backends.append('windows')
    elif system == 'Linux' and (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')) and shutil.which('zenity'):
        backends.append('zenity')
    if importlib.util.find_spec('tkinter') and (system in ('Darwin', 'Windows') or os.environ.get('DISPLAY')):
        backends.append('tk')
    return backends


def date_added(path):
    if sys.platform != 'darwin':
        return None
    # Darwin's getattrlist returns Finder's date added to the current directory,
    # even on an unindexed volume. Test the returned attribute bitmap first.
    import ctypes
    import struct
    added, returned = 0x10000000, 0x80000000
    attrs = struct.pack('=HH5I', 5, 0, returned | added, 0, 0, 0, 0)
    data = ctypes.create_string_buffer(40)
    if ctypes.CDLL(None).getattrlist(os.fsencode(path), attrs, data, len(data), 0):
        return None
    length, common, *other, seconds, nanos = struct.unpack('=6I2q', data.raw)
    if length == len(data) and common & added and seconds > 0:
        return seconds + nanos / 1e9
    return None


def file_entry(path):
    stat = path.stat()
    created = getattr(stat, 'st_birthtime', None)
    if created is None and os.name == 'nt':
        created = stat.st_ctime  # Creation time on pre-3.12 Windows Python.
    return {'name': path.name, 'path': str(path.resolve()), 'size_bytes': stat.st_size,
            'modified_epoch': stat.st_mtime, 'added_epoch': date_added(path),
            'created_epoch': created, 'duration_seconds': None}


def read_duration(path, ffprobe, mdls, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0 or not (ffprobe or mdls):
        return None, False
    if ffprobe:
        args = [ffprobe, '-v', 'error', '-protocol_whitelist', 'file', '-probesize', '131072',
                '-analyzeduration', '100000', '-show_entries', 'format=duration',
                '-of', 'default=nw=1:nk=1', '-i', path]
    else:
        args = [mdls, '-raw', '-name', 'kMDItemDurationSeconds', path]
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=min(1.5, remaining))
        if result.returncode == 0:
            seconds = float(result.stdout.strip())
            if math.isfinite(seconds) and seconds > 0:
                return seconds, bool(ffprobe)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return None, bool(ffprobe)


def choice_label(entry):
    size = entry['size_bytes']
    size_label = f'{size / 1e9:.2f} GB' if size >= 1e9 else f'{size / 1e6:.1f} MB'
    date = entry['added_epoch']
    if date:
        date_label = '添加 ' + datetime.fromtimestamp(date).strftime('%Y-%m-%d %H:%M')
    elif entry['created_epoch']:
        date_label = '添加时间未知（创建 ' + datetime.fromtimestamp(entry['created_epoch']).strftime('%Y-%m-%d %H:%M') + '）'
    else:
        date_label = '添加时间未知'
    duration = entry['duration_seconds']
    duration_label = '时长未知'
    if duration is not None:
        minutes, seconds = divmod(int(duration + 0.5), 60)
        duration_label = '时长 ' + (f'{minutes // 60}:{minutes % 60:02}:{seconds:02}' if minutes >= 60 else f'{minutes:02}:{seconds:02}')
    return ' · '.join([entry['name'], size_label, date_label, duration_label])


def add_choice_labels(entries, deadline):
    ffprobe = shutil.which('ffprobe')
    mdls = shutil.which('mdls') if sys.platform == 'darwin' else None
    def probe(entry):
        return read_duration(entry['path'], ffprobe, mdls, deadline)
    media_read = False
    with ThreadPoolExecutor(max_workers=min(4, len(entries))) as workers:
        for entry, (seconds, attempted_read) in zip(entries, workers.map(probe, entries)):
            entry['duration_seconds'] = seconds
            entry['choice_label'] = choice_label(entry)
            media_read |= attempted_read
    return media_read


def inspect_selection(paths, exclude=(), include_folders=False, scope=None):
    started = time.monotonic()
    roots = [Path(p).expanduser().resolve() for p in paths]
    if scope is not None:
        scope = Path(scope).expanduser().resolve()
        if any(not p.is_relative_to(scope) for p in roots):
            raise SelectionError('所选位置不在当前项目中。')
    directory = roots[0] if len(roots) == 1 and roots[0].is_dir() else None
    folders = []
    if directory is not None:
        excluded = {Path(p).expanduser().resolve() for p in exclude}
        try:
            videos = []
            for item in directory.iterdir():
                if item.name.startswith('.'):
                    continue
                if scope is not None and item.is_symlink() and not item.resolve().is_relative_to(scope):
                    continue
                if item.suffix.lower() in VIDEO_SUFFIXES and item.is_file() and item.resolve() not in excluded:
                    videos.append(item)
                elif include_folders and item.is_dir():
                    folders.append({'label': item.name, 'path': str(item)})
            videos.sort(key=lambda item: item.name.casefold())
            folders.sort(key=lambda item: (not tennis_name(item['label']), item['label'].casefold()))
        except OSError as e:
            raise SelectionError('Cannot read this folder: ' + str(e)) from e
        next_step = 'select_source_files' if videos else ('select_subfolder' if folders else 'choose_another_folder')
    else:
        if any(p.is_dir() for p in roots):
            raise SelectionError('请选择一个文件夹，或只选视频文件（可多选）。')
        for p in roots:
            if not p.is_file() or p.suffix.lower() not in VIDEO_SUFFIXES:
                raise SelectionError('Video not found or unsupported: ' + str(p))
        videos = list(dict.fromkeys(roots))
        next_step = 'collect_editing_settings'
    entries = [file_entry(p) for p in videos]
    media_read = add_choice_labels(entries, started + LIST_BUDGET) if directory and entries else False
    parents = {p.parent for p in videos}
    parent = directory or (parents.pop() if len(parents) == 1 else None)
    return {'status': 'selected', 'directory': str(parent) if parent else None, 'videos': entries,
            'files_selected': directory is None, 'folders': folders, 'recursive': False, 'host_permissions_changed': False,
            'media_uploaded': False, 'media_content_read': media_read, 'next_step': next_step,
            'elapsed_seconds': round(time.monotonic() - started, 6)}


def inspect_path(path, exclude=()):
    return inspect_selection([path], exclude)


def choose(backend='auto', initial=None, kind='folder'):
    available = available_backends()
    backend = available[0] if backend == 'auto' and available else backend
    if backend not in available:
        raise SelectionError('No requested GUI picker available. Provide accessible file or folder paths.')
    if kind == 'source' and backend != 'macos':
        raise SelectionError('此选择器分别提供选视频和选文件夹，请使用 files 或 folder。')
    initial_path = Path(initial).expanduser().resolve() if initial else None
    if initial_path and not initial_path.is_dir():
        raise SelectionError('Initial folder does not exist')
    extensions = sorted(VIDEO_SUFFIXES)
    if backend == 'tk':
        import tkinter
        from tkinter import filedialog
        try:
            window = tkinter.Tk()
            window.withdraw()
            try:
                opts = {'parent': window, 'initialdir': str(initial_path) if initial_path else None}
                if kind == 'files':
                    paths = filedialog.askopenfilenames(title='选择网球视频', filetypes=[
                        ('Videos', tuple('*' + s for ext in extensions for s in (ext, ext.upper()))),
                        ('All files', '*')], **opts)
                else:
                    folder = filedialog.askdirectory(title='选择网球视频所在的文件夹', mustexist=True, **opts)
                    paths = [folder] if folder else []
            finally:
                window.destroy()
        except (tkinter.TclError, OSError) as e:
            raise SelectionError('Cannot show local picker: ' + str(e)) from e
    else:
        environment = dict(os.environ)
        if backend == 'macos':
            command = [shutil.which('osascript'), '-l', 'JavaScript', '-e', MAC_PANEL,
                       kind, ','.join(s[1:] for s in extensions), str(initial_path or '')]
        elif backend == 'windows':
            shell = next(shutil.which(x) for x in ['powershell.exe', 'powershell', 'pwsh'] if shutil.which(x))
            command = [shell, '-NoProfile', '-STA', '-Command', WINDOWS_SCRIPT]
            environment.update(TENNISCUT_PICKER_KIND=kind, TENNISCUT_PICKER_INITIAL_DIR=str(initial_path or ''),
                               TENNISCUT_PICKER_EXTENSIONS=';'.join('*'+s for s in extensions))
        else:
            command = [shutil.which('zenity'), '--file-selection']
            if kind == 'folder':
                command += ['--directory', '--title=选择网球视频所在的文件夹']
            else:
                command += ['--title=选择网球视频']
            if initial_path:
                command += ['--filename', str(initial_path) + os.sep]
        result = subprocess.run(command, env=environment, capture_output=True, text=True, encoding='utf-8')
        output = result.stdout.removesuffix('\n').removesuffix('\r') if backend == 'zenity' else result.stdout
        if backend == 'zenity' and result.returncode == 1 and not result.stderr.strip():
            paths = []
        elif result.returncode or (backend == 'macos' and (not output.strip() or
                (output.strip() == '[]' and 'connection invalid' in result.stderr.lower()))):
            raise SelectionError('Picker failed: ' + result.stderr.strip())
        elif backend == 'macos' or (backend == 'windows' and kind == 'files'):
            paths = json.loads(output) if output.strip() else []
        else:
            paths = [output] if output else []
    if not paths:
        return {'status': 'cancelled', 'directory': None, 'videos': [],
                'host_permissions_changed': False, 'media_uploaded': False}
    return inspect_selection(paths, include_folders=True)


def recent_file():
    from session import preferences_path
    return preferences_path().with_name('last-source-folder.json')


def read_recent():
    try:
        value = json.loads(recent_file().read_text(encoding='utf-8'))
        if isinstance(value, str) and Path(value).is_absolute() and Path(value).is_dir():
            return Path(value)
    except (ValueError, OSError):
        pass
    return None


def remember_selection(result):
    folder = result.get('directory')
    if not folder or result.get('status') != 'selected':
        return
    tmp = None
    try:
        path = recent_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            json.dump(folder, f, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        pass  # A read-only profile still allows selection in this chat.
    finally:
        if tmp is not None and tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def location_menu(recent=None, workspace=None):
    if workspace:
        choices = [(workspace, '当前项目')]
    else:
        home = Path.home()
        choices = [(recent, f'上次的文件夹（{Path(recent).name}）' if recent else ''),
                   (home/'Downloads', '下载'), (home/'Desktop', '桌面'),
                   (home/'Movies', '影片'), (home/'Videos', '视频'),
                   (home/'Documents', '文稿'), (home, '个人文件夹')]
    locations = []
    seen = set()
    for folder, label in choices:
        if not folder:
            continue
        folder = Path(folder).expanduser()
        try:
            if not folder.is_dir():
                continue
            path = str(folder.resolve())
        except (OSError, RuntimeError):
            continue
        if path not in seen:
            locations.append({'label': label, 'path': path})
            seen.add(path)
    return {'status': 'needs_location', 'next_step': 'select_location', 'locations': locations}


def tennis_name(name):
    return 'tennis' in name.casefold() or '网球' in name or '網球' in name


def generated_name(name):
    return any(word in name.casefold() for word in ('export', 'highlight', '成片', '导出', '精华', '精華'))


def likely_folders(locations):
    """Read directory names in Downloads or the mounted project; never enumerate their videos here."""
    deadline = time.monotonic() + 0.20
    results = []
    for location in locations:
        if location['label'] not in ('下载', '当前项目'):
            continue
        try:
            with os.scandir(location['path']) as children:
                for index, child in enumerate(children):
                    if index >= 1500 or time.monotonic() >= deadline:
                        break
                    if (child.name.startswith('.') or not tennis_name(child.name) or generated_name(child.name)
                            or child.is_symlink() or not child.is_dir(follow_symlinks=False)):
                        continue
                    results.append((child.stat(follow_symlinks=False).st_mtime, child.name, child.path))
        except OSError:
            continue
    return [{'label': name, 'path': path} for _, name, path in sorted(results, reverse=True)[:4]]


def attach_folder_question(result, suggest=False):
    step = result.get('next_step')
    if step not in ('select_location', 'select_subfolder', 'choose_another_folder'):
        return
    places = result.get('locations', [])
    choices = result.get('folders') or places
    if suggest and places:
        recent = [p for p in places if p['label'].startswith('上次的文件夹')]
        candidates = recent + likely_folders(places)
        if candidates:
            choices = candidates
    unique = {}
    for item in choices:
        if item['path'] not in unique:
            unique[item['path']] = item
    visible = list(unique.values())[:5]
    if not visible:
        return
    labels = [item['label'] for item in visible]
    if len(unique) > len(visible) or any(p['path'] not in unique for p in places):
        labels.append('其他位置')
    result['folder_choices'] = visible
    result['folder_question'] = {'title': '请选择网球素材所在的文件夹', 'options': labels}


def find_videos(roots, query='', exclude=(), tennis_only=False):
    """Search one level down. On automatic discovery, limit matches to tennis-named items."""
    started = time.monotonic()
    deadline = started + LIST_BUDGET
    roots = list(dict.fromkeys(Path(p).expanduser().resolve() for p in roots))
    excluded = {Path(p).expanduser().resolve() for p in exclude}
    queue = [(folder, 0) for folder in roots]
    visited, matches = set(), {}
    key = ''.join(ch for ch in query.casefold() if ch.isalnum())
    inspected, unreadable = 0, 0
    limited = False
    for folder, depth in queue:
        if folder in visited:
            continue
        visited.add(folder)
        try:
            with os.scandir(folder) as children:
                for child in children:
                    if inspected >= 3000 or time.monotonic() >= deadline:
                        limited = True
                        break
                    inspected += 1
                    if child.name.startswith('.') or child.is_symlink() or (tennis_only and generated_name(child.name)):
                        continue
                    path = Path(child.path)
                    if depth == 0 and child.is_dir(follow_symlinks=False):
                        if not tennis_only or tennis_name(child.name):
                            queue.append((path, 1))
                    elif (path.suffix.lower() in VIDEO_SUFFIXES and path not in excluded
                          and (not tennis_only or depth == 1 or tennis_name(child.name))
                          and key in ''.join(ch for ch in child.name.casefold() if ch.isalnum())
                          and child.is_file(follow_symlinks=False)):
                        try:
                            matches[path] = file_entry(path)
                        except OSError:
                            unreadable += 1
        except OSError:
            unreadable += 1
        if limited:
            break
    ordered = sorted(matches.values(), key=lambda v: (-v['modified_epoch'], v['path']))
    entries = ordered[:12]
    media_read = add_choice_labels(entries, deadline) if entries else False
    return {'status': 'suggested', 'next_step': 'select_source_files' if entries else 'select_location',
            'videos': entries, 'files_selected': False, 'searched_roots': [str(root) for root in roots],
            'search_limited': limited, 'additional_matches': len(ordered) - len(entries),
            'unreadable_count': unreadable, 'media_content_read': media_read, 'media_uploaded': False}


def start_source(chat_only=False, initial=None, workspace=None):
    # Scoped mounts may belong to a remote host. Offer that folder without opening its desktop.
    if workspace:
        return location_menu(workspace=workspace)
    recent = Path(initial).expanduser() if initial else read_recent()
    if not chat_only:
        # Do not start macOS Tk when the native bridge is unavailable: it can abort the process.
        backends = [b for b in available_backends() if b != 'tk' or platform.system() != 'Darwin']
        if backends:
            return pick_or_suggest(backends[0], recent, 'folder')
    return location_menu(recent)


def pick_or_suggest(backend, initial, kind):
    try:
        selected = choose(backend, initial, kind)
    except (SelectionError, OSError, ValueError) as error:
        result = location_menu(initial or read_recent())
        result['picker_error'] = str(error)
        return result
    remember_selection(selected)
    return selected


def chat_prompt(result):
    if result.get('files_selected') or result['status'] == 'cancelled':
        return None
    question = result.get('folder_question')
    if question:
        items = [f"{i}. {label}" for i, label in enumerate(question['options'], 1)]
        return '\n'.join([question['title'], *items, '回复编号即可。'])
    videos = result.get('videos', [])
    folders = result.get('folders', [])
    if videos:
        directory = result.get('directory')
        lines = [f'「{Path(directory).name}」里想剪哪段？' if directory else '想剪哪段？']
        for index, entry in enumerate(videos[:4], 1):
            label = entry['choice_label']
            if sum(v['name'] == entry['name'] for v in videos) > 1:
                label += ' · ' + Path(entry['path']).parent.name
            lines.append(f"{index}. {label}")
        lines.append('回复编号即可，也可以说“换位置”。' if len(videos) <= 4 else '回复编号即可，也可以说“更多”或“换位置”。')
        if folders:
            lines.append('也可以进入子文件夹：' + '、'.join(c['label'] for c in folders[:4]) + '。')
        return '\n'.join(lines)
    if folders:
        return '请选择素材所在的子文件夹：' + '、'.join(c['label'] for c in folders[:4]) + '。也可以说“换位置”。'
    if result.get('next_step') == 'choose_another_folder':
        return '这个文件夹里没有找到支持的视频。请选择其他素材文件夹。'
    choices = result.get('locations', [])
    if choices:
        return '先选素材文件夹：' + '、'.join('「' + c['label'] + '」' for c in choices[:4]) + '。点选或回复名称即可。'
    return '请用当前应用的文件夹选择功能，选择或授权素材文件夹。'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command')
    sub.add_parser('capabilities')
    q = sub.add_parser('start')
    q.add_argument('--chat', action='store_true', help='Choose the source folder in chat without opening a window')
    q.add_argument('--initial-dir')
    q.add_argument('--workspace')
    q = sub.add_parser('browse')
    q.add_argument('directory', nargs='?')
    q.add_argument('--workspace')
    q.add_argument('--exclude', action='append', default=[])
    q = sub.add_parser('find', help='Suggest matching videos from the specified locations')
    q.add_argument('directory', nargs='+')
    q.add_argument('--name', default='')
    q.add_argument('--exclude', action='append', default=[])
    q = sub.add_parser('inspect')
    q.add_argument('path', nargs='+')
    q.add_argument('--exclude', action='append', default=[])
    q = sub.add_parser('choose')
    q.add_argument('--initial-dir')
    q.add_argument('--kind', choices=['source', 'files', 'folder'], default='folder',
                   help='source opens a combined macOS file/folder panel')
    q.add_argument('--backend', choices=['auto', 'macos', 'windows', 'zenity', 'tk'], default='auto')
    args = parser.parse_args()
    try:
        if args.command == 'capabilities':
            backends = available_backends()
            result = {'backends': backends, 'combined_file_folder_picker': 'macos' in backends,
                      'requires_local_graphical_session': True,
                      'permission_to_show_dialog_not_verified': True, 'opens_dialog': False}
        elif args.command in (None, 'start'):
            result = start_source(chat_only=getattr(args, 'chat', False), initial=getattr(args, 'initial_dir', None),
                                  workspace=getattr(args, 'workspace', None))
        elif args.command == 'find':
            result = find_videos(args.directory, args.name, args.exclude)
        elif args.command == 'browse':
            result = location_menu(workspace=args.workspace) if args.workspace else location_menu(read_recent())
            if args.directory:
                try:
                    listing = inspect_selection([args.directory], args.exclude, include_folders=True, scope=args.workspace)
                except (SelectionError, OSError, ValueError) as error:
                    result['listing_error'] = str(error)
                else:
                    result.update(listing)
                    remember_selection(result)
        elif args.command == 'inspect':
            result = inspect_selection(args.path, args.exclude)
            remember_selection(result)
        else:
            result = pick_or_suggest(args.backend, args.initial_dir, args.kind)
        if args.command in (None, 'start', 'choose', 'browse', 'find'):
            attach_folder_question(result, suggest=args.command in (None, 'start', 'choose'))
            result['chat_prompt'] = chat_prompt(result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (SelectionError, OSError, ValueError) as e:
        print(json.dumps({'status': 'error', 'error': str(e), 'media_uploaded': False}, ensure_ascii=False), file=sys.stderr)
        return 2

if __name__ == '__main__':
    sys.exit(main())
