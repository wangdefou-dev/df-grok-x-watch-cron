# grok-x-watch-cron

一个可分享的 Hermes 定时监测 Skill：用本地 **Grok CLI** 扫描 X/Twitter 账号名单，过滤高浏览量新帖，去重后只在有新命中时发 **Telegram** 提醒，没结果就沉默。

```text
X/Twitter 账号名单
  -> 本地 Grok CLI 定时扫描最近热帖
  -> 过滤浏览量超过阈值的新帖子
  -> 去重（按时间保留最近记录）
  -> 有结果发 Telegram
  -> 没结果不打扰
```

## 特点

- **不烧 token**：`no_agent=true` 的脚本型 cron，每次只跑本地脚本，不消耗 agent 回合。
- **静默无操作**：空 stdout = 不提醒，Telegram 保持安静。
- **多层提醒门槛**：必须是具体 `https://x.com/handle/status/数字` 链接 + 整数浏览量 + 超过阈值 + 未提醒过。
- **配置全走环境变量**：通用脚本不含个人路径，写个 wrapper 就能用，方便分享给朋友。
- **容错**：超时/报错只记日志、落盘报告，不会让 cron 崩溃。

## 快速开始

前提：已安装 [Hermes Agent](https://github.com/NousResearch/hermes-agent)（[文档](https://hermes-agent.nousresearch.com/docs)）+ [Grok Build CLI](https://x.ai/cli)（[文档](https://docs.x.ai/build)），并配好 Telegram Gateway。

```bash
# 1. 安装 Skill
mkdir -p ~/.hermes/skills/social-media
git clone https://github.com/wangdefou-dev/df-grok-x-watch-cron.git \
  ~/.hermes/skills/social-media/grok-x-watch-cron

# 2. 复制通用脚本
mkdir -p ~/.hermes/scripts
cp ~/.hermes/skills/social-media/grok-x-watch-cron/scripts/grok_x_watch.py ~/.hermes/scripts/grok_x_watch.py
chmod +x ~/.hermes/scripts/grok_x_watch.py

# 3. 准备名单
cp ~/.hermes/skills/social-media/grok-x-watch-cron/templates/watchlist.md "$HOME/Desktop/x_watchlist.md"
```

完整的从注册到 Telegram 提醒的中文教程见：
[`references/grok-x-watch-setup-zh.md`](references/grok-x-watch-setup-zh.md)

## 目录结构

```text
SKILL.md                              # Skill 定义与安装说明
scripts/grok_x_watch.py               # 通用监测脚本（环境变量配置）
templates/watchlist.md                # 名单模板
references/grok-x-watch-setup-zh.md   # 完整中文配置教程
```

## 说明

这是一个基于 Grok 搜索/页面读取能力的**编辑向监测工具**，不是 X 官方数据接口，浏览量可能误读，重要用途请人工复核链接。

## License

MIT
