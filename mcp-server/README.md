# WowBlog MCP Server

让本地 Agent（Claude Desktop、WorkBuddy、Cursor 等）通过 **API 令牌**向 WowBlog 提交文章。

典型场景：定时抓取 AI 资讯 → 总结成文章 → 直接发布到你的 WowBlog；或把英文文章翻译后发布。

## 安全设计

- 令牌与网页登录 JWT 是**两套独立凭证**：MCP 只认 `wblive_` 开头的 API 令牌，登录 JWT 无效。
- **MCP 不含令牌管理工具**：本地 Agent 无法用令牌创建/吊销令牌。令牌的增删改查只能在 WowBlog 网页工作台完成（那里用登录 JWT 鉴权）。
- 权限按 scope 收敛：令牌能做什么，由你在工作台勾选的 scope 决定。
- 站点"文章审核"开关开启时，即使令牌有 `article:publish`，服务端仍把 Author 的发布请求转为待审核（pending）——MCP 绕不过审核。Admin 令牌走正规通道 `review_article` 放行。
- 文档书/文档能力（`docbook:write` / `doc:write`）和文章审核（`article:review`）仅 Admin 令牌可授予，服务端还会二次校验令牌主人的角色。
- MCP 的所有写操作（POST/PUT/PATCH/DELETE）会自动记入管理后台「操作日志」，操作人记为令牌归属用户；可在日志页按 `mcp` 筛选 action。文档书是平台资源，任意 Admin 均可维护，创建时作者记为当前令牌主人。

## 一、创建 API 令牌

1. 登录 WowBlog，进入工作台的「API 令牌」页面（Admin 在主工作台，Author 在 Blog 工作台）。
2. 新建令牌，填写名称、勾选权限范围：
   - `article:create` — 创建文章
   - `article:update` — 更新自己的文章
   - `article:publish` — 请求发布（不勾选则只能发草稿；站点审核开启时 Author 会转 pending）
   - `article:review` — 审核放行/驳回 pending 文章（**仅 Admin**）
   - `media:upload` — 上传图片
   - `blog:read` — 读取分类与平台系列列表（Admin / Author 均可）
   - `docbook:write` — 文档书创建/更新/列出（**仅 Admin**）
   - `doc:write` — 文档创建/更新/列出（**仅 Admin**）
3. **立即复制明文令牌**（`wblive_` 开头）——它只在创建时显示一次，之后无法找回。

## 二、安装

```bash
cd mcp-server
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
```

## 三、配置 Agent 客户端

环境变量：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `WOWBLOG_TOKEN` | API 令牌明文（`wblive_...`），**必填** | 无 |
| `WOWBLOG_API_URL` | 后端 API 地址，末尾不带斜杠 | `https://blog.wow-water.cn/api` |

### Claude Desktop / WorkBuddy（stdio）

在 MCP 配置文件中加入：

```json
{
  "mcpServers": {
    "wowblog": {
      "command": "/绝对路径/mcp-server/.venv/bin/wowblog-mcp",
      "env": {
        "WOWBLOG_TOKEN": "wblive_你的令牌",
        "WOWBLOG_API_URL": "https://blog.wow-water.cn/api"
      }
    }
  }
}
```

Windows 用 `.venv\\Scripts\\wowblog-mcp.exe`。

## 四、可用工具

| 工具 | 作用 | 需要的 scope |
|------|------|--------------|
| `wowblog_me` | 检查令牌有效性、查看已授予 scope | 无（任意有效令牌） |
| `publish_article` | 发布文章（草稿或正式） | `article:create`，直发另需 `article:publish` |
| `update_article` | 更新自己的文章 | `article:update` |
| `review_article` | 放行/驳回 pending 文章（Admin） | `article:review` |
| `upload_image` | 上传本地图片，返回可引用 URL | `media:upload` |
| `list_categories` | 列出可选分类 | `blog:read` |
| `list_series` | 列出平台系列（取 `series_id`） | `blog:read` |
| `list_docbooks` | 列出自己创建的文档书（Admin） | `docbook:write` |
| `publish_docbook` | 创建文档书（Admin） | `docbook:write` |
| `update_docbook` | 更新文档书（Admin） | `docbook:write` |
| `list_docs` | 列出文档书下的文档（Admin） | `doc:write` |
| `publish_doc` | 创建文档，正文 Markdown（Admin） | `doc:write` |
| `update_doc` | 更新文档（Admin） | `doc:write` |

典型调用顺序：

**发文章**
1. `wowblog_me` — 确认令牌有效、scope 够用
2. `list_categories` / `list_series` — 拿到分类与系列 ID
3. `upload_image` — 上传封面/正文图，拿到 URL
4. `publish_article` — 提交文章，正文里引用图片 URL
5. （站点审核开启且作者是 Author）Admin 令牌再调 `review_article` 放行

**建文档**
1. `list_docbooks` — 看是否已有目标文档书
2. `publish_docbook` — 没有就新建（slug 全站唯一）
3. `publish_doc` — `status=published` 直接发布，正文传 Markdown
4. `update_doc` — 后续修订

## 五、本地调试

```bash
export WOWBLOG_TOKEN=wblive_你的令牌
export WOWBLOG_API_URL=http://127.0.0.1:8000/api   # 指向本地后端
wowblog-mcp        # stdio 模式启动，等待客户端连接
```

令牌泄露或不再使用时，到工作台吊销即可——吊销后该令牌的所有请求立即失效。
