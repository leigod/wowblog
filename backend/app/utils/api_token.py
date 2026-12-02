"""API 令牌工具：生成、哈希、scope 定义与校验。

设计约束：
- 令牌与登录 JWT 两套凭证并存，令牌专供本地 Agent / MCP；
- 明文前缀 wblive_，哈希用 SHA-256，库里不存明文；
- token:manage 不写入令牌 scope——令牌管理接口只认登录 JWT，杜绝"用令牌管令牌"；
- scope 按角色收敛：普通内容创建者仅可授予有限集，Admin 可授全部。
"""
import hashlib
import json
import secrets
from typing import Iterable

TOKEN_PREFIX = 'wblive_'

# 全部合法 scope
ALL_SCOPES = {
    'article:create',   # 创建文章（草稿）
    'article:update',   # 更新自己的文章
    'article:publish',  # 请求发布；站点审核开关开启时服务端仍强制转草稿
    'article:review',   # 审核放行/驳回待审核文章（仅 Admin）
    'media:upload',     # 上传图片
    'blog:read',        # 读取分类/平台系列等 blog 元数据（Admin 与 Author 均可授予）
    'docbook:write',    # 文档书创建/更新/列出（仅 Admin）
    'doc:write',        # 文档创建/更新/列出（仅 Admin）
}

# 高危 scope：仅 Admin 可授予。
# article:delete 当前无对应 MCP 工具，保留为后续扩展位； Blog 工作台不可见。
ADMIN_ONLY_SCOPES = {
    'article:delete',
    'article:review',
    'docbook:write',
    'doc:write',
}

ALL_SCOPES |= ADMIN_ONLY_SCOPES

# 普通内容创建者（Author 等）可授予的受限集
AGENT_SCOPES = ALL_SCOPES - ADMIN_ONLY_SCOPES


def generate_token() -> tuple[str, str, str]:
    """生成明文令牌，返回 (明文, sha256哈希, 用于展示的前缀)。"""
    plain = TOKEN_PREFIX + secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(plain.encode('utf-8')).hexdigest()
    return plain, token_hash, plain[:16]


def hash_token(plain: str) -> str:
    return hashlib.sha256(plain.encode('utf-8')).hexdigest()


def is_token_format(plain: str) -> bool:
    return bool(plain) and plain.startswith(TOKEN_PREFIX) and len(plain) > len(TOKEN_PREFIX) + 20


def scopes_to_json(scopes: Iterable[str]) -> str:
    return json.dumps(sorted(set(scopes)), ensure_ascii=False)


def json_to_scopes(raw: str | None) -> set[str]:
    if not raw:
        return set()
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return {str(x) for x in data}
    except (ValueError, TypeError):
        pass
    return set()


def validate_scopes(scopes: Iterable[str], is_admin: bool) -> tuple[bool, str]:
    """校验请求的 scope 是否合法且未越权。返回 (是否合法, 错误信息)。"""
    requested = set(scopes)
    if not requested:
        return False, '至少需要一个权限范围'
    unknown = requested - ALL_SCOPES
    if unknown:
        return False, f'未知权限范围: {", ".join(sorted(unknown))}'
    if not is_admin:
        forbidden = requested & ADMIN_ONLY_SCOPES
        if forbidden:
            return False, f'无权授予: {", ".join(sorted(forbidden))}'
    return True, ''


def allowed_scopes_for(is_admin: bool) -> set[str]:
    return set(ALL_SCOPES) if is_admin else set(AGENT_SCOPES)
