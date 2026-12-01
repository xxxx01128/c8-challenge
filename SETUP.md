# SETUP —— 从零到跑通（含真实微信接入）

> 目标：一台干净的机器上，10 分钟内能让 `python pipeline.py` 跑出周报。
> 如果只想看效果，**跳过第 3 节**，用自带样本即可。

## 1. 环境要求

| 项目 | 要求 | 说明 |
|---|---|---|
| Python | 3.9+ | 只用标准库（`json/sqlite3/re/subprocess/urllib/unittest`） |
| 操作系统 | macOS / Linux / Windows | Windows 用 PowerShell，命令中的 `python` 换成 `py` 亦可 |
| 依赖安装 | **无** | 不需要 pip install，不需要 pytest |
| 网络 | 仅 LLM 模式需要 | 规则模式完全离线 |

验证：

```bash
python --version
python -c "import sqlite3, json, subprocess; print('ok')"
```

## 2. 首次运行（样本数据）

```bash
cd 刘衡慧_C8_demo
python pipeline.py
python query.py --batch demo_questions.txt
python -m unittest discover -s tests -v
```

预期输出（节选）：

```
[bridge] 输入 163 条 → 输出 163 条
[classifier] 标签分布：{'question': 23, ..., 'submission': 26}
[detector] 提交对 20 / 可能 280（覆盖 7%）
[qa] 抽出 23 组问答（高质量 8）
[graph] 节点 240 / 边 370
[reporter] 周报 81 行
[nudger] 预警 {'deadline': 57, ...}
```

`out/` 目录可以随时整个删掉重跑，所有产物都是幂等重建的。

## 3. 接入真实微信群（两种方式）

### 3.1 wechat-cli（推荐）

```bash
# macOS
brew install freestylefly/tap/wechat-cli
wechat-cli init          # 要求微信处于已登录状态，会读取本地 MSG 库
wechat-cli list          # 确认能看到你的群

python wechat_bridge.py --source wechat-cli --group "AI+X 实验班 Elite20｜2026 春季班" \
    --days 7 --anchor now --output out/messages.jsonl
python classifier.py --input out/messages.jsonl --output out/classified.jsonl
```

要点：

- `--anchor now` 表示「最近 7 天」以当前时间为基准（生产用）；`--anchor latest` 以数据最后一条为基准（回放/测试用）。
- 群名必须和微信里显示的一致，包括全角符号。拿不准就先 `--group` 一个短名，看看输出条数是否为 0。
- 首次导出前建议把 `config/group_config.json` 里的 `wechat_id` 换成真实 wxid（`wechat-cli contacts` 可导出）。换不换都能跑，只是 `is_teacher` 判断会退化为按昵称。

### 3.2 直接读 SQLCipher 库（不推荐，仅备用）

```bash
pip install pysqlcipher3
python wechat_bridge.py --source sqlcipher --db "/path/MSG0.db" --key "<key>" \
    --group "AI+X 实验班" --output out/messages.jsonl
```

限制：当前实现只读文本消息；文件/图片在媒体表，需要额外 join（未做）。
**风险提示**：直接读微信库有账号风控风险，能用 wechat-cli 就别用这个。

## 4. 可选：接 LLM 分类

```bash
export WCM_LLM_BASE_URL="https://api.openai.com/v1"   # 或任意兼容端点
export WCM_LLM_API_KEY="sk-..."
export WCM_LLM_MODEL="gpt-4o-mini"
python classifier.py --input out/messages.jsonl --output out/classified.jsonl --use-llm
```

- 任何一步失败（401/超时/返回坏 JSON）都会自动回落规则版，并在结果里写 `llm_error`，不会整批报错。
- 规则版和 LLM 版结果可以并排对比：`out/classified.jsonl` 里的 `engine` 字段标明是谁判的。

## 5. 定时运行（L4 监控）

Windows 计划任务 / cron 都行，本质是定时跑 `watcher.py`：

```bash
# 每小时跑一次，只处理新消息
python watcher.py --raw sample_data/raw_messages.jsonl --interval 3600 --iterations 24
```

Linux crontab 示例：

```
0 * * * * cd /path/to/刘衡慧_C8_demo && python watcher.py >> out/watcher.log 2>&1
```

`out/watcher_state.json` 记录 `last_ts` 与已处理 msg_id，删掉它就等于重新全量处理。

## 6. 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| `未检测到 wechat-cli` | 没装或不在 PATH | 按提示安装；或先用 `--source jsonl` |
| 导出 0 条 | 群名不匹配 / 时间窗太窄 | `wechat-cli list` 核对群名；`--days 0` 试全量 |
| `提交对 0` | 文件名不带挑战 ID | 按 `姓名_C8_xxx` 命名；或改 `config/challenges.json` 的 `file_patterns` |
| `分类全成 social` | 消息里没有意图信号 | 看 `signals` 字段，补充 `classifier.py` 的词表（别忘补测试） |
| 中文在 Windows 控制台乱码 | 终端编码不是 UTF-8 | `chcp 65001`；或 `python -X utf8 ...` |
| 测试报 `ModuleNotFoundError: helpers` | 没在仓库根目录跑 | `cd` 到 `刘衡慧_C8_demo` 再执行 |

## 7. 隐私与合规

- 交付包里的 `sample_data` 是合成数据，不含真实聊天记录；姓名仅为课程同学名单，内容由脚本生成。
- 真实运行时，消息只落本地 SQLite / JSONL，不上传任何服务器。
- 系统默认**不自动发消息**：`nudger.py` 只生成文案，发送动作留给人工确认。
- 媒体文件只保存引用路径，不复制原文件，避免把群里的图片/语音二次扩散。
