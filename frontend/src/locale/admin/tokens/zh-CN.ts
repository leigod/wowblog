export default {
  title: 'API 令牌',
  subtitle_admin: '管理全站 API 令牌，可指定归属用户并授予完整权限。',
  subtitle_author: '管理你自己的 API 令牌，供本地 Agent / MCP 安全访问。',
  create: '创建令牌',
  edit_title: '编辑令牌',
  save: '保存',
  cancel: '取消',
  copy: '复制令牌',
  plain_title: '令牌已创建',
  plain_done: '我已保存，关闭',
  plain_hint:
    '这是唯一的明文展示机会。关闭后无法再次查看，请立即复制并妥善保存；遗失请吊销后重建。',
  security_title: '安全说明',
  security_desc:
    '令牌仅供本地 Agent / MCP 调用业务接口，不能用来管理令牌；令牌管理只认网页登录态。明文只在创建时显示一次，数据库仅保存哈希。',
  empty: '还没有 API 令牌',
  col: {
    name: '名称',
    owner: '归属用户',
    prefix: '令牌前缀',
    scopes: '权限范围',
    status: '状态',
    created: '创建时间',
    last_used: '最近使用',
    actions: '操作'
  },
  status: {
    active: '有效',
    revoked: '已吊销',
    expired: '已过期'
  },
  action: {
    edit: '编辑',
    revoke: '吊销',
    delete: '删除'
  },
  field: {
    name: '名称',
    name_placeholder: '例如：本地 Agent',
    name_required: '请输入令牌名称',
    name_length: '名称不能超过 100 个字符',
    scopes: '权限范围',
    scopes_required: '至少选择一个权限范围',
    expires: '有效期',
    owner: '归属用户',
    owner_placeholder: '默认当前用户',
    owner_tip: '留空表示创建给自己；仅管理员可指定其他用户。'
  },
  expiry: {
    never: '永不过期',
    days: '{n} 天'
  },
  scope: {
    article_create: '创建文章',
    article_update: '更新文章',
    article_publish: '请求发布',
    article_review: '审核文章',
    media_upload: '上传图片',
    blog_read: '读取博客元数据',
    docbook_write: '管理文档书',
    doc_write: '管理文档',
    article_delete: '删除文章'
  },
  scope_desc: {
    article_create: '通过接口新建文章（草稿）',
    article_update: '修改自己名下的文章',
    article_publish: '请求发布；站点开启审核时服务端仍强制转草稿',
    article_review: '放行或驳回待审核文章（仅管理员可授予）',
    media_upload: '上传正文/封面图片',
    blog_read: '读取分类、平台系列等博客元数据',
    docbook_write: '创建、更新、列出文档书（仅管理员可授予）',
    doc_write: '创建、更新、列出文档（仅管理员可授予）',
    article_delete: '删除文章（仅管理员可授予，当前无对应 Agent 工具）'
  },
  msg: {
    updated: '令牌已更新',
    revoked: '令牌已吊销',
    deleted: '令牌已删除',
    copied: '已复制到剪贴板',
    copy_failed: '复制失败，请手动复制'
  },
  revoke_confirm: '确定吊销令牌「{name}」吗？吊销后使用该令牌的请求会立即失败。',
  delete_confirm: '确定永久删除令牌「{name}」吗？此操作不可恢复。',
  edit_tip: '有效期与归属用户创建后不可修改；如需调整请吊销后重建。'
}
