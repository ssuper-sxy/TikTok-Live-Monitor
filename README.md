# TikTok Live Monitor

免费开源的 TikTok 公开直播间监控脚本。连接正在直播的房间，实时查看在线人数，以及评论、点赞、礼物、关注、分享和进入事件。

不需要登录，不读取私信、密码或账号后台。只处理直播间里公开播出的互动。

English: a small command-line monitor for a public TikTok LIVE room. It prints the viewer count and public interactions, and can write a JSONL event log plus a JSON summary.

## 能看到什么

| 终端标记 | 含义 |
| --- | --- |
| 在线 | TikTok 展示的当前在线人数，并记录本场峰值 |
| 评论 | 公屏评论 |
| 点赞 | 这一批点赞数量，以及房间累计点赞 |
| 礼物 | 连击结束后的最终数量和标价钻石 |
| 关注 | 关注主播 |
| 分享 | 分享直播间 |
| 进入 | 进入直播间的事件。TikTok 不会为每一位观众都发送，所以不能把它当成在线人数 |

点赞会被合并发送，繁忙房间还会丢弃一部分，所以“本场计入”不是精确的点击次数。礼物钻石是礼物标价，不是主播实际收入。

## 环境

- Python 3.10 或更高版本
- 能访问 TikTok 的公开直播页面，以及 TikTokLive 使用的签名服务
- 网络受限时，可以用你自己的 HTTP 或 SOCKS 代理

## 安装

源码在 `src/tiktok_live_monitor`。

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
```

`pip install -e .` 会安装依赖，并让 `python -m tiktok_live_monitor` 和 `tiktok-live-monitor` 都能用。只装依赖、不安装本项目时，先设置：

```powershell
pip install -r requirements.txt
$env:PYTHONPATH = "src"
```

## 用法

用户名、`@用户名` 和直播链接都可以：

```powershell
python -m tiktok_live_monitor tiktok
python -m tiktok_live_monitor @tiktok
python -m tiktok_live_monitor https://www.tiktok.com/@tiktok/live
```

未开播时持续等待，并把事件和结束统计写到本地文件：

```powershell
python -m tiktok_live_monitor tiktok --wait --log events.jsonl --summary summary.json
```

只保留在线人数和统计，不把每条评论打到终端（日志仍会记录）：

```powershell
python -m tiktok_live_monitor tiktok --quiet --log events.jsonl
```

常用参数：

```text
--wait                 未开播或断开后继续等待下一次开播
--interval 30          等待和重连间隔，最少 5 秒
--stats-every 60       每隔多少秒打印一次统计，0 表示只在结束时打印
--no-likes             终端不打印点赞。进入事件很多时可用 --no-joins
--quiet                只打印在线人数、统计和错误
--log events.jsonl     追加写入 JSONL
--summary summary.json 结束时写入本场统计
--proxy http://127.0.0.1:7890
--sign-api-key KEY     可选，也可用环境变量 TIKTOK_SIGN_API_KEY
```

按 `Ctrl+C` 结束。退出码 `0` 表示这场直播正常结束，`2` 表示账号不存在或不能开播，`3` 表示当前没在直播，`4` 表示连接被拒绝，`130` 表示手动中断。

## 输出示例

```text
[15:21:01] 信息 已连接 @tiktok，房间 7123456789012345678
[15:21:02] 在线 1,284 人（峰值 1,284）
[15:21:08] 评论 Alice (@alice): hello
[15:21:11] 礼物 Bob (@bob) 送出 5 × Rose（5 钻石）
[15:21:14] 关注 Dana (@dana) 关注了主播
[15:22:01] 统计 本场统计
```

JSONL 里每行一个事件，`type` 可能是 `connect`、`viewers`、`comment`、`like`、`gift`、`follow`、`share`、`join`、`live_end` 或 `disconnect`。连击中的中间礼物不会写入，只记录连击结束的那一次。

## 代理和签名额度

`--proxy` 会同时用于访问 TikTok 的网页请求和直播 WebSocket。请使用 `http://`、`socks5://` 或 `socks4://`。签名请求不走这个参数，它跟随系统的 `HTTPS_PROXY` 或 `ALL_PROXY`。

默认使用 TikTokLive 自带的公共签名服务，有免费额度，也可能限流。自备密钥时：

```powershell
$env:TIKTOK_SIGN_API_KEY = "your-key"
python -m tiktok_live_monitor tiktok
```

## 说明

这是非官方工具，底层使用 [TikTokLive](https://github.com/isaackogan/TikTokLive) 读取公开直播 WebSocket。TikTok 的页面和协议会变化，连接可能失败或短暂不可用。请只监控你有权观看的公开直播，并遵守 TikTok 的服务条款和当地法律。不要把脚本用于骚扰、批量采集或干扰平台。

直播正常结束、主播未开播，或网络中断时，脚本会给出对应提示。加上 `--wait` 后，它会按间隔重新检查，而不是立刻反复连接。

## 开发自测

统计和用户名解析不需要联网：

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

## 许可证

本仓库的原创代码使用 [MIT License](LICENSE)。

运行依赖 TikTokLive，该库使用它自己的许可证（当前为 Modified AGPL-3.0），源码不包含在本仓库中。把本程序和该库一起分发时，需要同时遵守 TikTokLive 的许可证。
