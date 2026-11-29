import json
import os
import platform
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import jianying
import jianying_paths as paths
import tenniscut as core


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.profile = self.root / 'profile.json'
        self.env = patch.dict(os.environ, {'TENNISCUT_JIANYING_PROFILE': str(self.profile)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def draft_root(self, name='drafts'):
        root = self.root / name
        (root / 'existing').mkdir(parents=True)
        (root / 'existing/draft_meta_info.json').write_text('{}')
        (root / 'existing/draft_content.json').write_text('{}')
        return root

    def test_existing_root_discovered_without_modifying_existing_drafts(self):
        root = self.draft_root()
        before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
        r = paths.discover(candidates=[root], check_write=True)
        self.assertEqual(r['selected_root'], str(root))
        self.assertTrue(r['attempts'][0]['writable'])
        after = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
        self.assertEqual(before, after)
        self.assertFalse(self.profile.exists())

    def test_root_index_is_only_read(self):
        root = self.root / 'indexed'; root.mkdir()
        index = root / 'root_meta_info.json'; index.write_text('{"all_draft_store": []}')
        self.assertTrue(paths.inspect_root(root)['directory_verified'])
        self.assertEqual(index.read_text(), '{"all_draft_store": []}')

    def test_empty_and_missing_folders_are_not_automatically_created_or_selected(self):
        empty = self.root / 'empty'; empty.mkdir()
        missing = self.root / 'absent'
        r = paths.discover(candidates=[empty, missing])
        self.assertIsNone(r['selected_root'])
        self.assertEqual([x['status'] for x in r['attempts']], ['unverified_structure', 'not_found'])
        self.assertFalse(missing.exists())

    def test_permission_failure_is_not_reported_as_absence(self):
        with patch.object(paths.os, 'scandir', side_effect=PermissionError('blocked')):
            r = paths.discover(explicit=self.root, check_write=True)
        self.assertEqual(r['status'], 'permission_denied')
        self.assertFalse(r['attempts'][0]['writable'])

    def test_write_denial_prevents_selection(self):
        root = self.draft_root()
        with patch.object(paths.tempfile, 'TemporaryFile', side_effect=PermissionError('read only')):
            r = paths.discover(explicit=root, check_write=True)
        self.assertIsNone(r['selected_root'])
        self.assertEqual(r['status'], 'permission_denied')

    def test_discovered_folder_without_create_access_identifies_exact_permission(self):
        root = self.draft_root()
        with patch.object(paths.tempfile, 'TemporaryDirectory', side_effect=PermissionError('cannot create folder')):
            r = paths.discover(check_write=True, candidates=[root])
        self.assertEqual(r['next_action'], 'request_directory_write_access')
        self.assertEqual(r['permission_path'], str(root))
        self.assertIsNone(r['selected_root'])

    def test_install_preserves_original_timeline_and_retries_without_overwrite(self):
        root = self.draft_root()
        folder = self.root / 'generated' / 'rally'
        original = self.root / 'match.mp4'
        original.write_bytes(b'local media')
        clip = {'material_id': 'v1', 'source_timerange': {'start': 2000000, 'duration': 1000000},
                'target_timerange': {'start': 0, 'duration': 1000000}}
        content = {'materials': {'videos': [{'id': 'v1', 'path': str(original)}]},
                   'tracks': [{'type': 'video', 'segments': [clip]}], 'duration': 1000000}
        manifest = {'draft_name': 'rally', 'output_kind': 'jianying_draft', 'duration': 1,
                    'rallies': [{'output_start': 0, 'output_end': 1, 'source_start': 2}]}
        core.save(folder / 'draft_content.json', content)
        core.save(folder / 'tenniscut-manifest.json', manifest)
        core.save(folder / 'draft_meta_info.json', {'draft_name': 'rally', 'draft_id': 'project-id'})
        result = jianying.install_existing(folder, root, target='windows')
        placed = Path(result['draft_folder'])
        self.assertFalse(result['app_open_verified'])
        self.assertTrue(jianying.install_existing(folder, root, target='windows')['already_installed'])
        self.assertEqual(core.load(placed / 'draft_meta_info.json')['draft_fold_path'], str(placed))
        self.assertEqual(core.load(folder / 'tenniscut-manifest.json'), manifest)
        core.save(placed / 'draft_content.json', {'user_edit': True})
        with self.assertRaisesRegex(core.CutError, 'existing edits preserved'):
            jianying.install_existing(folder, root, target='windows')
        self.assertEqual(core.load(placed / 'draft_content.json'), {'user_edit': True})
        original.unlink()
        with self.assertRaisesRegex(core.CutError, 'Original video missing'):
            jianying.install_existing(folder, root, target='windows')

    @unittest.skipUnless(platform.system() == 'Darwin' and os.environ.get('RALLYCUT_INTEGRATION'),
                         'macOS FFmpeg integration test')
    def test_mac_recovery_writes_native_entrypoint_and_local_media(self):
        root = self.draft_root()
        folder = self.root / 'old-draft'
        original = self.root / 'source.mp4'
        core.run([core.tool('ffmpeg'), '-v', 'error', '-f', 'lavfi', '-i',
                  'color=blue:s=160x90:r=30:d=2', '-f', 'lavfi', '-i',
                  'sine=frequency=440:duration=2', '-shortest', '-c:v', 'libx264', '-c:a', 'aac', original])
        video = {'id': 'v1', 'path': str(original), 'duration': 2000000, 'width': 160, 'height': 90}
        segment = {'material_id': 'v1', 'source_timerange': {'start': 500000, 'duration': 1000000},
                   'target_timerange': {'start': 0, 'duration': 1000000}}
        original_content = {'id': 'old-shared-timeline', 'materials': {'videos': [video]},
                            'tracks': [{'type': 'video', 'segments': [segment]}], 'duration': 1000000}
        core.save(folder / 'draft_content.json', original_content)
        core.save(folder / 'draft_meta_info.json', {'draft_name': folder.name, 'draft_id': 'old-id'})
        core.save(folder / 'tenniscut-manifest.json', {
            'draft_name': folder.name, 'output_kind': 'jianying_draft', 'duration': 1,
            'rallies': [{'output_start': 0, 'output_end': 1, 'source_start': .5}],
        })
        final = Path(jianying.install_existing(folder, root, 'mac-repaired')['draft_folder'])
        native = core.load(final / 'draft_info.json')
        content = core.load(final / 'Timelines' / native['id'] / 'draft_info.json')
        self.assertEqual(native, content)
        self.assertEqual(core.load(final / 'Timelines' / 'project.json')['main_timeline_id'], native['id'])
        self.assertEqual(native['platform']['os'], 'mac')
        self.assertNotEqual(native['id'], original_content['id'])
        self.assertEqual(native['tracks'], original_content['tracks'])
        local = native['materials']['videos'][0]
        meta = core.load(final / 'draft_meta_info.json')
        self.assertNotEqual(meta['draft_id'], 'old-id')
        self.assertTrue(local['has_audio'])
        self.assertEqual(Path(local['path']).parent, final / 'Resources')
        self.assertEqual(Path(local['path']).read_bytes(), original.read_bytes())
        self.assertEqual(meta['draft_materials'][0]['value'][0]['id'], local['local_material_id'])
        self.assertEqual(meta['draft_timeline_materials_size_'], original.stat().st_size)
        self.assertTrue((final / 'draft_cover.jpg').is_file())
        self.assertEqual(core.load(folder / 'draft_content.json'), original_content)

    def test_ambiguous_candidates_require_selection(self):
        r = paths.discover(candidates=[self.draft_root('one'), self.draft_root('two')])
        self.assertEqual(r['status'], 'ambiguous')
        self.assertIsNone(r['selected_root'])

    def test_explicit_failure_does_not_silently_switch_roots(self):
        valid = self.draft_root()
        r = paths.discover(explicit=self.root / 'missing', candidates=[valid])
        self.assertIsNone(r['selected_root'])
        self.assertEqual(len(r['attempts']), 1)

    def test_remembered_root_revalidated_and_stale_root_can_recover(self):
        root = self.draft_root()
        paths.remember(root)
        self.assertEqual(paths.discover(candidates=[])['selected_root'], str(root))
        (root / 'existing/draft_content.json').unlink()
        replacement = self.draft_root('replacement')
        r = paths.discover(candidates=[replacement])
        self.assertEqual(r['selected_root'], str(replacement))
        self.assertTrue(r['warnings'])
        self.assertFalse(json.loads(self.profile.read_text())['app_open_verified'])

    def test_unverified_root_cannot_be_remembered(self):
        with self.assertRaises(core.CutError):
            paths.remember(self.root)
        self.assertFalse(self.profile.exists())

    def test_default_search_does_not_include_capcut_or_scan_entire_home(self):
        mac = paths.default_candidates(self.root, 'Darwin')
        self.assertEqual(mac, [self.root / 'Movies/JianyingPro/User Data/Projects/com.lveditor.draft'])
        with patch.dict(os.environ, {'LOCALAPPDATA': str(self.root / 'local')}):
            win = paths.default_candidates(self.root, 'Windows')
        self.assertEqual(win, [self.root / 'local/JianyingPro/User Data/Projects/com.lveditor.draft'])
        self.assertEqual(paths.default_candidates(self.root, 'Linux'), [])


if __name__ == '__main__':
    unittest.main()
