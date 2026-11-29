"""Package a TennisCut timeline for the Mac Jianying draft library."""
from pathlib import Path
import platform
import time
import uuid

import tenniscut as core


def new_id():
    return str(uuid.uuid4()).upper()


def write_draft(stage, final, content, meta):
    """Write the native entry point and make the project's source media local."""
    now = time.time_ns() // 1000
    timeline_id = new_id()
    for key in ('platform', 'last_modified_platform'):
        content[key] = {**content.get(key, {}), 'os': 'mac', 'os_version': platform.mac_ver()[0]}
    content.update(id=timeline_id, name=final.name, create_time=now, update_time=now,
                   path='', is_drop_frame_timecode=False)

    resources = stage / 'Resources'
    resources.mkdir()
    records = []
    total_size = 0
    media_paths = {}
    for index, video in enumerate(content['materials']['videos'], start=1):
        original = Path(video['path'])
        core.require(original.is_absolute() and original.is_file(), 'Original video missing: ' + str(original))
        local = resources / ('%02d-%s' % (index, original.name))
        # APFS uses a copy-on-write clone when possible.
        core.run(['/bin/cp', '-c', original, local])
        total_size += local.stat().st_size
        target = str(final / local.relative_to(stage))
        media_paths[video['id']] = local
        audio = core.run([core.tool('ffprobe'), '-v', 'error', '-select_streams', 'a:0',
                          '-show_entries', 'stream=index', '-of', 'csv=p=0', local])
        record_id = new_id()
        video.update(path=target, local_material_id=record_id, has_audio=bool(audio.stdout.strip()))
        records.append({'type': 0, 'metetype': 'video', 'id': record_id,
                        'file_Path': target, 'extra_info': original.name, 'item_source': 1,
                        'duration': video['duration'], 'width': video['width'], 'height': video['height'],
                        'create_time': now // 1000000, 'import_time': now // 1000000,
                        'import_time_ms': now, 'md5': '', 'enter_from': 0, 'ai_group_type': '',
                        'material_color_tag': '', 'roughcut_time_range': {'start': -1, 'duration': -1},
                        'sub_time_range': {'start': -1, 'duration': -1}})

    first = next(t for t in content['tracks'] if t['type'] == 'video')['segments'][0]
    cover = stage / 'draft_cover.jpg'
    core.run([core.tool('ffmpeg'), '-nostdin', '-v', 'error', '-ss', first['source_timerange']['start'] / 1e6,
              '-i', media_paths[first['material_id']], '-vf', 'scale=640:-2', '-frames:v', '1',
              '-q:v', '3', cover])
    core.require(cover.is_file() and cover.stat().st_size > 0, 'Could not create draft cover')
    groups = [group for group in meta.get('draft_materials', []) if group['type'] != 0]
    meta.update(draft_id=new_id(), draft_cover=cover.name, draft_name=final.name, draft_fold_path=str(final),
                draft_root_path=str(final.parent), tm_draft_create=now, tm_draft_modified=now,
                tm_duration=content['duration'], draft_materials=[{'type': 0, 'value': records}, *groups],
                draft_timeline_materials_size_=total_size)
    timeline = {'id': timeline_id, 'name': '时间线01', 'create_time': now,
                'update_time': now, 'is_marked_delete': False}
    core.save(stage / 'Timelines/project.json', {
        'id': new_id(), 'version': 0, 'create_time': now, 'update_time': now,
        'main_timeline_id': timeline_id, 'timelines': [timeline],
        'config': {'color_space': -1, 'mixed_track_mode_on': False, 'render_index_track_mode_on': False,
                   'use_float_render': False},
    })
    core.save(stage / 'draft_content.json', content)
    core.save(stage / 'draft_info.json', content)
    core.save(stage / 'Timelines' / timeline_id / 'draft_info.json', content)
    core.save(stage / 'draft_meta_info.json', meta)
