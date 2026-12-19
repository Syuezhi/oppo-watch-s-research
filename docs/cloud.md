# Cloud route — OHealth Cloud
**English | [简体中文](cloud.zh-CN.md)**
Added 2026-12-19. Everything else in this repo is the local route: the private protocol between OHealth and the watch, locked behind a signature. This page is the other route: **OHealth uploads your data to its own cloud**, and that route needs an account, not the protocol.
---
## 1. What the cloud is
OHealth syncs steps, heart rate, sleep etc. to `sport.health.heytapmobi.com`. The app authenticates with an account token plus a set of signing constants baked into the APK.
- Login: HeyTap account (SMS code + optional second factor; or read the token from the logged-in app's private files, needs root)
- Request signing: HMAC-SHA256, key derived from the httpSecret decrypted with XXTEA — see the header of `cloud/oppo_sign.py`
- Response: JSON, paginated per metric
---
## 2. What we verified
2026-12-19, own account, 7-day window:
| Item | Value |
|------|-------|
| Metrics with data | 25 |
| Rows | 10603 |
| With data | heart_rate, heart_rate_detail, blood_oxygen, blood_oxygen_detail, sleep, sleep_status, steps, steps_detail, stress_detail, sedentary, sunshine, app_usage, weight, breath_rate, sport_goal, insight … |
| Empty | cardiovascular, atrial_fibril, ecg, hearing, physiological_cycle, ovulation, exercise_intensity, sport_stat, sport_record, snore_* … |
| Errors | wrist_temperature → 23103; hrv → NoneType; physical_mental → None |
---
## 3. How to run it
See `cloud/README.md`: login → `auth.json` → register as MCP (stdio) → four tools (`cloud_sync` / `cloud_query` / `cloud_analyze` / `cloud_status`).
---
## 4. Open ends
- `sport_file` needs the app's runtime `encryptKeyEnc` — not implemented
- Not an official API; server-side structure can change with app versions (signing constants too)
- Own account only, read-only
