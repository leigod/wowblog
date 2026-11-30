#!/usr/bin/env python3
"""WowBlog HTTP API 命令行封装，供自动化任务在无法加载 MCP 时使用。

令牌从 ~/.workbuddy/mcp.json 的 mcpServers.wowblog.env 读取，不写死在脚本或任务提示中。
依赖本项目 .venv 中的 httpx，请用 .venv/bin/python 执行。
"""
import argparse
import json
from pathlib import Path

import httpx

CONFIG_PATH = Path.home() / ".workbuddy" / "mcp.json"
DEFAULT_API_URL = "https://blog.wow-water.cn/api"


def make_client() -> httpx.Client:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    server = config["mcpServers"]["wowblog"]
    env = server.get("env", {})
    token = str(env.get("WOWBLOG_TOKEN", "")).strip()
    if not token.startswith("wblive_"):
        raise SystemExit("错误：找不到有效的 WOWBLOG_TOKEN（需 wblive_ 开头）")
    base_url = str(env.get("WOWBLOG_API_URL") or DEFAULT_API_URL).rstrip("/")
    return httpx.Client(
        base_url=base_url,
        headers={"Authorization": f"Bearer {token}"},
        timeout=30.0,
    )


def request(client: httpx.Client, method: str, path: str, **kwargs) -> dict:
    try:
        response = client.request(method, path, **kwargs)
    except httpx.HTTPError as exc:
        raise SystemExit(f"网络请求失败: {exc}") from exc
    try:
        body = response.json()
    except ValueError as exc:
        raise SystemExit(f"响应不是合法 JSON: {response.text[:200]}") from exc
    if body.get("code") != 1:
        raise SystemExit(f"后端返回错误: {body.get('msg', '未知错误')}")
    return body.get("data") or {}


def main() -> None:
    parser = argparse.ArgumentParser(description="WowBlog HTTP API CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("me", help="检查令牌与权限")

    upload = subparsers.add_parser("upload", help="上传封面或素材图")
    upload.add_argument("file", help="本地图片绝对路径")
    upload.add_argument("--purpose", default="cover", choices=["cover", "content"])

    publish = subparsers.add_parser("publish", help="发布文章")
    publish.add_argument("--title", required=True)
    publish.add_argument("--content-file", required=True, help="正文 HTML 文件路径")
    publish.add_argument("--status", default="published", choices=["draft", "published"])
    publish.add_argument("--cover", default="")
    publish.add_argument("--tags", default="")
    publish.add_argument("--category-id", type=int)
    publish.add_argument("--subtitle", default="")
    publish.add_argument("--seo-title", default="")
    publish.add_argument("--seo-desc", default="")

    args = parser.parse_args()
    client = make_client()

    if args.command == "me":
        data = request(client, "GET", "/mcp/me")
        print(f"用户: {data.get('username')} (id={data.get('user_id')}, 角色={data.get('role')})")
        print(f"令牌 scope: {', '.join(data.get('scopes', []))}")
        return

    if args.command == "upload":
        path = Path(args.file).expanduser()
        if not path.is_file():
            raise SystemExit(f"文件不存在: {path}")
        if path.stat().st_size > 2 * 1024 * 1024:
            raise SystemExit("文件超过 2MB 限制")
        with path.open("rb") as fh:
            data = request(
                client, "POST", "/mcp/media/upload",
                files={"file": (path.name, fh)},
                data={"purpose": args.purpose},
            )
        print(f"上传成功: URL={data.get('url')}")
        return

    payload = {
        "title": args.title,
        "content": Path(args.content_file).expanduser().read_text(encoding="utf-8"),
        "status": args.status,
    }
    for key, value in (
        ("subtitle", args.subtitle), ("cover", args.cover), ("tags", args.tags),
        ("category_id", args.category_id), ("seo_title", args.seo_title),
        ("seo_desc", args.seo_desc),
    ):
        if value not in (None, ""):
            payload[key] = value

    data = request(client, "POST", "/mcp/articles", json=payload)
    note = "（令牌无发布权限，已转草稿）" if data.get("forced_draft") else ""
    print(
        f"发布成功{note}: id={data.get('id')}, 标题={data.get('title')}, "
        f"状态={data.get('status')}, URL={data.get('url')}"
    )


if __name__ == "__main__":
    main()
