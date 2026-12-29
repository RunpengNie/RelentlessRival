# RelentlessImmortal (RI) — Match review / 每局复盘

[English](#english) · [简体中文](#简体中文) · [Multiplayer / 联机取证](#ri-multiplayer)

## English

Start each match manually. No automated match runner is required. Use the recording to see what happened and the script log to see what the AI ordered.

Example: [RI’s Arena 1v1 loss, with the build and training timeline](RI-0.0.2-map-review.md#arena-duel) (in Chinese). Compare requests with the final statistics; a queued unit is not a completed unit.

1. **Enable logging before launching on Steam.** Append `LOGSYSTEMS=AIScript VERBOSELOGGING CONSTANTLOGGING` to the game's launch options, preserving case and existing options. The first two enable AI logging; the third flushes the log while the client runs, so you need not exit between matches. Remove these options when finished, as verbose logs can be large. See [AIRef](https://airef.github.io/commands/commands-details.html#up-log-data).
2. **Check Record Game in the skirmish lobby every time.** Only the player controls the [recording option](https://forums.ageofempires.com/t/how-to-find-recordings-aoe2-de/111546). After the match, open **Single Player → Load Game → Replays**, find the new `.aoe2record` file and back it up using **Open Saved Games Folder**. Keep the game build, map, seed and result with the recording. Patches can affect replay compatibility. See the [official replay guide](https://support.ageofempires.com/hc/en-us/articles/9897722830100-Age-II-DE-Replays-on-PC).
3. **Check the start marker.** Look for `RI:P1:START` in the current `MainLog.txt` under `%USERPROFILE%\Games\Age of Empires 2 DE\logs`. For other RI players, substitute their slot numbers. Use `SEC` to match [events](RI-rule-reference.md#events) to the game clock. If the marker is missing, keep the recording and check the enabled mod and launch options.

## 简体中文

**手动开局，不需要自动对战工具。** 录像用于回看实际结果，脚本日志用于查看 AI 下过哪些命令。

示例：[RI 竞技场单挑败局与建造、训练时间线](RI-0.0.2-map-review.md#arena-duel)。把请求和结算对照起来，排队不等于已经出兵。

1. **Steam 版在首次启动前设置日志。** 在游戏属性的启动选项中追加 `LOGSYSTEMS=AIScript VERBOSELOGGING CONSTANTLOGGING`，区分大小写，保留已有选项。前两项启用 AI 日志，第三项让客户端持续写入，不必每局退出游戏。详细日志可能较大，不再需要时移除这三项。参见 [AIRef](https://airef.github.io/commands/commands-details.html#up-log-data)。
2. **每局检查「记录游戏 / Record Game」已勾选。** 遭遇战大厅的[记录选项](https://forums.ageofempires.com/t/how-to-find-recordings-aoe2-de/111546)由玩家控制，AI 无法强制启用。正常结束后打开「单人 → 载入游戏 → 录像」，核对新增的 `.aoe2record`，通过「打开存档文件夹」备份。保留对应的游戏构建号、地图、种子和结果；补丁升级可能影响旧录像播放。参见[官方录像说明](https://support.ageofempires.com/hc/en-us/articles/9897722830100-Age-II-DE-Replays-on-PC)。
3. **确认开局标记。** 在 `%USERPROFILE%\Games\Age of Empires 2 DE\logs` 下本次启动的 `MainLog.txt` 中查找 `RI:P1:START`。检查其他 RI 时，把 `1` 换成对应槽号。用 `SEC` 把[日志事件](RI-rule-reference.md#events)与游戏时钟对齐。若找不到标记，先保留录像，再检查模组和启动选项。

<a id="ri-multiplayer"></a>

## RI multiplayer / RI 多人失同步取证

Enable the logging options above on **both PCs** before launching. With everyone's consent, run this in PowerShell in a writable local folder while in the lobby. It shows and saves only new RI markers from the latest `MainLog.txt`. Stop with `Ctrl+C` and restart it after relaunching the client. A guest log can stop reporting AI events early. No marker does not prove the AI did not act.

**主机和非主机**都在启动游戏前设置上面的日志选项。经玩家同意，在大厅中各自在可写的本地目录打开 PowerShell，执行下列命令。它只显示并保存最新 `MainLog.txt` 里新增的 RI 标记，`Ctrl+C` 停止。重启游戏后要重新运行。非主机可能只记录开局事件，缺少标记不代表 AI 没有下令。

```powershell
$logs = Join-Path $env:USERPROFILE 'Games\Age of Empires 2 DE\logs'
$log = Get-ChildItem -Path "$logs\*\MainLog.txt" -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $log) { throw 'No MainLog.txt found' }
$log.FullName
$out = 'ri-{0:yyyyMMdd-HHmmss}.txt' -f (Get-Date)
Get-Content -LiteralPath $log.FullName -Tail 0 -Wait |
    Where-Object { $_ -cmatch '^RI:(?:P[1-8]:[A-Z]+|[A-Z]+=-?[0-9]+)$' } |
    Tee-Object -FilePath $out
```

**Before restoring or starting another game**, back up the current `.aoe2record` from the profile's `savegame` folder even after a normal finish. `rec.aoe2record` can be overwritten. Keep each PC's new `logs\*-p*-sync.txt` with the recording and match sync files by session number and world time, not PC time. Keep the recordings private and share only what is needed.

**开下一局或续局前先备份，正常结算也一样。** 两端分别保存游戏账号 `savegame` 下本局的 `.aoe2record` 和新生成的 `logs\*-p*-sync.txt`，每局单独存放。`rec.aoe2record` 可能被下一局覆盖。按文件名前的对局编号及 `AiSync.worldtime` 配对，不按两台电脑的系统时间配对。`sync.txt` 不是实时日志。排查回援时要保留 `RI:P槽号:RECALL` 后的 `SEC/GROUP/X/Y`；人数为零不等于已下达有效指令。录像可能包含聊天，先保留在本地，按需分享。

For formation issues, track new `Bug 97786` lines in `Main.txt` alongside `MainLog.txt`. Record when they appear and the player slot. This is a group merge safeguard, not a desync report.

排查编队时，另查 `MainLog.txt` 同目录下 `Main.txt` 新增的 `Bug 97786`，记录发现时间和席位。这是[编队合并保护](research.md#ri-bf-mp)，不是失同步报告。
