# OHealth Cloud MCP
**English | [简体中文](README.zh-CN.md)**
Read your own OHealth cloud data: SMS login → token → signed requests → sqlite → MCP tools.
> Own account only. Not an official OPPO API; the server-side shape can change with app versions.
> Code from [foxlesbiao/oppo-health-cloud-mcp](https://github.com/foxlesbiao/oppo-health-cloud-mcp) (MIT, see `LICENSE`), brought here after we ran it end to end.
---
## Files
| File | What |
|------|------|
| `cloud_mcp.py` | MCP server (stdio) + signing + sqlite cache |
| `oppo_login.py` | phone-code login (optional second factor) → health token → auth.json |
| `oppo_sign.py` | signing helper |
---
## Install
```sh
python3 -m venv .venv
.venv/bin/pip install -i https://pypi.org/simple 'mcp<2' requests pycryptodome
```
Pin `mcp<2`: 2.x renamed FastMCP, and `cloud_mcp.py` uses the 1.x API.
---
## Login
```sh
.venv/bin/python oppo_login.py login
```
Prompts: phone number → SMS code → (if the server asks) account password / last 6 digits of ID.
Writes `auth.json` (0600): `token`, `token_auth_id`, `ssoid`, `access_token_exp`, `sdk_device_id`.
Alternative: read accessToken/deviceId from the logged-in OHealth app's private files (needs root) — see the upstream auth guide.
---
## Register as MCP (stdio)
```json
{
  "mcpServers": {
    "oppo_health_cloud": {
      "command": "/path/to/.venv/bin/python",
      "args": ["/path/to/cloud_mcp.py"],
      "env": {
        "OPPO_HEALTH_AUTH_FILE": "/path/to/auth.json",
        "OPPO_HEALTH_CACHE_DB": "/path/to/cloud_cache.db"
      }
    }
  }
}
```
---
## Tools
| Tool | Does |
|------|------|
| `cloud_sync(metric, days=7)` | pull a metric, write sqlite |
| `cloud_query(metric, date)` | query local cache |
| `cloud_analyze(days=7)` | period summary |
| `cloud_status()` | self-check |
Metric names live in `cloud_mcp.py` → `ENDPOINTS` (`heart_rate`, `blood_oxygen`, `sleep`, `steps`, `weight`, `stress`, `hrv`, … 60+).
---
## What we saw (2026-12-19)
7-day window: **25 metrics with data, 10603 rows**.
- With data: heart_rate 1736 / heart_rate_detail 1872 / blood_oxygen 1235 / blood_oxygen_detail 1476 / sleep 217 / sleep_status 1982 / steps 1049 / steps_detail 1076 / stress_detail 176 / sedentary 29 / sunshine 43 / app_usage 217 / weight 6 / breath_rate 10 / sport_goal 8 / insight 1 …
- Empty: cardiovascular, atrial_fibril, ecg, hearing, physiological_cycle, ovulation, exercise_intensity, sport_stat, sport_record, snore_* …
- Errors: `wrist_temperature` → 23103; `hrv` → NoneType; `physical_mental` → None
- To do: `sport_file` needs the app's runtime `encryptKeyEnc`
---
## Cautions
- Do not commit `auth.json` / `cloud_cache.db` (`.gitignore` covers them)
- Token expires at `access_token_exp` → run `oppo_login.py login` again
- Don't share one device-id set across accounts
