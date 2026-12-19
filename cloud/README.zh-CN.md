# OHealth 云端 MCP
**简体中文 | [English](README.md)**
把 OHealth 云端的健康数据读出来：短信验证码登录 → 拿 token → 签名调接口 → 存 sqlite → 以 MCP 工具暴露。
> 只能读本人账号。不是 OPPO 官方 API，服务端结构随 App 版本可能变。
> 代码来自 [foxlesbiao/oppo-health-cloud-mcp](https://github.com/foxlesbiao/oppo-health-cloud-mcp)（MIT，见 `LICENSE`），拿回来跑通并记进本仓库。
---
## 文件
| 文件 | 是什么 |
|------|--------|
| `cloud_mcp.py` | MCP server（stdio）+ 签名请求 + sqlite 缓存 |
| `oppo_login.py` | 手机验证码登录（可选二次验证）→ 换健康云 token → 写 auth.json |
| `oppo_sign.py` | 签名辅助 |
---
## 装
```sh
python3 -m venv .venv
.venv/bin/pip install -i https://pypi.org/simple 'mcp<2' requests pycryptodome
```
要 `mcp<2`：2.x 把 FastMCP 改名了，`cloud_mcp.py` 用的是 1.x 的写法。
---
## 登录
```sh
.venv/bin/python oppo_login.py login
```
按提示输入：手机号 → 短信验证码 →（服务端要求时）账号密码或身份证后 6 位。
结果写到 `auth.json`（0600）：`token`、`token_auth_id`、`ssoid`、`access_token_exp`、`sdk_device_id`。
不想走短信登录：也可以从已登录 OHealth App 的私有文件里读 accessToken/deviceId（要 root），见上游仓库的认证手册。
---
## 注册 MCP（stdio）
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
## 工具
| 工具 | 干什么 |
|------|--------|
| `cloud_sync(metric, days=7)` | 拉云端某指标，写 sqlite |
| `cloud_query(metric, date)` | 查本地缓存 |
| `cloud_analyze(days=7)` | 汇总近周期 |
| `cloud_status()` | 自检 |
metric 名字在 `cloud_mcp.py` 的 `ENDPOINTS` 里：`heart_rate`、`blood_oxygen`、`sleep`、`steps`、`weight`、`stress`、`hrv` …（六十多个）。
---
## 我们跑出来的（2026-12-19）
7 天窗口：**25 个指标有数据，10603 行**。
- 有数据：heart_rate 1736 / heart_rate_detail 1872 / blood_oxygen 1235 / blood_oxygen_detail 1476 / sleep 217 / sleep_status 1982 / steps 1049 / steps_detail 1076 / stress_detail 176 / sedentary 29 / sunshine 43 / app_usage 217 / weight 6 / breath_rate 10 / sport_goal 8 / insight 1 …
- 0 条：cardiovascular、atrial_fibril、ecg、hearing、physiological_cycle、ovulation、exercise_intensity、sport_stat、sport_record、snore_* …
- 报错：`wrist_temperature` → 23103（窗口超限）；`hrv` → NoneType；`physical_mental` → None
- 留白：`sport_file` 需要 App 运行时的 `encryptKeyEnc`，没做
---
## 注意
- `auth.json`、`cloud_cache.db` 勿提交（`.gitignore` 已写）
- token 到 `access_token_exp` 过期：重新 `oppo_login.py login`
- 别拿多个账号共用一组 device id
