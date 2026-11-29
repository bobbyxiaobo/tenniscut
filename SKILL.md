---
name: tenniscut
description: 用户单独输入“剪网球”“网球剪辑”或“tenniscut”即启动选片：先选素材文件夹，再从其中选视频。也适用于“帮我剪网球视频”“把昨天打球的视频里长回合留下”“来个网球集锦”、筛多拍对拉或按时间改剪；在网球剪辑对话中接续“开始吧”“第二个，留八拍”。TennisCut / teniscut. Edit fixed-camera tennis rally footage into local highlights by combined racket contacts, with optional Jianying draft.
---

# TennisCut

## 启动

用户只发「tenniscut」「剪网球」「网球剪辑」，直接选素材文件夹。在已明确的网球剪辑对话中，「开始吧」和常见拼写 Teniscut 也适用。单纯询问使用方法时回答问题。

1. **第一项操作就是打开文件夹选择器。** 宿主有目录选择控件时直接调用。在本机桌面用已安装技能目录的绝对路径运行 `python3 -B <skill>/scripts/select_source.py start`。Codex 的桌面命令若需要展示系统窗口，首次调用就使用 `sandbox_permissions=require_escalated` 和用途「打开网球素材文件夹选择器」。短暂等待后保留同一进程，弹窗期间等待选择或取消。无需先查版本、搜索仓库、探测工具或读取剪辑技术说明。
2. **返回 `select_location` 就显示真正的选择卡。** 已知宿主不能打开窗口时直接用 `start --chat`；挂载项目加 `--workspace DIR`。脚本已返回 `folder_question` 时直接调用宿主的选择工具。Codex 有 `functions.request_user_input_async` 时，传 `{"questions":[folder_question]}`，等用户点击；WorkBuddy 用实际可用的交互表单。普通 Markdown 列表不会变成按钮。仅在宿主确实没有表单时，用返回的编号列表供回复。根据 `folder_choices` 将按钮对应到真实目录。用户选「其他位置」时，用同一选择工具展示返回的其余 `folders` 和 `locations`，按宿主上限分组。选文件夹后才用 `browse DIR`。已确认取消就结束。
3. **选好文件夹才选视频。** 展示该目录内的文件名、大小、添加时间和时长，优先给可点选项并保留编号。视频可以多选；「换位置」回到文件夹步骤。用户已经给出目录就直接列视频，给了明确文件就直接进入设置。已说明的拍数和草稿要求一并沿用。
4. 只问未回答的设置：双方合计至少几拍（默认 8）及是否另外生成剪映草稿（默认否）。可一次回复「第二个，按推荐剪」确认已展示的推荐设置。素材和设置齐备后，按[剪辑流程](references/editing-workflow.md)处理、复核及导出。修正已有成片时直接用该流程和原项目。

文件夹权限、搜索和选片边界见[选片说明](references/source-selection.md)，在相应问题出现时再读。
