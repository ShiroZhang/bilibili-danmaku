<div align="center">
  <h1>🎯 B站直播弹幕抓取工具</h1>
  <p>
    <b>Bilibili Live Danmaku Scraper</b>
  </p>
  <p>
    基于 asyncio + aiohttp 的高性能 WebSocket 客户端<br>
    实时抓取 B站直播间弹幕、礼物、SC、进场、关注等消息
  </p>
  <p>
    <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+">
    <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License">
  </p>
</div>

---

## ✨ 功能特性

- **实时弹幕** — 自动连接 B站 WebSocket 弹幕服务器，低延迟接收
- **多种消息** — 支持弹幕、礼物、Super Chat、进场、关注、开播/下播事件
- **自动重连** — 指数退避 + 随机抖动，断线自动恢复
- **Wbi 签名** — 自动获取 Wbi 密钥，通过 B站反爬验证
- **统计分析** — 实时统计弹幕数量、活跃用户、词频、礼物排行
- **彩色终端** — 使用 `rich` 库实现彩色格式化输出（支持 CJK 对齐）
- **配置文件** — 支持 YAML 配置文件 + 命令行参数覆盖
- **可扩展** — 提供消息回调机制，可对接其他处理逻辑

## 📦 安装

### 方式一：pip 安装（推荐）

```bash
# 克隆仓库
git clone https://github.com/yourusername/bilibili-danmaku.git
cd bilibili-danmaku

# 安装依赖
pip install -r requirements.txt

# 或安装为包
pip install -e .
```

### 方式二：使用虚拟环境

```bash
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

## 🚀 快速开始

### 1. 配置

```bash
# 复制示例配置
cp config/config.example.yaml config/config.yaml

# 编辑 config.yaml，填入直播间ID
# room_id: 你的直播间ID
```

### 2. 运行

```bash
# 方式一：直接运行
python -m src.main <直播间ID>

# 方式二：配置文件中已设置 room_id
python -m src.main

# 方式三：安装后使用 CLI 命令
bili-danmaku <直播间ID>
```

### 命令行选项

```
python -m src.main <room_id> [选项]

参数：
  room_id               直播间ID（必填，也可在配置文件中设置）

选项：
  -c, --config FILE     配置文件路径（默认: config/config.yaml）
  --uid UID             用户UID（0=游客）
  -v, --verbose         详细日志（DEBUG级别）
  --show-enter          显示进场消息
  --cookie SESSDATA     B站 SESSDATA cookie（登录后获取）
  --no-color            禁用彩色输出
  --no-stats            禁用统计分析
  --no-file-log         禁用文件日志
```

### 使用示例

```bash
# 基本用法
python -m src.main 123456

# 带认证连接（显示完整用户名）
python -m src.main 123456 --cookie "your_sessdata"

# 显示进场消息，详细日志
python -m src.main 123456 --show-enter -v

# 仅抓取数据，不输出颜色
python -m src.main 123456 --no-color --no-stats
```

## 🏗️ 项目结构

```
bilibili-danmaku/
├── src/                    # 源代码
│   ├── main.py            # 主入口
│   ├── core/              # 核心模块
│   │   ├── client.py      # WebSocket 客户端
│   │   └── protocol.py    # B站弹幕协议编解码
│   ├── models/            # 数据模型
│   │   └── messages.py    # 消息类型定义
│   ├── analyzers/         # 分析模块
│   │   └── stats.py       # 统计分析器
│   └── utils/             # 工具模块
│       ├── config.py      # 配置管理
│       ├── display.py     # 终端显示（rich）
│       └── logger.py      # 日志管理
├── config/                # 配置文件
│   ├── config.example.yaml # 示例配置（提交到仓库）
│   └── config.yaml       # 实际配置（本地使用，已 gitignore）
├── tests/                 # 测试
│   ├── test_protocol.py
│   ├── test_messages.py
│   └── test_config.py
├── pyproject.toml         # 项目元数据
├── requirements.txt       # 依赖列表
├── LICENSE                # MIT 许可证
├── .gitignore             # Git 忽略规则
└── README.md              # 本文件
```

## 🧪 运行测试

```bash
# 安装 dev 依赖后
pip install pytest
pytest

# 或
python -m pytest
```

## 🔧 协议说明

B站直播弹幕使用自定义的二进制协议，基于 WebSocket 传输：

| 字段 | 长度 | 说明 |
|------|------|------|
| PacketLen | 4 bytes | 数据包总长度 |
| HeaderLen | 4 bytes | 头部长度（固定 16） |
| ProtocolVer | 2 bytes | 协议版本（0=原始JSON, 2=zlib, 3=Brotli） |
| Operation | 4 bytes | 操作码（2=心跳, 5=通知, 7=认证, 8=认证回复） |
| Sequence | 4 bytes | 序列号 |
| Body | 可变 | JSON 数据体 |

## ⚠️ 注意事项

1. **隐私安全**：`config/config.yaml` 已被 `.gitignore` 排除，请勿将包含 SESSDATA 的配置文件提交到 GitHub
2. **Cookie 有效期**：SESSDATA 有有效期，过期后需重新获取
3. **B站 API 变更**：B站接口可能更新，如遇到问题请提 Issue

## 📄 许可证

[MIT License](LICENSE)
