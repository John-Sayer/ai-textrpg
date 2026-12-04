# AI 地下城（ai-textrpg）

简体中文 | [English](README.en.md)

一个本地运行的文字冒险游戏：浏览器负责显示和输入，Python 后端用 llama.cpp 跑本地 GGUF 模型当地下城主。没有云端 API、没有密钥、不联网。

地下城主的回复整段生成完再返回，读屏可以一口气念完，不会一边生成一边打断；界面也只有一个输入框和一段正文。

## 环境要求

- Python 3.10 或更高版本
- `llama-cpp-python`
- 一个 GGUF 格式的指令模型（不随仓库分发）

## 模型

推荐 **Qwen3-4B-Instruct-2507** 的 `Q4_K_M` GGUF，许可 Apache-2.0，4B 规模在 CPU 上也能跑。

原版用的是 Qwen2.5-3B-Instruct，它适用 **Qwen Research License，仅限非商用/研究**。如果你打算商用，换成 Apache-2.0 的模型。

权重需要自己下载，放到 `models/`，或用 `--model` 指定路径。仓库里没有任何权重文件。

## 快速开始

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
# source .venv/bin/activate

pip install -r requirements.txt
python app.py --model models/qwen3-4b-instruct-2507-q4_k_m.gguf
```

然后浏览器打开 <http://127.0.0.1:8080/>。

首次加载模型需要几秒到几十秒，取决于磁盘和模型大小。

## 参数

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--host` | `127.0.0.1` | 监听地址；默认只允许本机 |
| `--port` | `8080` | 监听端口 |
| `--model` | `models/qwen3-4b-instruct-2507-q4_k_m.gguf` | GGUF 模型路径 |
| `--threads` | `4` | CPU 线程数 |
| `--ctx` | `2048` | 上下文长度 |
| `--no-db` | 关 | 即使设置了 `TEXTRPG_DSN` 也不写对话记录 |

也可以用环境变量：`TEXTRPG_MODEL`、`TEXTRPG_HOST`、`TEXTRPG_PORT`。

## 可选：把对话写进 PostgreSQL

默认不写库。只有设置 `TEXTRPG_DSN` 后才会写，写入失败只记日志，不影响游戏。

```bash
psql -d textrpg -f schema.sql
set TEXTRPG_DSN=postgresql://user:password@127.0.0.1:5432/textrpg
python app.py --model models/qwen3-4b-instruct-2507-q4_k_m.gguf
```

**隐私默认值**：不记录来源 IP。只有再设置 `TEXTRPG_STORE_IP=1` 时，才会把 IP 写进 `conversations.ip`。

如果你开启记录，需要自己负责：告知玩家、说明用途和保留期限、提供删除方式。`schema.sql` 里只建表，不自动清理旧数据。

## 安全说明

- 默认只监听 `127.0.0.1`，局域网和外网都访问不到。
- 没有鉴权、没有限流，也没有开 CORS。要放到公网，请放在反向代理后面，自己加认证和限流。
- 模型推理很吃 CPU/GPU；直接暴露公网会被人白嫖算力。

## 目录

| 路径 | 用途 |
|---|---|
| `app.py` | HTTP 服务 + llama.cpp 推理 + 可选的 PostgreSQL 记录 |
| `index.html` | 单页前端，原生 JS，无构建步骤 |
| `schema.sql` | 可选的对话记录表 |
| `requirements.txt` | Python 依赖 |
| `tools/check_repo.py` | 发布前的密钥 / 本地路径自检 |

## 许可

Apache License 2.0。模型与依赖的许可见 [NOTICE](NOTICE)。
