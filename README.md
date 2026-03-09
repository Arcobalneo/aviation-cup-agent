# NanoBot Aviation Cup Fork

这是一个基于 NanoBot 定制的赛事仓库，用于构建面向航空领域的智能问答、图谱检索和多模态辅助能力。当前仓库的重点不是单纯保留上游源码，而是把 `aviation-cup/` 下的赛题资料、公开事故报告语料、FMEA 故障诊断图谱，以及可移植 skill 一起组织成一个可运行、可提交、可继续开发的工程。

## 当前重点

- 航空杯赛题资料整理与分析
- 公开航空事故/征候报告清洗语料
- 航空 FMEA 故障诊断图谱构建
- 可复用的 `aviation-fmea-graphrag` 技能
- 本地 NanoBot Gateway / Discord 联调能力

## 目录结构

- `nanobot/`: NanoBot 主体代码
- `aviation-cup/docs/`: 赛事题目与资料整理
- `aviation-cup/fmea-corpus/`: 公开报告清洗结果、元数据与抓取脚本
- `aviation-cup/fmea-graph/`: 图谱抽取、图数据与可视化
- `aviation-cup/skills/`: 面向赛事任务的可移植技能

## 核心技能

当前已实现：

- `aviation-fmea-graphrag`
  - 内置图谱快照
  - 支持中文问答
  - 支持图谱节点/边/案例检索
  - 约束回答使用 ASCII 因果链 + FMEA 表格 + 图谱引用

## 依赖管理

本仓库统一使用 `uv` 管理 Python 依赖。

常用命令：

```bash
uv sync
uv run python aviation-cup/fmea-graph/tools/render_graph.py
uv run python aviation-cup/skills/aviation-fmea-graphrag/scripts/query_graph.py --query "重落地 结构损伤 检查未触发"
```

## Runtime Layout

仓库本身是源码与赛事资产目录，NanoBot 运行时真正依赖的是下面两处：

- 配置文件：`~/.nanobot/config.json`
- 工作空间：`~/.nanobot/workspace`

其中：

- `~/.nanobot/config.json` 决定模型、provider、channel、MCP、gateway 配置
- `~/.nanobot/workspace` 存放记忆、会话、以及运行时加载的自定义 skills
- 自定义 skills 的加载目录是 `~/.nanobot/workspace/skills/`

如果只改仓库里的 skill 而没有同步到工作空间，gateway 运行时不会自动加载该 skill。

## 启动前必须完成的配置

首次运行前先做初始化：

```bash
nanobot onboard
```

这会创建：

- `~/.nanobot/config.json`
- `~/.nanobot/workspace/`
- 若干默认 bootstrap 文件与 memory 文件

然后至少补齐以下配置项。

### 1. 模型与 Provider

在 `~/.nanobot/config.json` 中设置：

- `agents.defaults.model`
- `agents.defaults.provider`
- `providers.<provider>.apiKey`
- `providers.<provider>.apiBase`（如果该 provider 需要自定义 base URL）

当前本仓库的实际联调方式是：

- 默认模型走 `glm-5`
- provider 使用 `zhipu`
- API Base 指向 BigModel Coding/PAAS 兼容接口

### 2. Workspace 路径

确认：

- `agents.defaults.workspace = ~/.nanobot/workspace`

这样 gateway 才会从 `~/.nanobot/workspace/skills/` 加载自定义 skills。

### 3. Discord Channel

如果要通过 Discord 使用 gateway，需要在 `channels.discord` 下至少配置：

- `enabled = true`
- `token = <your bot token>`
- `allowFrom = ["*"]` 或指定允许用户 / 频道
- `intents` 使用可覆盖消息接收的值

Bot 本身还需要提前在 Discord Developer Portal 创建，并被拉入目标服务器。

### 4. MCP 配置

如果要启用本仓库当前依赖的搜索、网页读取与视觉理解链路，需要在 `tools.mcpServers` 下配置：

- `web_search_prime`
- `web_reader`
- `zai-mcp-server`

如果主模型是纯文本模型，且希望图片消息优先走视觉 MCP，需要开启：

- `tools.vision.preferMcpVision = true`

### 5. 视觉 MCP 运行环境

当前视觉 MCP 依赖 `npx` 启动 `@z_ai/mcp-server`，因此本机需要：

- `node`
- `npx`

否则 gateway 启动时会连接 MCP 失败。

### 6. 技能同步

如果要在 gateway 中使用本仓库内的赛事 skill，需要把 skill 同步到工作空间，例如：

```bash
mkdir -p ~/.nanobot/workspace/skills
cp -R aviation-cup/skills/aviation-fmea-graphrag ~/.nanobot/workspace/skills/
```

本仓库当前运行中的 Discord gateway 就是通过这种方式加载 `aviation-fmea-graphrag` 的。

## Gateway 启动方法

### 前台启动

最直接的方式：

```bash
nanobot gateway
```

如果需要看更详细日志：

```bash
nanobot gateway --verbose
```

前台启动适合本地联调、排查 channel / MCP / skill 加载问题。

### 后台启动

在 macOS 上，推荐使用 `launchd` 持久化运行 gateway，而不是长期挂终端。

典型做法：

1. 准备一个 `~/Library/LaunchAgents/*.plist`
2. `ProgramArguments` 指向 `nanobot gateway`
3. `WorkingDirectory` 指向本仓库根目录
4. `PATH` 中包含 `~/.local/bin` 与 Homebrew 路径
5. 将 stdout/stderr 输出到 `~/.nanobot/logs/`

常用命令：

```bash
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.example.nanobot.gateway.plist
launchctl kickstart -k gui/$(id -u)/com.example.nanobot.gateway
launchctl print gui/$(id -u)/com.example.nanobot.gateway
```

如果已经配置为 launchd，之后只需要 `kickstart -k` 即可重启 gateway。

## 当前本地运行方式

当前这套仓库在本地的实际运行链路是：

1. 源码位于本仓库
2. `nanobot` 命令通过源码安装到本机
3. 运行配置位于 `~/.nanobot/config.json`
4. gateway 工作空间位于 `~/.nanobot/workspace`
5. Discord 作为主要聊天入口
6. `aviation-fmea-graphrag` skill 先在仓库内开发，再同步到工作空间加载

也就是说：

- 改源码看仓库
- 改运行参数看 `~/.nanobot/config.json`
- 改运行时 skill 看 `~/.nanobot/workspace/skills/`

## 与赛事相关的核心命令

重建图谱可视化：

```bash
uv run python aviation-cup/fmea-graph/tools/render_graph.py
```

本地直接查询图谱：

```bash
uv run python aviation-cup/skills/aviation-fmea-graphrag/scripts/query_graph.py --query "bird strike dual-engine thrust loss ditching"
```

把 skill 同步到运行工作空间：

```bash
cp -R aviation-cup/skills/aviation-fmea-graphrag ~/.nanobot/workspace/skills/
```

重启 launchd 管理的 gateway：

```bash
launchctl kickstart -k gui/$(id -u)/com.example.nanobot.gateway
```

## 说明

- 根目录保留运行所需配置与代码文件
- 上游展示型说明文件和图片已移除
- `aviation-cup/fmea-corpus/raw/` 下是原始抓取结果，仓库体积会因此变大
- 赛事相关主内容集中在 `aviation-cup/`
