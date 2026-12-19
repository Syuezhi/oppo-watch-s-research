# 云端路线 — OHealth Cloud
**简体中文 | [English](cloud.md)**
2026-12-19 补记。本仓库其他页讲的都是「本地通路」：OHealth 与手表之间的私有协议，锁在 signature 上。这一页讲另一条路：**OHealth 自己会把数据传到它的云端**，那条路要的是账号，不是协议。
---
## 1. 云端是什么
OHealth 会把步数、心率、睡眠等同步到 `sport.health.heytapmobi.com`。App 用账号 token 加一组写死在 APK 里的签名常量请求它。
- 登录：欢太账号（手机验证码 + 可选二次验证；或者从已登录 App 的私有文件读 token，要 root）
- 请求签名：HMAC-SHA256，密钥是 XXTEA 解密后的 httpSecret；细节见 `cloud/oppo_sign.py` 文件头
- 返回：JSON，按指标分页
---
## 2. 我们验证了什么
2026-12-19，本人账号，7 天窗口：
| 项 | 值 |
|----|-----|
| 有数据的指标 | 25 个 |
| 行数 | 10603 |
| 有数据的 | heart_rate、heart_rate_detail、blood_oxygen、blood_oxygen_detail、sleep、sleep_status、steps、steps_detail、stress_detail、sedentary、sunshine、app_usage、weight、breath_rate、sport_goal、insight … |
| 0 条 | cardiovascular、atrial_fibril、ecg、hearing、physiological_cycle、ovulation、exercise_intensity、sport_stat、sport_record、snore_* … |
| 报错 | wrist_temperature → 23103；hrv → NoneType；physical_mental → None |
---
## 3. 怎么自己跑
见 `cloud/README.zh-CN.md`：登录 → `auth.json` → 注册 MCP（stdio）→ 4 个工具（`cloud_sync` / `cloud_query` / `cloud_analyze` / `cloud_status`）。
---
## 4. 留白
- `sport_file` 需要 App 运行时生成的 `encryptKeyEnc`，没做
- 云端接口非官方，随 App 版本可能变（签名常量也跟着变）
- 只读本人账号，只读
