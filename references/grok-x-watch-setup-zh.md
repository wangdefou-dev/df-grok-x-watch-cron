# Grok X/Twitter 定时监测配置教程（从注册到 Telegram 提醒）

这份教程适合给朋友照着配置。目标是搭一个这样的自动化：

```text
X/Twitter 账号名单
  -> 本地 Grok CLI 定时扫描最近热帖
  -> 过滤浏览量超过阈值的新帖子
  -> 去重
  -> 有结果发 Telegram
  -> 没结果不打扰
```

整个方案基于三件东西：

1. **Grok 会员 / 权限**：让本机 `grok` 命令能联网、能看 X/Twitter 内容。
2. **Grok CLI**：在终端里运行 Grok。
3. **Hermes Agent Cron**：定时执行脚本，并把结果发到 Telegram。

---

## 一、前置条件

### 1. 一台可长期在线的电脑或服务器

推荐：

- macOS 台式机 / Mac mini；
- Linux VPS；
- 一台平时不关机的电脑。

原因：定时任务是在本机跑的，机器关机或断网就不会执行。

### 2. 已安装 Hermes Agent

检查：

```bash
hermes --version
hermes gateway status
hermes cron status
```

理想状态：

```text
Gateway is running
cron jobs will fire automatically
```

如果还没安装 Hermes，先按官方文档安装。官方仓库：<https://github.com/NousResearch/hermes-agent>，文档：<https://hermes-agent.nousresearch.com/docs>。

一键安装脚本（自动装好依赖、克隆仓库、配置 `hermes` 命令）：

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
```

或用 PyPI 包安装：

```bash
pip install hermes-agent && hermes
```

然后至少配置好 Telegram Gateway，这样定时任务才能把提醒发到 Telegram。

### 3. 一个可用的 Grok 账号

你需要一个能使用 Grok 的账号。通常有两条路：

#### 路线 A：xAI / Grok 官方会员

适合只想使用 Grok 的用户。

大致步骤：

1. 打开：<https://grok.com/> 或 <https://x.ai/>
2. 注册 / 登录 xAI 账号。
3. 开通可使用高级 Grok 模型的会员，例如 SuperGrok / Grok 相关高级方案。
4. 确认网页端 Grok 能正常对话、联网搜索。

#### 路线 B：通过 X/Twitter Premium+ 使用 Grok

适合已经重度使用 X/Twitter 的用户。

大致步骤：

1. 打开 X/Twitter：<https://x.com/>
2. 登录自己的 X 账号。
3. 进入 Premium / Premium+ 订阅页面。
4. 开通能使用高级 Grok 的会员档位，通常是 **Premium+** 或 X 当前提供的含 Grok 高级权限套餐。
5. 在 X 里打开 Grok，确认可以正常使用。

> 注意：X / Grok 的会员权益会变化。最终以 X / xAI 页面显示为准。配置前先确认网页端 Grok 本身能用。

### 4. 本机已安装 Git / Python / Homebrew（macOS 推荐）

检查：

```bash
git --version
python3 --version
```

macOS 推荐安装 Homebrew：

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

---

## 二、安装 Grok CLI

xAI 官方 CLI 叫 **Grok Build**，官方页面：<https://x.ai/cli>，文档：<https://docs.x.ai/build>。

### 推荐：官方一键安装（macOS / Linux 通用）

```bash
curl -fsSL https://x.ai/cli/install.sh | bash
```

Windows（PowerShell）：

```powershell
irm https://x.ai/cli/install.ps1 | iex
```

### macOS 备选：Homebrew Cask

```bash
brew install --cask grok-build
```

### 安装后检查

```bash
command -v grok
grok --version
grok --help
```

正常会看到类似：

```text
/opt/homebrew/bin/grok
grok 0.x.x
Grok Build TUI
```

> 注意：社区里有一些同名的非官方 `grok-cli`（npm / 第三方仓库），不是 xAI 官方产品。如果你以前装过，先用 `which grok` 确认跑的是官方 Grok Build。

---

## 三、登录 Grok CLI

### 方式 1：本机浏览器登录

适合有图形界面的电脑。

```bash
grok login --oauth
```

它通常会打开浏览器，按提示登录 Grok / xAI / X 账号并授权。

登录后检查：

```bash
grok models
```

正常会看到类似：

```text
You are logged in with grok.com.
Default model: grok-4.5
Available models:
  * grok-4.5
  - grok-composer-2.5-fast
```

### 方式 2：无头服务器 / 远程机器登录

如果机器没有浏览器，可以试：

```bash
grok login --device-auth
```

或：

```bash
grok login --device-code
```

它会给你一个网址和验证码。复制到自己电脑浏览器里完成授权。

### 登录验证

运行一个最小测试：

```bash
grok --single '只回复 OK' --max-turns 1
```

如果能输出 `OK`，说明 CLI 基本可用。

再测 JSON 输出：

```bash
grok --single '输出 JSON：{"ok": true}' --output-format json --max-turns 1
```

---

## 四、准备 X/Twitter 监测名单

创建一个名单文件，例如：

```bash
mkdir -p "$HOME/Desktop"
nano "$HOME/Desktop/x_watchlist.md"
```

填入：

```markdown
# X 监测名单

| 序号 | 名称 | Handle | 链接 |
|---:|---|---|---|
| 1 | 宝玉 | @dotey | https://x.com/dotey |
| 2 | 示例账号 | @example | https://x.com/example |
```

脚本会自动提取 `@handle`，所以只要每行有 `@xxx` 就可以。

建议：

- 第一次先放 5-10 个账号测试；
- 跑稳定后再扩到 50-100 个；
- 名单太大可能导致 Grok 超时。

---

## 五、安装这个 Skill

把 Skill 装进 Hermes skills 目录。推荐直接从 GitHub 克隆。

### 方式 A（推荐）：git clone

```bash
mkdir -p ~/.hermes/skills/social-media
git clone https://github.com/wangdefou-dev/df-grok-x-watch-cron.git \
  ~/.hermes/skills/social-media/grok-x-watch-cron
```

以后想更新，直接：

```bash
cd ~/.hermes/skills/social-media/grok-x-watch-cron && git pull
```

### 方式 B：解压分享包

如果你拿到的是 `grok-x-watch-cron.tar.gz`：

```bash
mkdir -p ~/.hermes/skills/social-media
tar -xzf grok-x-watch-cron.tar.gz -C ~/.hermes/skills/social-media
```

### 检查

```bash
ls ~/.hermes/skills/social-media/grok-x-watch-cron
```

应该能看到：

```text
SKILL.md
scripts/
templates/
references/
```

---

## 六、安装通用监测脚本

把 Skill 里的通用脚本复制到 Hermes scripts 目录：

```bash
mkdir -p ~/.hermes/scripts
cp ~/.hermes/skills/social-media/grok-x-watch-cron/scripts/grok_x_watch.py ~/.hermes/scripts/grok_x_watch.py
chmod +x ~/.hermes/scripts/grok_x_watch.py
```

语法检查：

```bash
python3 -m py_compile ~/.hermes/scripts/grok_x_watch.py
```

没有输出就是正常。

---

## 七、创建自己的配置包装脚本

不要直接改通用脚本。每个人只需要写一个自己的 wrapper，里面放自己的路径、阈值和标题。

创建：

```bash
nano ~/.hermes/scripts/my_x_watch.sh
```

写入：

```bash
#!/usr/bin/env bash
set -euo pipefail

# 你的 X 账号名单文件
export GROK_X_WATCH_SOURCE_FILE="$HOME/Desktop/x_watchlist.md"

# 每次运行的完整报告保存在哪里
export GROK_X_WATCH_RESULTS_DIR="$HOME/Desktop/X监测结果"

# 去重状态文件：记录已经提醒过的 tweet URL
export GROK_X_WATCH_STATE_FILE="$HOME/.hermes/state/x_watch_seen.json"

# 运行日志
export GROK_X_WATCH_LOG_FILE="$HOME/.hermes/logs/x_watch.log"

# Telegram 提醒标题
export GROK_X_WATCH_TITLE="X 热帖提醒"

# Grok 命令名。如果你的命令不是 grok，在这里改
export GROK_CLI="grok"

# 浏览量阈值：只提醒超过这个浏览量的帖子
export VIEW_THRESHOLD="2000"

# 时间窗口：会写进 Grok 提示词
export RECENT_WINDOW="最近 2 小时"

# Grok 单次运行超时。Hermes cron 有硬上限，建议低于 180 秒
export GROK_WATCH_TIMEOUT="170"

exec python3 "$HOME/.hermes/scripts/grok_x_watch.py"
```

保存后加执行权限：

```bash
chmod +x ~/.hermes/scripts/my_x_watch.sh
```

---

## 八、手动测试

### 1. 小名单测试

先只测前 5 个账号：

```bash
WATCH_LIMIT=5 ~/.hermes/scripts/my_x_watch.sh
```

可能出现三种情况：

#### 情况 A：没有任何输出

这是正常的，表示没有新的符合条件的帖子。检查报告文件：

```bash
ls -lt "$HOME/Desktop/X监测结果" | head
```

#### 情况 B：输出一段提醒

说明发现了新热帖。它会类似：

```text
X 热帖提醒（>2000 浏览）
检测时间：2026-xx-xx xx:xx

1. 作者 @handle｜12,345 浏览｜2026-xx-xxTxx:xx:xxZ
帖子正文...
看点：为什么值得关注
https://x.com/handle/status/1234567890
```

#### 情况 C：报错

看日志：

```bash
tail -80 ~/.hermes/logs/x_watch.log
```

常见原因：

- Grok CLI 没登录；
- `GROK_X_WATCH_SOURCE_FILE` 路径错了；
- 名单文件没有 `@handle`；
- Grok 网络慢或超时；
- 当前账号没有足够 Grok 权限。

### 2. 全量测试

小名单正常后，再跑全量：

```bash
~/.hermes/scripts/my_x_watch.sh
```

如果名单很多，可能要等 1-3 分钟。

---

## 九、创建 Hermes 定时任务

### 推荐：每小时运行一次

```bash
hermes cron create 'every 60m' \
  --name 'X 热帖监测（Grok CLI）' \
  --script my_x_watch.sh \
  --no-agent \
  --deliver telegram
```

如果你的 Hermes CLI 版本不支持这些参数，可以进入交互式：

```bash
hermes cron create 'every 60m'
```

然后按提示配置：

- name：`X 热帖监测（Grok CLI）`
- script：`my_x_watch.sh`
- no_agent：`true`
- deliver：`telegram`

也可以让 Hermes Agent 帮你创建，参数等价于：

```python
cronjob(
  action="create",
  name="X 热帖监测（Grok CLI）",
  schedule="every 60m",
  prompt="Run local Grok X watch script. Empty stdout means no alert.",
  script="my_x_watch.sh",
  no_agent=True,
  deliver="telegram",
  enabled_toolsets=["terminal", "file"],
)
```

---

## 十、确认定时任务会按时运行

查看列表：

```bash
hermes cron list --all
```

看状态：

```bash
hermes cron status
```

你应该看到：

```text
Gateway is running — cron jobs will fire automatically
Next run: ...
```

如果想马上试跑：

```bash
hermes cron run <job_id>
```

`<job_id>` 从 `hermes cron list --all` 里复制。

---

## 十一、理解它为什么有时不发 Telegram

这是设计如此。

脚本规则是：

- 有新的、未提醒过的、浏览量超过阈值的帖子：打印提醒，Hermes 发 Telegram；
- 没有新结果：什么都不打印，Hermes 不发消息；
- Grok 暂时超时：默认只记日志，不打扰；
- 真实错误：打印错误提醒。

所以“不发消息”不一定是坏事，可能只是没有新热帖。

你可以检查本地报告：

```bash
ls -lt "$HOME/Desktop/X监测结果" | head
```

或者看 cron 输出：

```bash
ls -lt ~/.hermes/cron/output
```

---

## 十二、如何调整监测策略

### 改浏览量阈值

编辑 wrapper：

```bash
nano ~/.hermes/scripts/my_x_watch.sh
```

改：

```bash
export VIEW_THRESHOLD="5000"
```

### 改时间窗口

```bash
export RECENT_WINDOW="最近 6 小时"
```

### 改运行频率

例如改成每 2 小时：

```bash
hermes cron edit <job_id>
```

把 schedule 改成：

```text
every 2h
```

### 改监测名单

直接编辑：

```bash
nano "$HOME/Desktop/x_watchlist.md"
```

---

## 十三、常见问题排查

### 1. `grok: command not found`

说明 Grok CLI 没安装，或者不在 PATH。

检查：

```bash
command -v grok
```

macOS 可重新安装：

```bash
brew install --cask grok-build
```

如果 Grok 命令在别的位置，把 wrapper 里的 `GROK_CLI` 改成绝对路径，例如：

```bash
export GROK_CLI="/opt/homebrew/bin/grok"
```

### 2. `You are not logged in` / 权限错误

重新登录：

```bash
grok login --oauth
```

或无头登录：

```bash
grok login --device-auth
```

再测：

```bash
grok models
```

### 3. Grok 网页能用，但 CLI 不能用

可能原因：

- CLI 登录的是另一个账号；
- 会员权益没有同步；
- 当前地区 / 网络 / 账号权限限制；
- Grok CLI 版本过旧。

可尝试：

```bash
grok logout
grok login --oauth
grok update
```

然后：

```bash
grok models
```

### 4. 定时任务没有运行

检查：

```bash
hermes gateway status
hermes cron status
hermes cron list --all
```

如果 Gateway 没运行：

```bash
hermes gateway start
```

或者：

```bash
hermes gateway restart
```

### 5. 手动能跑，cron 不能跑

常见原因是 cron 环境 PATH 不一样。把 wrapper 里的命令都写成绝对路径：

```bash
export GROK_CLI="/opt/homebrew/bin/grok"
exec /usr/bin/python3 "$HOME/.hermes/scripts/grok_x_watch.py"
```

也可以在 wrapper 开头加：

```bash
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
```

### 6. 一直超时

解决办法：

- 减少名单人数；
- 提高 `VIEW_THRESHOLD`；
- 缩短 `RECENT_WINDOW`；
- 把一个 100 人名单拆成多个 30 人名单；
- 或把频率从 1 小时改成 2-3 小时。

### 7. 它报了一些不准的帖子

这个方案依赖 Grok 搜索和页面读取能力，不是 X 官方数据接口。已经做了几层过滤：

- 必须是具体 `https://x.com/handle/status/数字`；
- 必须有整数浏览量；
- 必须超过阈值；
- 必须未提醒过。

但 Grok 仍可能误读。重要用途建议人工复核链接。

---

## 十四、给朋友的最短安装清单

如果朋友已经有 Hermes + Grok CLI，可以直接给他这段：

```bash
# 1. 安装 Skill（从 GitHub 克隆）
mkdir -p ~/.hermes/skills/social-media
git clone https://github.com/wangdefou-dev/df-grok-x-watch-cron.git \
  ~/.hermes/skills/social-media/grok-x-watch-cron

# 2. 复制脚本
mkdir -p ~/.hermes/scripts
cp ~/.hermes/skills/social-media/grok-x-watch-cron/scripts/grok_x_watch.py ~/.hermes/scripts/grok_x_watch.py
chmod +x ~/.hermes/scripts/grok_x_watch.py

# 3. 准备名单
cp ~/.hermes/skills/social-media/grok-x-watch-cron/templates/watchlist.md "$HOME/Desktop/x_watchlist.md"

# 4. 写 wrapper
cat > ~/.hermes/scripts/my_x_watch.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
export GROK_X_WATCH_SOURCE_FILE="$HOME/Desktop/x_watchlist.md"
export GROK_X_WATCH_RESULTS_DIR="$HOME/Desktop/X监测结果"
export GROK_X_WATCH_STATE_FILE="$HOME/.hermes/state/x_watch_seen.json"
export GROK_X_WATCH_LOG_FILE="$HOME/.hermes/logs/x_watch.log"
export GROK_X_WATCH_TITLE="X 热帖提醒"
export GROK_CLI="grok"
export VIEW_THRESHOLD="2000"
export RECENT_WINDOW="最近 2 小时"
export GROK_WATCH_TIMEOUT="170"
exec python3 "$HOME/.hermes/scripts/grok_x_watch.py"
EOF
chmod +x ~/.hermes/scripts/my_x_watch.sh

# 5. 登录 Grok 并测试
grok login --oauth
grok models
WATCH_LIMIT=5 ~/.hermes/scripts/my_x_watch.sh

# 6. 创建定时任务
hermes cron create 'every 60m' --name 'X 热帖监测（Grok CLI）' --script my_x_watch.sh --no-agent --deliver telegram

# 7. 检查
hermes cron status
hermes cron list --all
```

---

## 十五、这个模板还能改成别的软件吗？

可以。核心模式是：

```text
本地 CLI / API / 文件
  -> Python 脚本整理结果
  -> stdout 有内容才提醒
  -> Hermes cron 定时跑
```

不过这套 Grok 版本最适合的场景，还是 **定时监测 X/Twitter 动态**：

- 指定博主有没有发新帖；
- 某些账号有没有出现高浏览量帖子；
- 某个关键词有没有新的热门讨论；
- 竞品、KOL、项目作者有没有发重要动态；
- 高价值帖子是否值得保存、转发、评论或二次创作。

原因是 Grok 和 X/Twitter 的结合比较紧：它更容易理解 X 上的上下文、账号、讨论热度和实时动态。其他软件当然也能定时，但建议另写对应脚本，不要把这个 X 监测 Skill 包装得太泛。

如果要改造成其他软件，仍然可以沿用这个原则：

- 有明确数据源；
- 有清晰提醒阈值；
- 有去重机制；
- 有价值才输出，没价值就沉默。
