# 复现指南 —— 从 APK 到结论
**简体中文 | [English](reproduce.md)**
本仓库每一条结论，都能在一台装着 OHealth 的手机上重新走一遍。这页写的就是怎么走：用了什么工具、哪几条命令、每一步该看到什么。
不含 APK、反编译源码、密钥或设备地址。
---
## 0. 环境
| 项 | 值 |
|----|----|
| 手机 | OPPO / ColorOS 设备 |
| 手表 | OPPO Watch S（OWWE262），已配对、已连接（经典蓝牙） |
| OHealth | `com.heytap.health` v1.0.3 —— 单个 base.apk，无 split，**17 个 dex**，约 139 MB |
| 特权 | Shizuku shell（uid 2000）—— 全程不需要 root |
| 反汇编 | **baksmali 2.5.2**（dexlib2 2.5.2 / util 2.5.2 / guava 27.1-android / jcommander 1.64），Java 17，Ubuntu/proot |
| jadx | 试过，在这台手机上 OOM，没跑出来；全部分析都走 baksmali |
OHealth 版本不同，数字会差（dex 数、调用点数都会变）。下文每处都写出「当时看到多少」。
---
## 1. 取 APK
```sh
adb shell pm path com.heytap.health
# package:/data/app/~~<随机串>/com.heytap.health-<随机串>/base.apk

adb pull /data/app/~~<随机串>/com.heytap.health-<随机串>/base.apk ohealth.apk
```
用 Shizuku shell 同理：`pm path`，再把那个文件 `cp` 到 /sdcard。
---
## 2. 拆 dex
```sh
unzip -o ohealth.apk 'classes*.dex' -d dexdir/
unzip -o ohealth.apk 'lib/arm64-v8a/*.so' -d libs/
ls dexdir/classes*.dex | wc -l        # 17
```
`unzip -l ohealth.apk` 的裁剪版（dex 清单 + native 库清单）在 `research/evidence/scan1_output.txt`。
---
## 3. baksmali 反汇编
```sh
mkdir -p smali
for f in dexdir/classes*.dex; do
  n=$(basename "$f" .dex)
  java -jar baksmali.jar d "$f" -o "smali/$n"
done
```
---
## 4. 跨 dex 扫描
`research/scripts/dex_scan.py`：
```sh
python3 research/scripts/dex_scan.py smali 'sendMsg'
# hits: 55   files: …
```
当时得到的几个数：
| 找什么 | pattern | 结果 |
|--------|---------|------|
| `BTClient.sendMsg` 调用点 | `sendMsg` | 55 处 |
| 接收侧处理器 | 路径 `sporthealth/receive` | 191 个文件 |
| `MessageEvent` 构造点（classes12） | `MessageEvent;-><init>` | 63 处 |
| `MsgType.create` 注册 | `MsgType;->create` | 42 条 |
### 寄存器回溯
`research/scripts/smali_regtrack.py`：从 invoke 行往回走，找到每个参数寄存器最近的一次赋值——const、move、move-result（钻到被调方法里看它 return 什么）、sget（字段声明上有字面值才算）。解不出来就记 `?`。
```sh
python3 research/scripts/smali_regtrack.py smali/classes12 \
    --call 'MessageEvent;-><init>(II[B)V' --args 1,2
# com/…/DataSyncRepository.smali:1455  …  0x5  0xe5

python3 research/scripts/smali_regtrack.py smali/classes12 \
    --call 'MsgProcessor$MsgType;->create(II)' --args 0,1
```
`--args` 是 invoke 寄存器列表里的下标：`MessageEvent.<init>` 是实例方法，0 号是 this，所以 svc、cmd 是 1、2。

在 classes12 上重跑：`MessageEvent` 构造点 80 处（其中 67 处两个参数都解出），`MsgType.create` 47 处。`protocol-tables.*` 里的表（63 / 42）是先前一版脚本按更紧的口径筛的；差的那几条，是那版排掉、或这一版还解析不出来的。

---
## 5. 验权限（signature）
```sh
dumpsys package com.heytap.health | grep -A2 'com.oplus.wearable.linkservice.WearableServer'
```
```
… com.heytap.health/com.oplus.wearable.linkservice.WearableServer (…)
    permission com.heytap.wearable.linkservice.permission.WEARABLE
    Action: "com.heytap.wearable.linkservice.action.WEARABLE"
```
```sh
dumpsys package com.heytap.health | grep -A3 'Permission \[com.heytap.wearable.linkservice.permission.WEARABLE\]'
```
```
  Permission [com.heytap.wearable.linkservice.permission.WEARABLE] (…):
    sourcePackage=com.heytap.health
    uid=… gids=[] type=0 prot=signature
```
**`prot=signature` 这一行，就是「第三方 App 绑不上」的证据。**
顺手看 Health Connect：
```sh
dumpsys package com.heytap.health | grep -c 'android.permission.health\.'   # 0
```
---
## 6. 动态实验（只观察）
```sh
adb shell logcat -c
adb shell am broadcast --include-stopped-packages -a com.heytap.health.action_data_refresh
adb shell logcat -d | grep -E 'MedalSecret|SportHealthDataAPI|BTClient|sendMsg'
```
当时看到的顺序：`DFJ.MedalSecret … medal_check_DailyStepMedal` → `SportHealthDataAPI: readSportHealthData table:1002` → 之后**没有** BT / sendMsg 活动。
五个广播的完整结果在 `docs/experiments.zh-CN.md`。
---
## 7. 证据文件
| 文件 | 是什么 |
|------|--------|
| `research/evidence/scan1_output.txt` | `unzip -l ohealth.apk` 的裁剪：dex 与 native 库清单（80 行） |
| `research/evidence/uuid_ctx_ALL.txt` | classes3 / 12 / 13 字符串池里 UUID 形状的串（含上下文）—— 用来确认哪些是标准 GATT、哪些是厂商私有 |
| `research/scripts/dex_scan.py` | 第 4 步的扫描脚本 |
---
## 8. 坑
- `/data/app/~~<随机串>/` 每次装更新都会变，别抄旧路径，重新 `pm path`。
- `am broadcast` 不加 `--include-stopped-packages`，停在 stopped 的应用收不到。
- logcat 先 `-c` 清再 `-d` dump；OHealth 有些日志受 release 开关控制 ——「日志是空的」不能当证据，要看下游副作用（provider 读盘、BT 活动）。
- `dumpsys` 里权限有两处：组件那行只列权限名，`Permission [...]` 那节才有 `prot=`。
- jadx 在手机上会 OOM（试过），别硬跑。
- OHealth 版本不同，结论可能变 —— 文里的「所测设备」都指 v1.0.3 这台。
