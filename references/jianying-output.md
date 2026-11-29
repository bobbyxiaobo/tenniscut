# Optional Jianying draft output

The adapter uses the third-party [pyJianYingDraft](https://github.com/GuanYixuan/pyJianYingDraft) API. It creates a **new** draft from the same evidence-gated selection plan; it does not load/decrypt an existing draft, edit a live project, or automate app export. It does not provide CapCut output.

Test the generated draft in the target Jianying version. File and timeline checks cover the package structure. Confirm playback in the app before reporting app compatibility.

## Discover before long analysis

Only after the user has answered intake and requested a draft, prepare optional dependencies and run:

```bash
python3 scripts/jianying.py --discover --check-write
```

Discovery first revalidates the saved root, then inspects the current OS's standard Jianying location. macOS includes `~/Movies/JianyingPro/User Data/Projects/com.lveditor.draft`; Windows uses `%LOCALAPPDATA%/JianyingPro/User Data/Projects/com.lveditor.draft`. These are candidates, not universally correct paths. Search is bounded to 128 immediate entries per root and does not scan the whole home. It checks the root index or existing draft-file pairs; it never modifies those files. `--check-write` creates and removes only a temporary folder with a small file inside. Without it, discovery is read-only and reports writability as unknown.

Inspect `attempts`, `status` and `warnings`. Permission denied, missing, unverified structure and multiple matches are different outcomes. A scan limit or corrupt index is not evidence that a new app version hides its drafts. Do not silently switch away from a failing explicit user root. If no root is selected, inspect Jianying's draft-storage setting through available app UI, or a known app configuration file, within actual host access; then inspect the returned directory. Avoid broad configuration/drive searches, CapCut paths and changing app storage settings. If UI/paths are inaccessible, report that exact limitation and ask for the configured location. Multiple verified roots need a user selection. This preparation follows the two-question intake and does not delay video selection.

On `next_action=request_directory_write_access`, use the host permission tool to request write access to the one returned `permission_path`. Retry the same probe after permission is granted. A fresh chat may have a different grant. Report the actual denied operation if this still fails. When the host cannot reach the app, ask before changing delivery to a standalone draft folder. Use `init --draft-files-only` only for that agreed fallback. Preserve the existing project when handling a retry.

For a previously generated TennisCut draft, use its unpacked folder from the earlier output (or unpack the original TennisCut ZIP into a private workspace first):

```bash
python3 scripts/jianying.py --install-existing "/path/to/original-draft-folder"
```

For an older draft already listed on a Mac, give the recovery a new name by adding `--name "TennisCut Mac repair"`. On macOS the command rebuilds the project into Mac format, adds its two entry points for the draft and timeline, and bundles the original media locally. It uses FFmpeg and ffprobe for the cover and audio stream information. It reuses saved cuts directly and does not require pyJianYingDraft. Once placed, check the actual draft in Jianying.

For a configured custom root:

```bash
python3 scripts/jianying.py --discover --draft-root /path/to/configured-root --check-write
python3 scripts/jianying.py --remember-root --draft-root /path/to/configured-root
```

Remember only a verified, writable chosen root. It is saved separately from intake choices in `jianying.json` beside preferences; `TENNISCUT_JIANYING_PROFILE` can supply a writable private file. Saving failure must be reported, never described as successful memory. Revalidation happens on each reuse. No private directory profiles belong in a release.

## Generate and accept in the app

After plan validation, omit `--draft-root` to use the selected verified root:

```bash
python3 scripts/jianying.py /path/to/private-project --name tennis-8plus-unique
```

Or pass the verified custom root explicitly. Automatic selection fails clearly rather than choosing an export directory itself. Only after discovery/configuration checks actually fail, a user-approved export-only fallback can use `--draft-root /path/to/draft-output`. That produces files but does not establish that the application registered or accepts them. An empty root is not automatically remembered as verified.

The saved project threshold is used unless explicitly overridden. The canvas defaults to the selected source’s displayed resolution, matching the default MP4 export. Use `--resolution source` or omit it; pass `--resolution 2560x1440` only for an explicit 2K request. Mixed source dimensions need separate exports or a user-chosen combined canvas, using the same choice for the MP4 and draft. Each rally is stored as an independent clip with its original time ranges and source audio. On Mac the adapter writes `draft_info.json`, registers media and puts local copies inside the project. On APFS, cloning is used when available. Allow enough disk space for full copies otherwise. Windows output keeps references to the original sources at their recorded paths. If the intended editor runs on Windows and the generator runs on Mac, use `--target-platform windows` for a standalone output folder.

Create only a uniquely named new draft. Never overwrite existing drafts, transplant identifiers from existing projects, or edit `root_meta_info.json` to force registration while the editor may be using it. Merely copying a directory is not proof that it appears on the home screen.

The adapter checks independent segments, source trims, contiguous target placement and duration. Its manifest and result distinguish `files_generated` from `placed_in_verified_root`. Both retain `app_open_verified: false`. Directory verification means filesystem evidence only, not library/app compatibility.

Use the host's available native app tools to open Jianying and find the new draft, refreshing the home view when needed without closing unsaved work. Then open the draft and check source media availability, separate clips and trims, canvas, source sound, normal speed and playback. Only observed success supports an app-acceptance claim in the delivery report. If no app tools are available, request necessary user assistance rather than inventing a version restriction. Report separately: files generated; placed in a verified root; appeared in the app; opened and played. Never mark app acceptance from JSON validity, a folder listing or a user's keep preference. An opening failure needs its actual symptom/version and preserved files, not repeated blind index edits.

Current upstream guidance distinguishes generating new drafts, reading newer encrypted templates, and automating app export; support differs by version/platform. See the [upstream compatibility notes](https://github.com/GuanYixuan/pyJianYingDraft#跨平台兼容性). No automatic export is promised here. HDR appearance may differ from the FFmpeg SDR output and must be checked in the app.

If generation or app acceptance fails, retain the MP4 and reviewed ledger; explain the draft blocker and preserve `generate_jianying_draft: true` rather than silently changing the user's choice. No CapCut fallback is requested.
