# 视频解析与下载验收记录

2026-12-31，北京时间。本机测试地址为 http://127.0.0.1:8000/ ，由 FastAPI 托管生产构建。
使用项目 Python 3.12 虚拟环境、yt-dlp 2026.06.09、系统 FFmpeg 与 Node.js 22。
使用公开样例，未读取浏览器账号或配置个人 Cookie。

## 实测结果

| 平台 | 样例 | 解析与下载结果 |
| --- | --- | --- |
| YouTube | jNQXAC9IVRw | 320×240，H.264 + AAC，勾选官方字幕后另有英文 mov_text 字幕轨 |
| B 站 | BV1yU546xEqg | 640×360、852×480，分段下载后合并音视频 |
| 抖音 | 6961737553342991651 | 原流解析为 1080×1920，转码得到 360×640、480×854 |
| TikTok | @hankgreen1 的 7047596209028074758 | 576×1024，音视频正常。另一条样例被限制访问 |
| X | CTVJLaidlaw 的 1600649710662213632/video/1 | 720×1280，独立 HLS 音轨合并成功 |
| Twitch | FaintLightGullWholeWheat | 1920×1080，未提供编码名称也能正确选择 |
| Vimeo | 76979871 | 公开播放器返回 720P 等格式，下载阶段 yt-dlp 报告 DRM 保护，未保存 |
| Instagram | Chunk8-jurw 等 5 条 | 匿名请求提示登录或访问受限，未取得可下载格式 |
| 小红书 | 6411cf99000000001300b6d9 等 2 条 | 请求跳至登录错误页，无可下载视频流 |
| MDN 公开 MP4 | cc0-videos/flower.mp4 | 默认选择及指定格式均成功，960×540，浏览器保存通过 |

通过表示至少有对应样例跑通，平台的其他链接仍可能受地区、权限、视频状态或网络影响。
未测试付费内容、受保护内容的解密或登录账号下载。自动字幕完成单元测试，实际嵌入验证用的是官方字幕。

## 验收方法

- 在浏览器验证首页、登录说明弹窗、链接校验、分享文本、换链接、清晰度选择、重试、
  任务锁定与解锁、空结果、字幕和下载入口。生产构建中的 JS 文件返回 text/javascript。
- 调用分析、创建任务、查询进度和文件接口，对比下载响应与磁盘文件。
  对上表中成功的 9 个样例文件（含不同分辨率）用 FFprobe 检查轨道并用 FFmpeg 完整解码音视频。
- 浏览器保存的 flower-flower.mp4 与服务端样例的 SHA-256 一致。
- 88 项后端测试、24 项前端测试及生产构建均通过。两个 httpx 弃用警告来自测试客户端。

## 离线回归

从仓库根目录在 PowerShell 中执行。独立临时目录避免本机默认 pytest 缓存目录权限冲突。

```powershell
$env:PYTHONUTF8 = "1"
Set-Location backend
$temp = "../.runtime/pytest-$([guid]::NewGuid().ToString('N'))"
.\.venv\Scripts\python.exe -m pytest -q --basetemp=$temp
Set-Location ../frontend
npm.cmd test
npm.cmd run build
Set-Location ..
```

## 手动复测

进入首页，输入 `https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4`，
选择“解析视频”后点击“立即下载”。任务结束后点击“立即保存到本地设备”。
下载中输入和清晰度控件应锁定，完成后应可编辑。切换链接后旧的保存入口应消失。

任务状态存放在服务进程内，重启后原任务链接失效。已生成的媒体文件仍保存在项目的
`downloads` 目录中。
