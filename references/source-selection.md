# Selecting local tennis footage

On a bare trigger, open the host folder chooser if available. In Codex desktop use its GUI permission on the initial local command; attempting it first without desktop access may produce a misleading connection error. Otherwise use `start` on an interactive desktop. The helper tries one available folder picker and waits for selection or cancellation. When the host is known to lack GUI access, use `start --chat`. Both GUI failure and chat-only startup offer folder choices; an explicit cancellation ends the flow.

A result with `folder_question` is ready for the host’s interactive question tool. Match the clicked label through `folder_choices`. On “其他位置” use the returned folders and location shortcuts. On first use the shortcut search checks directory names directly under Downloads (or the mounted workspace), for at most 1,500 entries with a 200 ms time budget between entries. It never opens a video to decide which folder to suggest. If the host has no question widget, keep the numbered text usable.

Only after the user chooses a folder, show videos directly inside it as numbered choices. A native folder selection already includes this list. For a host or chat folder selection, call `browse DIR`. Remembered folders may be offered or used as a dialog's starting location. A mounted workspace uses `start --workspace DIR` to offer it as a folder choice and `browse CHOSEN --workspace DIR` when selected. A project open in the host alone does not select the footage. Keep the shown numbers and metadata in chat and support “更多” and “换位置”. For an explicit file, skip folder selection.

The last explicitly selected directory is stored locally beside preferences in `last-source-folder.json`. Only the folder is remembered. Automatic suggestions and cancellation do not replace it. Read-only preferences still allow selection.

If someone asks for help finding their footage, use `find` within the location(s) the user chose to search. It checks those directories and their immediate children, skips symbolic links and hidden items, and limits the time, entries scanned, and results shown. It accepts partial camera names such as “IMG5680” for “IMG_5680.MOV”. A suggested file requires a user choice. If results are limited, say which locations were checked and offer to narrow by folder or filename. An empty result describes only the places searched.

From the skill directory:

```bash
python3 scripts/select_source.py start                 # folder dialog or chat folder choices
python3 scripts/select_source.py start --chat          # folder choices without a window
python3 scripts/select_source.py browse                # location shortcuts
python3 scripts/select_source.py browse "/chosen/dir"  # immediate videos and subfolders
python3 scripts/select_source.py find "/chosen/dir" --name 5680
python3 scripts/select_source.py choose --kind files    # direct video selection
python3 scripts/select_source.py choose --kind folder   # browse a folder
python3 scripts/select_source.py inspect "/path/to/one.mov" "/path/to/two.mp4"
python3 scripts/select_source.py inspect "/path/to/folder" --exclude "/path/to/folder/old-cut.mp4"
```

The optional `--initial-dir` sets the starting location. Windows supports multiple files in the file dialog, Tk supports multiselect, and the Linux zenity file dialog returns a single video. Typed paths can specify several files. `capabilities` reports candidate local backends without opening a window. In a headless host, present chat choices from an accessible project. Picking a path and granting host filesystem access are separate actions. On cancellation, end source selection without scanning a fallback directory.

Follow the helper's result:

- `files_selected: true`: use exactly the selected paths and go straight to unanswered editing settings. A direct file selection does not enumerate siblings or look up their durations.
- `next_step: select_source_files`: show each video's `choice_label` immediately. It contains the filename, size, local date added and duration (MM:SS or H:MM:SS). Preserve all four fields. Publish the numbered list with its full metadata in ordinary chat text even when offering a clickable card; the user can answer from the message later. Accept numbers, names, multiple files or “全部”. Apply current explicit file restrictions and skip the question if they already identify the source(s).
- `next_step: choose_another_folder`: the directory has no supported candidates. Offer file and folder selection again.
- `status: suggested`: present this listing and let the user pick. `next_step: select_location` or `select_subfolder`: display the supplied locations or subfolders.
- `status: cancelled`: stop. If a location cannot be opened, offer other accessible locations and any host access action.

Directory inspection lists immediate, nonhidden video files, sorted by filename. Exclude known exports using repeatable `--exclude`. On macOS the helper reads the filesystem's date added to that directory. When unavailable, the label can show the filesystem creation time explicitly as a fallback. Duration uses a bounded local ffprobe lookup (macOS Spotlight when ffprobe is absent); a missing or slow lookup is marked unknown. Opening the candidate list needs no software install, media hashing, frame extraction or project setup. Listing time excludes host and user interaction.

The local helper does not upload media. A hosted model may receive screenshots when it later reviews play.
