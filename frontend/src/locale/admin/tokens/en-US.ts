export default {
  title: 'API Tokens',
  subtitle_admin: 'Manage all site API tokens, assign owners and grant the full scope set.',
  subtitle_author: 'Manage your own API tokens for secure access from a local Agent / MCP.',
  create: 'Create token',
  edit_title: 'Edit token',
  save: 'Save',
  cancel: 'Cancel',
  copy: 'Copy token',
  plain_title: 'Token created',
  plain_done: "I've saved it, close",
  plain_hint:
    'This is the only time the plain token is shown. It cannot be viewed again — copy and store it now. If lost, revoke it and create a new one.',
  security_title: 'Security note',
  security_desc:
    'Tokens are only for calling business APIs from a local Agent / MCP and can never manage tokens. Token management accepts web sign-in only. The plain value is shown once; the database stores a hash only.',
  empty: 'No API tokens yet',
  col: {
    name: 'Name',
    owner: 'Owner',
    prefix: 'Prefix',
    scopes: 'Scopes',
    status: 'Status',
    created: 'Created',
    last_used: 'Last used',
    actions: 'Actions'
  },
  status: {
    active: 'Active',
    revoked: 'Revoked',
    expired: 'Expired'
  },
  action: {
    edit: 'Edit',
    revoke: 'Revoke',
    delete: 'Delete'
  },
  field: {
    name: 'Name',
    name_placeholder: 'e.g. Local Agent',
    name_required: 'Please enter a token name',
    name_length: 'Name cannot exceed 100 characters',
    scopes: 'Scopes',
    scopes_required: 'Select at least one scope',
    expires: 'Expires in',
    owner: 'Owner',
    owner_placeholder: 'Defaults to you',
    owner_tip: 'Leave empty to create it for yourself; only Admins can assign another user.'
  },
  expiry: {
    never: 'Never',
    days: '{n} days'
  },
  scope: {
    article_create: 'Create articles',
    article_update: 'Update articles',
    article_publish: 'Request publish',
    article_review: 'Review articles',
    media_upload: 'Upload media',
    blog_read: 'Read blog metadata',
    docbook_write: 'Manage docbooks',
    doc_write: 'Manage docs',
    article_delete: 'Delete articles'
  },
  scope_desc: {
    article_create: 'Create new articles (drafts) via the API',
    article_update: 'Update articles owned by the token owner',
    article_publish: 'Request publishing; the server still forces draft when site review is on',
    article_review: 'Approve or reject pending articles (Admins only)',
    media_upload: 'Upload images for article body and cover',
    blog_read: 'Read categories, platform series and other blog metadata',
    docbook_write: 'Create, update and list docbooks (Admins only)',
    doc_write: 'Create, update and list docs (Admins only)',
    article_delete: 'Delete articles (Admins only; no Agent tool yet)'
  },
  msg: {
    updated: 'Token updated',
    revoked: 'Token revoked',
    deleted: 'Token deleted',
    copied: 'Copied to clipboard',
    copy_failed: 'Copy failed, please copy manually'
  },
  revoke_confirm:
    'Revoke token "{name}"? Requests using this token will fail immediately afterwards.',
  delete_confirm: 'Permanently delete token "{name}"? This cannot be undone.',
  edit_tip: 'Expiry and owner cannot be changed after creation; revoke and recreate to adjust them.'
}
