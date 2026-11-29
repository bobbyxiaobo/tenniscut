#!/usr/bin/env python3
"""Optional Jianying draft output from the same reviewed selection plan.
The target application must independently accept the generated draft.
"""
import argparse
import importlib
import json
import os
import platform
import sys
from pathlib import Path
import tempfile
import time
import uuid
import tenniscut as core
from session import resolve_threshold
import jianying_paths
import jianying_macos

def check_timeline(content, plan):
    video_tracks = [t for t in content['tracks'] if t['type'] == 'video']
    core.require(len(video_tracks) == 1, 'Unexpected draft video track count')
    segments = video_tracks[0]['segments']
    core.require(len(segments) == len(plan['rallies']), 'Draft rally count mismatch')
    for segment, entry in zip(segments, plan['rallies']):
        target, source = segment['target_timerange'], segment['source_timerange']
        a, b = round(entry['output_start'] * 1e6), round(entry['output_end'] * 1e6)
        core.require(target == {'start': a, 'duration': b - a}, 'Draft placement mismatch')
        core.require(source == {'start': round(entry['source_start'] * 1e6), 'duration': b - a}, 'Draft source trim mismatch')
    core.require(content['duration'] == round(plan['duration'] * 1e6), 'Draft duration mismatch')

def resolve_target(value=None):
    target = value or ('macos' if platform.system() == 'Darwin' else 'windows')
    core.require(target != 'macos' or platform.system() == 'Darwin',
                 'Prepare a macOS Jianying draft from macOS')
    return target


def check_name(name):
    core.require(bool(name) and name not in ('.', '..') and not any(x in name for x in '/\\\x00'),
                 'Draft name must be a single folder name')


def install_existing(folder, draft_root=None, name=None, target=None):
    folder = Path(folder).expanduser().resolve()
    files = ('draft_content.json', 'draft_meta_info.json', 'tenniscut-manifest.json')
    for filename in files:
        path = folder / filename
        core.require(path.is_file() and not path.is_symlink(), 'Missing original TennisCut draft file: ' + filename)
    content, meta, plan = (core.load(folder / filename) for filename in files)
    original_name = plan['draft_name']
    core.require(plan['output_kind'] == 'jianying_draft' and original_name == meta['draft_name']
                 and original_name == folder.name and meta.get('draft_id') and plan['rallies'],
                 'Expected a named TennisCut draft and its original manifest')
    target = resolve_target(target)
    name = name or original_name
    check_name(name)
    check_timeline(content, plan)
    materials = {v['id']: Path(v['path']) for v in content['materials']['videos']}
    for track in content['tracks']:
        if track['type'] == 'video':
            for segment in track['segments']:
                path = materials[segment['material_id']]
                core.require(path.is_absolute() and path.is_file(), 'Original video missing: ' + str(path))
    discovery = jianying_paths.discover(draft_root, check_write=True)
    destination = jianying_paths.require_destination(discovery)
    final = destination / name
    result = {'draft_folder': str(final), 'rallies': len(plan['rallies']), 'duration': plan['duration'],
              'draft_root_verified': True, 'delivery_status': 'placed_in_verified_root', 'app_open_verified': False}
    if os.path.lexists(final):
        if target == 'macos':
            core.require(False, 'Draft name already in use; use --name to recover into a new Mac draft')
        core.require(not final.is_symlink() and final.is_dir() and all((final / f).is_file() for f in files),
                     'Draft name already in use; existing files preserved')
        placed = core.load(final / files[1])
        core.require(placed.get('draft_id') == meta['draft_id'] and placed.get('draft_fold_path') == str(final)
                     and core.load(final / files[0]) == content and core.load(final / files[2])['rallies'] == plan['rallies'],
                     'Draft already exists with different content; existing edits preserved')
        return dict(result, already_installed=True)
    meta.update(draft_name=name, draft_fold_path=str(final), draft_root_path=str(destination))
    plan.update(draft_name=name, target_platform=target, draft_root_verified=True,
                delivery_status='placed_in_verified_root', app_open_verified=False)
    with tempfile.TemporaryDirectory(prefix='.tenniscut-install-', dir=destination) as tmp:
        stage = Path(tmp) / name
        stage.mkdir()
        if target == 'macos':
            jianying_macos.write_draft(stage, final, content, meta)
        else:
            if name != original_name:
                meta['draft_id'] = str(uuid.uuid4()).upper()
            core.save(stage / files[0], content)
            core.save(stage / files[1], meta)
        core.save(stage / files[2], plan)
        core.require(not os.path.lexists(final), 'Draft name already in use')
        os.rename(stage, final)
    return dict(result, already_installed=False)

def generate(args):
    root, project, rallies = core.project(args.project)
    threshold = resolve_threshold(root, args.threshold)
    core.verify_sources(project)
    plan = core.make_plan(root, project, rallies, threshold, args.fps, args.allow_pending)
    core.require(plan['rallies'], 'No eligible rallies')
    width, height = core.resolve_resolution(args.resolution, project, plan['rallies'])
    check_name(args.name)
    target = resolve_target(getattr(args, 'target_platform', None))
    if args.draft_root:
        destination = Path(args.draft_root).expanduser().resolve()
        directory_check = jianying_paths.inspect_root(destination)
    else:
        discovery = jianying_paths.discover(check_write=True)
        destination = jianying_paths.require_destination(discovery)
        directory_check = next(r for r in discovery['attempts'] if r['path'] == str(destination))
    final = destination / args.name
    core.require(not final.exists(), 'Draft already exists; choose a new name')
    try:
        draft = importlib.import_module('pyJianYingDraft')
    except ImportError as e:
        raise core.CutError('Optional draft dependency missing: install requirements-jianying.txt in the active Python environment') from e
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='tenniscut-draft-', dir=str(destination)) as td:
        folder = draft.DraftFolder(td)
        script = folder.create_draft(args.name, width, height, fps=args.fps, allow_replace=False)
        if hasattr(script, 'append_track'):
            script.append_track(draft.TrackSpec(draft.TrackType.video, 'tennis'))
        else:
            script.add_track(draft.TrackType.video, 'tennis')
        materials = {}
        for entry in plan['rallies']:
            source = core.get_source(project, entry['source_id'])
            if source['id'] not in materials:
                materials[source['id']] = draft.VideoMaterial(source['path'])
            start = round(entry['output_start'] * 1_000_000)
            end = round(entry['output_end'] * 1_000_000)
            source_start = round(entry['source_start'] * 1_000_000)
            segment = draft.VideoSegment(materials[source['id']], draft.trange(start, end - start),
                       source_timerange=draft.trange(source_start, end - start), volume=1.0)
            script.add_segment(segment, 'tennis')
        script.save()
        stage = Path(td) / args.name
        content = core.load(stage / 'draft_content.json')
        check_timeline(content, plan)
        meta_path = stage / 'draft_meta_info.json'
        meta = core.load(meta_path)
        stamp = round(time.time() * 1e6)
        meta.update(draft_id=str(uuid.uuid4()).upper(), draft_name=args.name,
                    draft_fold_path=str(final), draft_root_path=str(destination),
                    tm_duration=round(plan['duration'] * 1e6), tm_draft_create=stamp, tm_draft_modified=stamp)
        if target == 'macos':
            jianying_macos.write_draft(stage, final, content, meta)
        else:
            core.save(meta_path, meta)
        plan.update(output_kind='jianying_draft', resolution=[width, height],
                    draft_name=args.name, target_platform=target, app_open_verified=False,
                    draft_root_verified=directory_check['directory_verified'],
                    delivery_status='placed_in_verified_root' if directory_check['directory_verified'] else 'files_generated',
                    notes=['Uses original source media and embedded audio. Mac drafts bundle source files.',
                           'Generated draft is not automatically installed or guaranteed accepted by every Jianying version.',
                           'HDR appearance and final export settings must be verified in Jianying.'])
        core.save(stage / 'tenniscut-manifest.json', plan)
        # Atomic promotion of a new folder only; existing drafts are never replaced.
        core.require(not final.exists(), 'Draft destination appeared during generation; refusing to replace')
        os.rename(stage, final)
    return {'draft_folder': str(final), 'rallies': len(plan['rallies']),
            'duration': plan['duration'], 'structure_checks': 'passed', 'app_open_verified': False,
            'draft_root_verified': directory_check['directory_verified'],
            'delivery_status': plan['delivery_status']}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', nargs='?');parser.add_argument('--threshold', type=int)
    parser.add_argument('--fps', type=int, default=30);parser.add_argument('--resolution', default='source', help='source (default) or an explicit WIDTHxHEIGHT')
    parser.add_argument('--draft-root');parser.add_argument('--name')
    parser.add_argument('--target-platform', choices=['macos', 'windows'], help='Default: macOS on a Mac, Windows on other hosts')
    parser.add_argument('--discover', action='store_true', help='Inspect saved/standard roots without generating a draft')
    parser.add_argument('--install-existing', metavar='FOLDER', help='Install an unpacked original TennisCut draft without repeating analysis')
    parser.add_argument('--check-write', action='store_true', help='Test creation of a draft folder and a file inside it')
    parser.add_argument('--remember-root', action='store_true', help='Validate and save the explicit --draft-root for later tasks')
    parser.add_argument('--allow-pending', action='store_true')
    args = parser.parse_args()
    try:
        if args.install_existing:
            result = install_existing(args.install_existing, args.draft_root, args.name, args.target_platform)
        elif args.remember_root:
            core.require(bool(args.draft_root), '--remember-root requires --draft-root')
            result = jianying_paths.remember(args.draft_root)
        elif args.discover:
            result = jianying_paths.discover(args.draft_root, args.check_write)
        else:
            core.require(bool(args.project) and bool(args.name), 'Generation requires project and --name')
            result = generate(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (core.CutError, OSError, ValueError, KeyError, TypeError) as e:
        print(json.dumps({'error': str(e)}, ensure_ascii=False), file=sys.stderr)
        return 2

if __name__ == '__main__':
    raise SystemExit(main())
