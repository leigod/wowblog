# SEO 服务端渲染部署说明

## 原理

前端是纯 Vite SPA，爬虫直接访问只能拿到空壳 HTML（`<div id="app"></div>`）。
本方案让 Apache 识别爬虫 UA，把首页、分类页、文章页请求内部代理到后端的
`/seo/index`、`/seo/category/{slug}`、`/seo/article/{slug}`，
由后端直接读数据库拼出含完整正文的 HTML 返回。普通用户不受影响。

## 改动清单

### 后端（已改，待部署）

- `app/routers/seo.py`（新增）：五个路由，均支持 GET / HEAD
  - `GET /seo/index` — 爬虫专用首页，含最新 20 篇文章 + 全部分类内链
  - `GET /seo/category/{slug}` — 爬虫专用分类页，含该分类文章列表
  - `GET /seo/article/{slug}` — 爬虫专用文章页，含 title / meta / og / JSON-LD / 正文
  - `GET /seo/sitemap.xml` — 动态站点地图，只收录已发布文章
  - `GET /seo/robots.txt` — robots 规则
- `app/main.py`（已改）：注册 seo 路由（无 `/api` 前缀）
- `deploy/apache-seo-routes.conf.example`（新增）：vhost 规则完整版备份

**注意**：SEO 路由是只读的，不写浏览记录、不增加阅读数，爬虫流量不会污染统计。

### Apache（待部署，二选一）

#### 方案 A：写到网站根目录 `.htaccess`（改动最小）

把 `frontend/docs/htaccess.seo.example` 的内容**追加**到 `/www/wwwroot/blog.wow-water.cn/.htaccess`。
当前文件是空的（1 字节空格），直接覆盖也可以。

前提：站点配置里 `<Directory>` 已有 `AllowOverride All`（当前已满足）。

#### 方案 B：写到 vhost 配置（更可靠，推荐）

宝塔 → 网站 → `blog.wow-water.cn` → 设置 → 配置文件，
在 **80 和 443 两个 `<VirtualHost>` 段内**、所有 `ProxyPass` 之后、
`FallbackResource /index.html` **之前**，各插入下面这段：

```apache
    # —— SEO：爬虫 UA 分流到后端 SSR（vhost 版：pattern 必须带前导 /）——
    # 注意：vhost（server context）下 RewriteRule 的 pattern 必须带前导 "/"，
    # 与 .htaccess（directory context）不同。站点现有的 WebSocket 规则 ^/ws 即为此写法。
    RewriteEngine On

    # 1) sitemap / robots：所有 UA 都走后端动态生成（本就是给爬虫看的）
    RewriteRule ^/sitemap\.xml$  http://127.0.0.1:8000/seo/sitemap.xml [P,L]
    RewriteRule ^/robots\.txt$   http://127.0.0.1:8000/seo/robots.txt  [P,L]

    # 2) 搜索引擎爬虫 UA：集中标记一处，新增爬虫只改本行
    #    含 Google-InspectionTool —— GSC「网址检查」工具用它，加上后你能直接在 GSC 看到 SEO 页面
    RewriteCond %{HTTP_USER_AGENT} (Baiduspider|Googlebot|Google-InspectionTool|bingbot|Bingpreview|360Spider|Sogou|YisouSpider|Bytespider|Yandex|DuckDuckBot|facebookexternalhit|Twitterbot|Slurp|Applebot) [NC]
    RewriteRule ^ - [E=SEO_CRAWLER:1]

    # 3) 爬虫专用：首页 → /seo/index
    RewriteCond %{ENV:SEO_CRAWLER} =1
    RewriteRule ^/$ http://127.0.0.1:8000/seo/index [P,L]

    # 4) 爬虫专用：分类页 → /seo/category/{slug}
    RewriteCond %{ENV:SEO_CRAWLER} =1
    RewriteRule ^/category/([^/]+)/?$ http://127.0.0.1:8000/seo/category/$1 [P,L]

    # 5) 爬虫专用：文章页 → /seo/article/{slug}（原规则，行为等价）
    RewriteCond %{ENV:SEO_CRAWLER} =1
    RewriteRule ^/article/([^/]+)/?$ http://127.0.0.1:8000/seo/article/$1 [P,L]
```

保存后执行 `apachectl -t` 检查语法，通过后 `apachectl graceful` 平滑重启。

> 两个方案只做其一。如果做了 A 又做 B，规则会重复执行（一般不会出错，但没必要）。

## 部署后验证

### 1. 后端路由直连（服务器上）

```bash
curl -s http://127.0.0.1:8000/seo/robots.txt | head -5
curl -s http://127.0.0.1:8000/seo/sitemap.xml | head -5
curl -s http://127.0.0.1:8000/seo/index | grep -o '<title>[^<]*</title>'
curl -s http://127.0.0.1:8000/seo/category/xinjiang | grep -o '<title>[^<]*</title>'
curl -s http://127.0.0.1:8000/seo/article/react_ji_chu__di_1_tian__huan_jing_da_jian_yu_di_yi_ge_zu_jian_ | head -20
```

后三条应看到完整的 `<title>`、meta 和正文 HTML。分类页 slug 按你实际分类填写。

### 2. 模拟爬虫访问（本机即可）

```bash
# 应返回完整 HTML（体积 10KB+，含 <article> 和正文）
curl -s -A "Mozilla/5.0 (compatible; Baiduspider/2.0)" \
  "https://blog.wow-water.cn/article/react_ji_chu__di_1_tian__huan_jing_da_jian_yu_di_yi_ge_zu_jian_" \
  | wc -c

# 首页 / 分类页爬虫版应返回完整 HTML（含 <title>、文章列表、JSON-LD）
curl -s -A "Mozilla/5.0 (compatible; Googlebot/2.1)" \
  "https://blog.wow-water.cn/" | grep -o '<title>[^<]*</title>'
curl -s -A "Mozilla/5.0 (compatible; Googlebot/2.1)" \
  "https://blog.wow-water.cn/category/xinjiang" | grep -o '<title>[^<]*</title>'

# 应返回 SPA 空壳（约 1105 字节）
curl -s -A "Mozilla/5.0 (Macintosh)" \
  "https://blog.wow-water.cn/article/react_ji_chu__di_1_tian__huan_jing_da_jian_yu_di_yi_ge_zu_jian_" \
  | wc -c

# 站点地图应是真 XML
curl -s "https://blog.wow-water.cn/sitemap.xml" | head -5
```

### 3. 确认普通用户不受影响

浏览器打开文章页，页面正常渲染、交互正常，无样式错乱。

## 回滚

删除 `.htaccess` 里追加的段落（或 vhost 里插入的段落），重启 Apache 即可。
后端路由保留不影响任何现有功能。
