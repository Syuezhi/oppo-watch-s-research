# Reproduction Guide — from APK to conclusions
**English | [简体中文](reproduce.zh-CN.md)**
Every claim in this repo can be re-walked on a phone with OHealth installed. This page is the walk: tools, commands, and what you should see at each step.
No APKs, decompiled sources, keys, or device addresses.
---
## 0. Environment
| Item | Value |
|------|-------|
| Phone | OPPO / ColorOS device |
| Watch | OPPO Watch S (OWWE262), paired and connected (Classic Bluetooth) |
| OHealth | `com.heytap.health` v1.0.3 — single base.apk, no splits, **17 dex**, ~139 MB |
| Privilege | Shizuku shell (uid 2000) — no root needed |
| Disassembler | **baksmali 2.5.2** (dexlib2 2.5.2 / util 2.5.2 / guava 27.1-android / jcommander 1.64), Java 17, Ubuntu/proot |
| jadx | Tried: OOM on this phone, produced nothing; all analysis used baksmali |
Numbers differ across OHealth versions (dex count, call-site count). Each step states what we saw at the time.
---
## 1. Get the APK
```sh
adb shell pm path com.heytap.health
# package:/data/app/~~<random>/com.heytap.health-<random>/base.apk

adb pull /data/app/~~<random>/com.heytap.health-<random>/base.apk ohealth.apk
```
With Shizuku shell: `pm path`, then `cp` that file to /sdcard.
---
## 2. Unpack the dex files
```sh
unzip -o ohealth.apk 'classes*.dex' -d dexdir/
unzip -o ohealth.apk 'lib/arm64-v8a/*.so' -d libs/
ls dexdir/classes*.dex | wc -l        # 17
```
A trimmed `unzip -l ohealth.apk` (dex list + native libs) is kept at `research/evidence/scan1_output.txt`.
---
## 3. Disassemble with baksmali
```sh
mkdir -p smali
for f in dexdir/classes*.dex; do
  n=$(basename "$f" .dex)
  java -jar baksmali.jar d "$f" -o "smali/$n"
done
```
---
## 4. Cross-dex scan
`research/scripts/dex_scan.py`:
```sh
python3 research/scripts/dex_scan.py smali 'sendMsg'
# hits: 55   files: ...
```
The numbers we got:
| Looking for | pattern | Result |
|-------------|---------|--------|
| `BTClient.sendMsg` call sites | `sendMsg` | 55 |
| Receive-side handlers | path `sporthealth/receive` | 191 files |
| `MessageEvent` construction sites (classes12) | `MessageEvent;-><init>` | 63 |
| `MsgType.create` registrations | `MsgType;->create` | 42 |
### Register backtracking
`research/scripts/smali_regtrack.py`: from an invoke line it walks backwards to the nearest definition of each argument register — const, move, move-result (dives into the callee to see what it returns), sget (only when the field declaration carries a literal). Anything else is printed as `?`.
```sh
python3 research/scripts/smali_regtrack.py smali/classes12 \
    --call 'MessageEvent;-><init>(II[B)V' --args 1,2
# com/…/DataSyncRepository.smali:1455  …  0x5  0xe5

python3 research/scripts/smali_regtrack.py smali/classes12 \
    --call 'MsgProcessor$MsgType;->create(II)' --args 0,1
```
`--args` indexes the invoke register list: `MessageEvent.<init>` is an instance method, so 0 is `this`; svc and cmd are 1 and 2.

Re-run on classes12: 80 `MessageEvent` construction sites (67 with both arguments resolved), 47 `MsgType.create` calls. The `protocol-tables.*` tables (63 / 42) came from an earlier script with a tighter filter; the difference is what that version excluded or what this one still cannot resolve.

---
## 5. Verify the permission (signature)
```sh
dumpsys package com.heytap.health | grep -A2 'com.oplus.wearable.linkservice.WearableServer'
```
```
... com.heytap.health/com.oplus.wearable.linkservice.WearableServer (...)
    permission com.heytap.wearable.linkservice.permission.WEARABLE
    Action: "com.heytap.wearable.linkservice.action.WEARABLE"
```
```sh
dumpsys package com.heytap.health | grep -A3 'Permission \[com.heytap.wearable.linkservice.permission.WEARABLE\]'
```
```
  Permission [com.heytap.wearable.linkservice.permission.WEARABLE] (...):
    sourcePackage=com.heytap.health
    uid=... gids=[] type=0 prot=signature
```
**The `prot=signature` line is the proof that third-party apps cannot bind.**
Health Connect, for good measure:
```sh
dumpsys package com.heytap.health | grep -c 'android.permission.health\.'   # 0
```
---
## 6. Dynamic experiments (observation only)
```sh
adb shell logcat -c
adb shell am broadcast --include-stopped-packages -a com.heytap.health.action_data_refresh
adb shell logcat -d | grep -E 'MedalSecret|SportHealthDataAPI|BTClient|sendMsg'
```
What we saw, in order: `DFJ.MedalSecret ... medal_check_DailyStepMedal` → `SportHealthDataAPI: readSportHealthData table:1002` → **no** BT / sendMsg activity afterwards.
Full results for the five broadcasts: `docs/experiments.md`.
---
## 7. Evidence files
| File | What it is |
|------|------------|
| `research/evidence/scan1_output.txt` | Trimmed `unzip -l ohealth.apk`: dex + native library listing (80 lines) |
| `research/evidence/uuid_ctx_ALL.txt` | UUID-shaped strings (with context) from the string pools of classes3 / 12 / 13 — used to tell standard GATT UUIDs from vendor-private ones |
| `research/scripts/dex_scan.py` | The scanner from step 4 |
---
## 8. Gotchas
- `/data/app/~~<random>/` changes with every update — don't reuse old paths, run `pm path` again.
- Without `--include-stopped-packages`, an app in stopped state never receives the broadcast.
- `logcat -c` first, then dump with `-d`; some OHealth log lines sit behind release flags — "no log" is not evidence, look at downstream effects (provider reads, BT activity).
- `dumpsys` shows the permission twice: the component line only names it; `prot=` is in the `Permission [...]` section.
- jadx OOMs on-device (we tried); use baksmali.
- Different OHealth version, different answer — "the tested device" everywhere means v1.0.3.
