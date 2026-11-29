"""Folder selection behavior; subprocess-backed GUI calls are mocked, not shown."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import select_source as source

class SourceSelectionTests(unittest.TestCase):
    def test_directory_listing_is_nonrecursive_and_filters_known_exports(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for name in ['A.MOV', '网球 2.mp4', '.hidden.mp4', 'notes.txt', 'export.mp4']:
                (root/name).write_bytes(b'fixture')
            (root/'nested').mkdir();(root/'nested/other.mp4').write_bytes(b'fixture')
            result=source.inspect_path(root,exclude=[root/'export.mp4'])
            self.assertEqual([v['name'] for v in result['videos']],['A.MOV','网球 2.mp4'])
            self.assertFalse(result['recursive']);self.assertFalse(result['media_uploaded'])
    def test_selected_path_preserves_unicode_apostrophes_and_trailing_space(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)/"网球 'video' ";folder.mkdir();(folder/'one.mov').write_bytes(b'fixture')
            completed=types.SimpleNamespace(returncode=0,stdout=json.dumps([str(folder)])+'\n',stderr='')
            with patch.object(source,'available_backends',return_value=['macos']),patch.object(source.shutil,'which',return_value='/usr/bin/osascript'),patch.object(source.subprocess,'run',return_value=completed):
                with patch.object(source, 'read_duration', return_value=(None, False)):
                    result=source.choose(kind='source')
            self.assertEqual(result['directory'],str(folder.resolve()))
            self.assertEqual(result['videos'][0]['name'],'one.mov')
    def test_cancel_does_not_fall_back_to_current_directory(self):
        completed=types.SimpleNamespace(returncode=0,stdout='[]',stderr='')
        with patch.object(source,'available_backends',return_value=['macos']),patch.object(source.shutil,'which',return_value='/usr/bin/osascript'),patch.object(source.subprocess,'run',return_value=completed):
            result=source.choose()
        self.assertEqual(result['status'],'cancelled');self.assertIsNone(result['directory'])
    def test_failure_or_no_gui_does_not_become_a_selection(self):
        with patch.object(source,'available_backends',return_value=[]):
            with self.assertRaises(source.SelectionError):source.choose()
        completed=types.SimpleNamespace(returncode=1,stdout='',stderr='operation not permitted')
        with patch.object(source,'available_backends',return_value=['macos']),patch.object(source.shutil,'which',return_value='/usr/bin/osascript'),patch.object(source.subprocess,'run',return_value=completed):
            with self.assertRaises(source.SelectionError):source.choose()
    def test_windows_initial_path_is_data_not_interpolated_script(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td)/"video 'quoted'";folder.mkdir()
            completed=types.SimpleNamespace(returncode=0,stdout=str(folder),stderr='')
            with patch.object(source,'available_backends',return_value=['windows']),patch.object(source.shutil,'which',return_value='powershell.exe'),patch.object(source.subprocess,'run',return_value=completed) as call:
                source.choose(initial=folder)
            self.assertNotIn(str(folder),call.call_args.args[0][-1])
            self.assertEqual(call.call_args.kwargs['env']['TENNISCUT_PICKER_INITIAL_DIR'],str(folder.resolve()))
    def test_headless_zenity_error_is_not_a_user_cancellation(self):
        completed=types.SimpleNamespace(returncode=1,stdout='',stderr='cannot open display')
        with patch.object(source,'available_backends',return_value=['zenity']),patch.object(source.shutil,'which',return_value='zenity'),patch.object(source.subprocess,'run',return_value=completed):
            with self.assertRaises(source.SelectionError):source.choose()
    def test_empty_folder_requires_another_selection(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(source.inspect_path(td)['next_step'],'choose_another_folder')
    def test_invalid_path_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(source.SelectionError):source.inspect_path(Path(td)/'missing')

    def test_directory_can_list_large_files_without_metadata_tools(self):
        with tempfile.TemporaryDirectory() as td:
            video=Path(td)/'large.mp4'
            with video.open('wb') as f:f.truncate(5_000_000_000)
            with patch.object(source.shutil, 'which', return_value=None), patch.object(Path, 'open', side_effect=AssertionError('Do not read video contents')):
                listing=source.inspect_path(td)
                selected=source.inspect_path(video)
            self.assertEqual(listing['videos'][0]['size_bytes'],5_000_000_000)
            self.assertFalse(listing['files_selected'])
            self.assertEqual(listing['next_step'],'select_source_files')
            self.assertTrue(selected['files_selected'])
            self.assertEqual(selected['next_step'],'collect_editing_settings')
            self.assertFalse(selected['media_content_read'])
            self.assertGreaterEqual(selected['elapsed_seconds'],0)

    def test_multi_file_picker_skips_folder_and_probes(self):
        with tempfile.TemporaryDirectory() as td:
            files = [Path(td)/name for name in ["One '录像'.MOV", "Two.mp4"]]
            for f in files:
                f.touch()
            reply = types.SimpleNamespace(stdout=json.dumps([str(f) for f in files]), stderr='', returncode=0)
            for backend, kind in [('macos', 'source'), ('macos', 'files'), ('windows', 'files')]:
                with self.subTest(backend=backend, kind=kind), patch.object(source, 'available_backends', return_value=[backend]), \
                     patch.object(source.shutil, 'which', return_value='/picker'), \
                     patch.object(source.subprocess, 'run', return_value=reply), \
                     patch.object(source, 'read_duration', side_effect=AssertionError('No sibling probes')), \
                     patch.object(Path, 'iterdir', side_effect=AssertionError('No folder listing')):
                    result = source.choose(kind=kind)
                    self.assertEqual([v['path'] for v in result['videos']], [str(f.resolve()) for f in files])
                    self.assertEqual(result['next_step'], 'collect_editing_settings')

    def test_list_formats_real_fields_and_unavailable_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            for name in ['A.MOV', 'B.mov']:
                (Path(td)/name).touch()
            def probe(path, *args):
                return (3661.2, True) if path.endswith('A.MOV') else (None, True)
            with patch.object(source, 'date_added', side_effect=[1700000000, None]), \
                 patch.object(source, 'read_duration', side_effect=probe):
                result = source.inspect_path(td)
            a,b = result['videos']
            self.assertEqual(a['added_epoch'], 1700000000)
            self.assertIn('时长 1:01:01', a['choice_label'])
            self.assertIn('添加时间未知', b['choice_label'])
            self.assertIn('时长未知', b['choice_label'])
            self.assertTrue(result['media_content_read'])
            self.assertFalse(result['files_selected'])

    def test_budget_and_probe_errors_leave_candidate_selectable(self):
        with patch.object(source.subprocess, 'run', side_effect=AssertionError('deadline expired')):
            self.assertEqual(source.read_duration('x.mov', '/ffprobe', None, 0), (None, False))
        with patch.object(source.subprocess, 'run', side_effect=source.subprocess.TimeoutExpired('ffprobe', 1)):
            self.assertEqual(source.read_duration('x.mov', '/ffprobe', None, source.time.monotonic()+1), (None, True))
        with patch.object(source.subprocess, 'run', return_value=types.SimpleNamespace(returncode=0, stdout='nan')):
            self.assertEqual(source.read_duration('x.mov', '/ffprobe', None, source.time.monotonic()+1), (None, True))

    def test_mixed_folder_and_file_is_not_treated_as_all_files(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td)/'A.mp4'
            f.touch()
            with self.assertRaises(source.SelectionError):
                source.inspect_selection([td, f])

class ChatIntakeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.downloads = self.home/'Downloads'
        self.court = self.downloads/'周末网球'
        self.court.mkdir(parents=True)
        self.movie = self.court/'IMG_0451.MOV'
        self.movie.touch()
        self.profile = self.home/'private'/'last-source-folder.json'
        for mock in [patch.object(Path, 'home', return_value=self.home),
                     patch.object(source, 'recent_file', return_value=self.profile),
                     patch.object(source, 'read_duration', return_value=(90, False))]:
            mock.start()
            self.addCleanup(mock.stop)

    def test_first_start_opens_folder_picker_then_lists_only_chosen_videos(self):
        another = self.downloads/'unselected.mp4'
        another.touch()
        reply = types.SimpleNamespace(returncode=0, stderr='', stdout=json.dumps([str(self.court)]))
        with patch.object(source, 'available_backends', return_value=['macos']), \
             patch.object(source.shutil, 'which', return_value='/usr/bin/osascript'), \
             patch.object(source.subprocess, 'run', return_value=reply) as panel, \
             patch.object(sys, 'argv', ['select_source.py', 'start']), patch('builtins.print') as printed:
            self.assertEqual(source.main(), 0)
        panel.assert_called_once()
        self.assertEqual(panel.call_args.args[0][-3], 'folder')
        result = json.loads(printed.call_args.args[0])
        self.assertEqual(result['next_step'], 'select_source_files')
        self.assertEqual([v['path'] for v in result['videos']], [str(self.movie)])
        self.assertIn('1. IMG_0451.MOV', result['chat_prompt'])
        self.assertFalse(result['files_selected'])
        self.assertEqual(source.read_recent(), self.court)

    def test_chat_first_step_never_lists_or_auto_reuses_any_folder(self):
        for remembered in (False, True):
            if remembered:
                source.remember_selection(source.inspect_selection([self.movie]))
            with patch.object(source, 'choose', side_effect=AssertionError('no GUI')), \
                 patch.object(source, 'inspect_selection', side_effect=AssertionError('no listing')), \
                 patch.object(source, 'find_videos', side_effect=AssertionError('no search')):
                result = source.start_source(chat_only=True)
            self.assertEqual(result['next_step'], 'select_location')
            self.assertNotIn('videos', result)
            self.assertIn('下载', source.chat_prompt(result))
            if remembered:
                self.assertEqual(result['locations'][0]['path'], str(self.court))

    def test_failed_default_dialog_offers_locations_once(self):
        source.remember_selection(source.inspect_selection([self.movie]))
        with patch.object(source, 'available_backends', return_value=['macos', 'tk']), \
             patch.object(source, 'choose', side_effect=source.SelectionError('Connection invalid')) as picker:
            response = source.start_source()
        picker.assert_called_once_with('macos', self.court, 'folder')
        self.assertEqual(response['next_step'], 'select_location')
        self.assertNotIn('videos', response)
        self.assertNotIn('Connection invalid', source.chat_prompt(response))

    def test_cancel_stops_instead_of_auto_scanning(self):
        with patch.object(source, 'available_backends', return_value=['macos']), \
             patch.object(source, 'choose', return_value={'status':'cancelled'}), \
             patch.object(source, 'location_menu', side_effect=AssertionError('cancelled')):
            self.assertEqual(source.start_source()['status'], 'cancelled')
        self.assertFalse(self.profile.exists())

    def test_search_for_partial_name_stays_in_chosen_places_and_depth(self):
        for folder in (self.court/'sets', self.downloads/'.hidden', self.home/'outside'):
            folder.mkdir()
            (folder/'IMG_0451.MOV').touch()
        (self.downloads/'linked').symlink_to(self.home/'outside', target_is_directory=True)
        other = self.downloads/'img-0451.mp4'
        other.touch()
        (self.court/'unrelated.mov').touch()
        found = source.find_videos([self.downloads], 'img0451', exclude=[other])
        self.assertEqual([v['path'] for v in found['videos']], [str(self.movie)])
        self.assertFalse(found['files_selected'])
        self.assertFalse(self.profile.exists())
        self.assertEqual(source.find_videos([self.downloads], 'unseen')['next_step'], 'select_location')

    def test_search_shows_newest_modified_and_limits_results(self):
        for i in range(15):
            video = self.court/f'practice{i}.mp4'
            video.touch()
            os.utime(video, (i+10, i+10))
        found = source.find_videos([self.downloads], 'practice')
        self.assertEqual(found['additional_matches'], 3)
        self.assertEqual([v['name'] for v in found['videos']], [f'practice{i}.mp4' for i in range(14, 2, -1)])

    def test_clean_install_to_first_selection_with_missing_editing_tools(self):
        scripts = Path(source.__file__).parent
        project = self.home/'new-edit'
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), PATH='',
                   TENNISCUT_PREFERENCES=str(self.home/'prefs'/'preferences.json'),
                   FFMPEG=str(self.home/'no-ffmpeg'), FFPROBE=str(self.home/'no-ffprobe'))
        def run(script, *args):
            result = subprocess.run([sys.executable, '-B', '-S', str(scripts/script), *map(str, args)],
                                    env=env, capture_output=True, text=True, check=True)
            return json.loads(result.stdout)
        start = run('select_source.py', 'start')
        self.assertEqual(start['next_step'], 'select_location')
        self.assertNotIn('videos', start)
        place = next(p['path'] for p in start['locations'] if p['label'] == '下载')
        menu = run('select_source.py', 'browse', place)
        folder = next(p['path'] for p in menu['folders'] if p['label'] == '周末网球')
        listing = run('select_source.py', 'browse', folder)
        self.assertIn('1. IMG_0451.MOV', listing['chat_prompt'])
        self.assertFalse(project.exists())
        video = listing['videos'][0]
        selected = run('select_source.py', 'inspect', video['path'])
        self.assertTrue(selected['files_selected'])
        self.assertEqual(selected['next_step'], 'collect_editing_settings')
        settings = run('session.py', 'inspect', project, '--intake-only', '--threshold', 8, '--jianying', 'no')
        self.assertEqual(settings['questions'], [])
        self.assertEqual(settings['dependency_check'], 'deferred')
        run('session.py', 'configure', project, '--threshold', 8, '--jianying', 'no')
        check = run('session.py', 'inspect', project, '--resume')
        self.assertEqual(set(check['missing_dependencies']), {'ffmpeg','ffprobe','Pillow'})
        self.assertFalse(check['installation_performed'])
        self.assertEqual(check['questions'], [])
        next_start = run('select_source.py', 'start', '--chat')
        self.assertEqual(next_start['locations'][0]['path'], str(self.court))
        self.assertNotIn('videos', next_start)

    def test_missing_saved_folder_still_offers_locations(self):
        source.remember_selection(source.inspect_selection([self.movie]))
        self.movie.unlink()
        self.court.rmdir()
        self.assertIsNone(source.read_recent())
        with patch.object(source, 'available_backends', return_value=[]):
            fallback = source.start_source()
        self.assertEqual(fallback['next_step'], 'select_location')
        self.assertIn('下载', source.chat_prompt(fallback))

    def test_macos_connection_error_on_legacy_cli_emits_chat_choices(self):
        reply = types.SimpleNamespace(returncode=0, stderr='Connection invalid', stdout='[]')
        with patch.object(source, 'available_backends', return_value=['macos']), \
             patch.object(source.subprocess, 'run', return_value=reply), \
             patch.object(sys, 'argv', ['select_source.py', 'choose', '--kind', 'source']), \
             patch('builtins.print') as printed:
            self.assertEqual(source.main(), 0)
        result = json.loads(printed.call_args.args[0])
        self.assertEqual(result['next_step'], 'select_location')
        self.assertIn('周末网球', result['folder_question']['options'])
        self.assertIn('其他位置', result['folder_question']['options'])
        picked = next(item for item in result['folder_choices'] if item['label'] == '周末网球')
        self.assertEqual(picked['path'], str(self.court))
        self.assertNotIn('videos', result)
        self.assertNotIn('Connection invalid', result['chat_prompt'])
        self.assertIn('picker_error', result)

    def test_first_folder_card_ignores_exports_and_symlinks_and_never_probes_video(self):
        (self.downloads/'tenniscut-exports').mkdir()
        (self.downloads/'网球链接').symlink_to(self.court, target_is_directory=True)
        with patch.object(source, 'inspect_selection', side_effect=AssertionError('no enumeration')), \
             patch.object(source, 'read_duration', side_effect=AssertionError('no video reads')):
            result = source.start_source(chat_only=True)
            source.attach_folder_question(result, suggest=True)
        self.assertEqual(result['folder_question']['options'], ['周末网球', '其他位置'])
        self.assertFalse(self.profile.exists())

    def test_folder_card_scans_only_the_mounted_project(self):
        project = self.home/'project'
        (project/'tennis practice').mkdir(parents=True)
        result = source.start_source(workspace=project)
        source.attach_folder_question(result, suggest=True)
        self.assertEqual(result['folder_question']['options'], ['tennis practice', '其他位置'])
        self.assertEqual(result['folder_choices'][0]['path'], str(project/'tennis practice'))

    def test_scoped_workspace_does_not_offer_home_or_remembered_files(self):
        source.remember_selection(source.inspect_selection([self.movie]))
        project = self.home/'project'
        project.mkdir()
        (project/'A.mp4').touch()
        with patch.object(source, 'choose', side_effect=AssertionError('outside scope')):
            initial = source.start_source(workspace=project)
        self.assertEqual([item['path'] for item in initial['locations']], [str(project)])
        self.assertNotIn('videos', initial)
        with self.assertRaises(source.SelectionError):
            source.inspect_selection([self.court], scope=project)
        (project/'link.mov').symlink_to(self.movie)
        listing = source.inspect_selection([project], scope=project)
        self.assertEqual([v['name'] for v in listing['videos']], ['A.mp4'])
        self.assertFalse(listing['files_selected'])

if __name__=='__main__':unittest.main(verbosity=2)
