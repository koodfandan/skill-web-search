# skill-web-search

一个**纯标准库**的 Python CLI：从 `skills.sh` 与 `skillsmp.com` 检索 skills，并输出结构化结果（支持 `--json`），同时做基础可信度筛选（HTTPS、无重定向、可疑关键词过滤）。

## 快速开始

- Windows（推荐）：

```bash
py scripts/search_skills.py --query "UI设计 原型 Figma" --lang zh --limit 3 --no-detail --json
```

- macOS / Linux：

```bash
python3 scripts/search_skills.py --query "海报设计 poster" --lang zh --limit 3 --no-detail --json
```

## 常用参数

- `--no-detail`：跳过抓取每个 skill 的详情页（更快、更稳）
- `--timeout`：每次网络请求超时（秒）
- `--detail-timeout`：详情页请求超时（秒）
- `--total-timeout`：整体时间预算（秒），超时后尽力返回已有结果
- `--json`：输出 JSON

## 安全提醒

运行或安装任何第三方 skill 前，请先审阅其 `SKILL.md` 与脚本内容，确认没有可疑下载/重定向/危险文件操作。

