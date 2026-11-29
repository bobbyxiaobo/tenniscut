# 0.7.10-beta.1

- macOS 生成和恢复草稿时写入 Mac 版剪映的项目入口及时间线入口，同时登记本地素材并生成封面。
- 恢复已经放进剪映的旧草稿可使用 `--name` 新建兼容副本，继续沿用已保存的回合剪辑点。
- 完成文件和素材检查后，仍须在目标剪映版本中确认打开及播放。

# 0.7.9-beta.1

- 选择剪映草稿后，开始分析前实测当前会话能否写入草稿目录。若需要授权，助手可以直接申请这个目录的权限，再接着剪。
- 上次已经生成的 TennisCut 草稿可以直接恢复到剪映中，保留原时间线和独立片段。恢复会检查原片、回合数、剪辑起止点和总时长。
- 交付时分别核实草稿是否放入剪映目录、是否出现在首页，以及是否在编辑器中打开播放。

# 0.7.8-beta.1

- 选中视频后，未回答的拍数和剪映草稿设置会一起交给聊天选择卡。只回复视频编号时仍会询问这两项。
- 没有聊天表单的 Mac 桌面可使用同一个原生设置窗口，支持常用拍数、自定义拍数和可编辑的剪映草稿；取消会停止。
- 上次任务的偏好仅作为建议。本次已明确的设置跳过对应问题。

# 0.7.7-beta.1

- 将启动说明与后续剪辑手册分开。触发后首先打开文件夹选择器，本机桌面需要权限时直接请求展示窗口。
- 系统窗口不可用时，返回可直接显示为选择卡的文件夹选项。优先提供上次选的目录和下载位置下带“网球”或“tennis”的素材目录，也可浏览其他位置。只有用户选好文件夹后才读取候选视频。
- 聊天卡片由客户端展示。只有文字交互时，可以回复编号。助手加载与授权耗时取决于客户端。

# 0.7.6-beta.1

- 说“剪网球”后先选素材文件夹。有文件夹选择器时直接打开；没有窗口时，在聊天里选“下载”“桌面”或上次的文件夹。
- 选好文件夹后才显示里面的视频。候选列出文件名、大小、添加时间和时长，可以点选或回复编号。下次使用时，上次的文件夹可再次点选。
- 已明确指定素材文件夹或视频的请求直接接续相应步骤。主动取消会结束选片。

# 0.7.5-beta.1

输入“剪网球”“网球剪辑”或“tenniscut”后，助手直接在聊天里列出候选，回复编号即可选片。首次使用会在常用位置查找名字带“网球”或“tennis”的视频和素材文件夹，找到后显示前四个视频。指定素材项目时仅查看该项目。首次找不到时给位置选项。

需要系统窗口仍可以说“打开选片窗口”。旧入口遇到窗口连接错误时，同一次调用返回聊天选项。主动取消则结束选片。

# 0.7.4-beta.1

- 新聊天只发“剪网球”“网球剪辑”或“tenniscut”就能开始选片，也可以说“帮我剪网球视频，留下长回合”。在网球剪辑对话中可接续“开始吧”“第二个，留八拍”。
- 系统选片窗口失败时自动切换到聊天选片。初次使用提供常用位置，可按名称逐级浏览；换聊天时可从上次使用的素材文件夹继续选片。
- 支持用一句话选视频并确认剪辑设置，例如“第二个，按推荐剪”（双方合计至少 8 拍，仅视频）。
- 第一次用也能说“帮我找找”或给一段文件名。助手会从常用素材位置和下一层文件夹列出可能的视频，供你确认。还没安装免费剪辑工具时，可以先选素材，再由助手协助安装。

# 0.7.3-beta.1

- 在本机 Mac 上输入 `tenniscut` 会直接打开系统选片窗口。可选一个或多个视频，也可选文件夹，窗口会等待选择或取消。
- 直接选中视频后进入剪辑设置。选文件夹时，候选列表显示文件名、大小、添加到当前文件夹的时间和时长。读取时长有时间限制，缺失的字段会标明。
- 视频编号和剪辑设置以普通文字留在聊天中，选择卡收起后仍可回复。Windows、Linux 和其他支持的宿主可分别打开文件或目录选择器，也可粘贴本机路径。
- 已在 macOS Codex 的原生选片窗口选中一个文件夹，并取得其中视频的添加时间与时长。WorkBuddy 和其他平台的窗口交互仍待实机验证。

# 0.7.2-beta.1

The first full-court overview can now use verified source keyframes at up to 0.5 fps. It checks each sampling slot and source timestamp, reuses compatible existing caches and falls back to ordinary decoding when coverage is insufficient. Review and export use the original media. The fast path requires only the existing FFmpeg and ffprobe tools.

A local five-minute 1080p HEVC sample produced 75 frames and four sheets at 0.25 fps. Fresh extraction in alternating order took 26.125, 4.041, 4.015 and 26.781 seconds (ordinary, fast, fast, ordinary). The selected keyframes matched full decoding of those same source timestamps in all 75 JPEG hashes. Sampling times differed from the ordinary overview by up to 0.468 seconds. These measurements cover extraction and sheet creation with an existing tool installation and warm OS disk cache. End-to-end time and the effect on rally selection have yet to be measured.

# 0.7.1-beta.1

- Added bounded Jianying draft-root discovery: explicit user root, revalidated saved location, then OS-specific Jianying candidates. The macOS candidate was located successfully in a read-only local check; no private draft content is distributed.
- Missing, denied, ambiguous and unverified directory outcomes are reported separately. A temporary write probe is opt-in; shared indexes and existing drafts are never edited by discovery.
- Added explicit verified-root memory, separate from intake preferences. Automatic generation uses one verified writable root or stops with actionable discovery instructions; export-only fallback requires an explicit destination.
- Draft receipts distinguish generated files from placement in a verified root. Neither claims app registration or successful playback. The workflow now checks the configured app location before asking the user, and calls for opening/playback acceptance with available host tools.
- Added regression tests for discovery, write denial, stale saved paths, ambiguity, explicit-path failure, preservation of existing files and automatic-generation receipts.

This update does not add automatic GUI control or prove compatibility with every Jianying version. WorkBuddy end-to-end operation and target-app opening/playback remain unverified. It does not change rally-recognition logic or performance claims. MIT License, copyright 2026 YE BO.

Previous release notes follow.

# 0.7.0-beta.1

This Beta supports fixed-camera tennis footage through a local agent workflow. It exports MP4 highlights, a per-contact evidence ledger, export manifests and CSV time maps, with optional experimental Jianying draft output. Original resolution, normal speed and source sound remain the defaults.

## Changes

- New tasks ask only minimum contacts and whether to generate a Jianying draft. The old asking-frequency preference cannot suppress these questions. Explicit natural-language answers are not asked again.
- Folder intake reads metadata only. `session.py inspect --intake-only` defers dependency discovery until after choices are displayed.
- The skill's launcher prompt now matches the two-question flow.
- Jianying CLI errors now report the original problem as JSON rather than failing again because `sys` was undefined. Regression coverage includes an unwritable draft folder.
- MIT License, copyright 2026 YE BO.
- Added WorkBuddy local-import guidance and an explicit unverified status. GitHub publication is separate from WorkBuddy marketplace submission; model behavior, permissions and interaction controls vary by host.
- The default install archive excludes the paused HTML review experiment. The separate development archive retains its source and tests.

## Validation and limits

The development Python suite ran 93 tests: 92 passed and one optional localhost HTTP test was skipped. Real FFmpeg integration tests were enabled, including timestamps, frame counts, audio alignment, export and incremental cache reuse. These tests do not measure tennis-recognition accuracy.

A new project generated 75 overview frames across a five-minute fixed-camera window and 64 dense review frames around one positive candidate. Neither source-frame nor encoded-segment cache was imported. It exported a 27-second 1080p original-audio clip with zero render cache hits; full decode and two output boundary images were checked. Total wall time was 266.551 seconds. The source was familiar, the tool environment was already installed and the operating-system disk cache was not cleared. Selection was not exhaustive across the five-minute window. This is a pipeline smoke test, not a full five-minute selection benchmark, clean-machine test, independent accuracy study, or proof that a new 27-minute video finishes in 33 minutes.

A second source was inspected without imported caches, but overview images showed repeated camera tracking/panning. It was not treated as a fixed-camera speed benchmark and no count/export claim was made.

Known remaining validation: independent human-labeled footage for precision, recall and wrong rally merges; a full-length fixed-camera run without prior analysis caches; clean-machine installation; real folder-picker acceptance across clients/platforms; and opening/playing/editing generated drafts in the target Jianying version. Current empirical environment is macOS. Screenshot analysis can still be wrong even when evidence-format checks pass, and conservative exclusions can miss qualifying rallies.

Original footage, screenshots, analysis projects, output clips and machine-specific logs are private and excluded from both release archives. No GitHub publication has been performed by preparing this release.
