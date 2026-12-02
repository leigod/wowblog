<template>
  <div class="token-page">
    <div class="page-header">
      <div>
        <h1>{{ t('admin.tokens.title') }}</h1>
        <p>{{ isAdmin ? t('admin.tokens.subtitle_admin') : t('admin.tokens.subtitle_author') }}</p>
      </div>
      <el-button type="primary" @click="openCreateDialog">
        <el-icon><Plus /></el-icon>
        {{ t('admin.tokens.create') }}
      </el-button>
    </div>

    <el-alert type="warning" :closable="false" show-icon class="security-alert">
      <template #title>{{ t('admin.tokens.security_title') }}</template>
      <div>{{ t('admin.tokens.security_desc') }}</div>
    </el-alert>

    <el-card class="list-card" v-loading="loading">
      <el-empty
        v-if="!loading && tokens.length === 0"
        :description="t('admin.tokens.empty')"
      >
        <template #image>
          <el-icon :size="56" color="var(--el-text-color-placeholder)"><Key /></el-icon>
        </template>
      </el-empty>

      <el-table v-else :data="tokens" style="width: 100%" row-key="id" table-layout="auto">
        <el-table-column prop="name" :label="t('admin.tokens.col.name')" min-width="140" />
        <el-table-column v-if="isAdmin" :label="t('admin.tokens.col.owner')" min-width="130">
          <template #default="{ row }">
            {{ row.owner_username || (row.owner_id ? `#${row.owner_id}` : '-') }}
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.tokens.col.prefix')" min-width="190">
          <template #default="{ row }">
            <code class="token-prefix">{{ row.prefix }}…</code>
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.tokens.col.scopes')" min-width="260">
          <template #default="{ row }">
            <el-tag
              v-for="s in row.scopes"
              :key="s"
              size="small"
              type="info"
              class="scope-tag"
            >
              {{ scopeLabel(s) }}
            </el-tag>
            <span v-if="!row.scopes.length">-</span>
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.tokens.col.status')" width="100">
          <template #default="{ row }">
            <el-tag v-if="row.revoked" type="danger" size="small">
              {{ t('admin.tokens.status.revoked') }}
            </el-tag>
            <el-tag v-else-if="row.expired" type="warning" size="small">
              {{ t('admin.tokens.status.expired') }}
            </el-tag>
            <el-tag v-else type="success" size="small">
              {{ t('admin.tokens.status.active') }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.tokens.col.created')" min-width="160">
          <template #default="{ row }">{{ formatTime(row.createtime) }}</template>
        </el-table-column>
        <el-table-column :label="t('admin.tokens.col.last_used')" min-width="160">
          <template #default="{ row }">
            {{ row.last_used_at ? formatTime(row.last_used_at) : '-' }}
          </template>
        </el-table-column>
        <el-table-column :label="t('admin.tokens.col.actions')" width="170" fixed="right">
          <template #default="{ row }">
            <el-button text size="small" type="primary" @click="openEditDialog(row)">
              {{ t('admin.tokens.action.edit') }}
            </el-button>
            <el-button
              text
              size="small"
              type="warning"
              :disabled="!!row.revoked"
              @click="handleRevoke(row)"
            >
              {{ t('admin.tokens.action.revoke') }}
            </el-button>
            <el-button text size="small" type="danger" @click="handleDelete(row)">
              {{ t('admin.tokens.action.delete') }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新建 / 编辑 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? t('admin.tokens.edit_title') : t('admin.tokens.create')"
      width="560px"
      @closed="resetForm"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item :label="t('admin.tokens.field.name')" prop="name">
          <el-input
            v-model="form.name"
            maxlength="100"
            :placeholder="t('admin.tokens.field.name_placeholder')"
          />
        </el-form-item>

        <el-form-item :label="t('admin.tokens.field.scopes')" prop="scopes">
          <el-checkbox-group v-model="form.scopes" class="scope-group">
            <el-checkbox
              v-for="opt in scopeOptions"
              :key="opt.value"
              :value="opt.value"
              class="scope-option"
            >
              <span>{{ t(opt.labelKey) }}</span>
              <span class="scope-desc">{{ t(opt.descKey) }}</span>
            </el-checkbox>
          </el-checkbox-group>
        </el-form-item>

        <el-form-item v-if="!editingId" :label="t('admin.tokens.field.expires')">
          <el-select v-model="form.expires_in_days" style="width: 100%">
            <el-option :value="0" :label="t('admin.tokens.expiry.never')" />
            <el-option
              v-for="d in [30, 90, 180, 365]"
              :key="d"
              :value="d"
              :label="t('admin.tokens.expiry.days', { n: d })"
            />
          </el-select>
        </el-form-item>

        <el-form-item v-if="isAdmin && !editingId" :label="t('admin.tokens.field.owner')">
          <el-select
            v-model="form.user_id"
            filterable
            clearable
            :placeholder="t('admin.tokens.field.owner_placeholder')"
            style="width: 100%"
          >
            <el-option
              v-for="u in userOptions"
              :key="u.id"
              :value="u.id"
              :label="u.full_name ? `${u.full_name} (@${u.username})` : u.username"
            />
          </el-select>
          <div class="form-tip">{{ t('admin.tokens.field.owner_tip') }}</div>
        </el-form-item>

        <el-alert
          v-if="editingId"
          type="info"
          :closable="false"
          show-icon
          class="edit-tip"
        >
          {{ t('admin.tokens.edit_tip') }}
        </el-alert>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">{{ t('admin.tokens.cancel') }}</el-button>
        <el-button type="primary" :loading="saving" @click="handleSubmit">
          {{ editingId ? t('admin.tokens.save') : t('admin.tokens.create') }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 明文令牌：仅创建成功时展示一次，关闭即销毁 -->
    <el-dialog
      v-model="plainVisible"
      :title="t('admin.tokens.plain_title')"
      width="560px"
      :close-on-click-modal="false"
      @closed="plainToken = ''"
    >
      <el-alert type="warning" :closable="false" show-icon class="plain-alert">
        <template #title>{{ t('admin.tokens.plain_hint') }}</template>
      </el-alert>
      <div class="plain-token">{{ plainToken }}</div>
      <template #footer>
        <el-button @click="copyText(plainToken)">{{ t('admin.tokens.copy') }}</el-button>
        <el-button type="primary" @click="plainVisible = false">
          {{ t('admin.tokens.plain_done') }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { Plus, Key } from '@element-plus/icons-vue'
import {
  listTokens,
  createToken,
  updateToken,
  revokeToken,
  deleteToken,
  type ApiTokenItem
} from '@/api/services/tokens'
import { getUserList } from '@/api/services/users'

const props = defineProps<{
  /** Admin 可管全部令牌并指定归属用户；Author 仅自己的受限令牌 */
  isAdmin: boolean
}>()

const { t, locale } = useI18n()

interface ScopeOption {
  value: string
  labelKey: string
  descKey: string
}

const baseScopes: ScopeOption[] = [
  {
    value: 'article:create',
    labelKey: 'admin.tokens.scope.article_create',
    descKey: 'admin.tokens.scope_desc.article_create'
  },
  {
    value: 'article:update',
    labelKey: 'admin.tokens.scope.article_update',
    descKey: 'admin.tokens.scope_desc.article_update'
  },
  {
    value: 'article:publish',
    labelKey: 'admin.tokens.scope.article_publish',
    descKey: 'admin.tokens.scope_desc.article_publish'
  },
  {
    value: 'media:upload',
    labelKey: 'admin.tokens.scope.media_upload',
    descKey: 'admin.tokens.scope_desc.media_upload'
  },
  {
    value: 'blog:read',
    labelKey: 'admin.tokens.scope.blog_read',
    descKey: 'admin.tokens.scope_desc.blog_read'
  }
]

const adminScopes: ScopeOption[] = [
  ...baseScopes,
  {
    value: 'article:review',
    labelKey: 'admin.tokens.scope.article_review',
    descKey: 'admin.tokens.scope_desc.article_review'
  },
  {
    value: 'docbook:write',
    labelKey: 'admin.tokens.scope.docbook_write',
    descKey: 'admin.tokens.scope_desc.docbook_write'
  },
  {
    value: 'doc:write',
    labelKey: 'admin.tokens.scope.doc_write',
    descKey: 'admin.tokens.scope_desc.doc_write'
  },
  {
    value: 'article:delete',
    labelKey: 'admin.tokens.scope.article_delete',
    descKey: 'admin.tokens.scope_desc.article_delete'
  }
]

const scopeOptions = computed(() => (props.isAdmin ? adminScopes : baseScopes))
const allScopeOptions = [...adminScopes]

const scopeLabel = (value: string) => {
  const found = allScopeOptions.find((s) => s.value === value)
  return found ? t(found.labelKey) : value
}

const loading = ref(false)
const saving = ref(false)
const tokens = ref<ApiTokenItem[]>([])
const userOptions = ref<{ id: number; username: string; full_name?: string }[]>([])

const dialogVisible = ref(false)
const editingId = ref<number | null>(null)
const formRef = ref<FormInstance>()

const form = reactive({
  name: '',
  scopes: [] as string[],
  /** 0 表示永不过期；提交时转成 null */
  expires_in_days: 0,
  user_id: null as number | null
})

const rules = computed<FormRules>(() => ({
  name: [
    { required: true, message: t('admin.tokens.field.name_required'), trigger: 'blur' },
    { max: 100, message: t('admin.tokens.field.name_length'), trigger: 'blur' }
  ],
  scopes: [
    {
      validator: (_rule: unknown, value: string[], callback: (e?: Error) => void) => {
        if (!value || value.length === 0) {
          callback(new Error(t('admin.tokens.field.scopes_required')))
        } else {
          callback()
        }
      },
      trigger: 'change'
    }
  ]
}))

const loadList = async () => {
  loading.value = true
  try {
    const res = await listTokens()
    if (res.code === 1 && res.data) {
      tokens.value = res.data.items || []
    }
  } catch (error) {
    console.error('load tokens failed:', error)
  } finally {
    loading.value = false
  }
}

const loadUsers = async () => {
  if (!props.isAdmin) return
  try {
    const res = await getUserList({ page: 1, page_size: 200 })
    if (res.code === 1 && res.data) {
      userOptions.value = (res.data as any).users || []
    }
  } catch (error) {
    console.error('load users for token owner failed:', error)
  }
}

const resetForm = () => {
  editingId.value = null
  form.name = ''
  form.scopes = []
  form.expires_in_days = 0
  form.user_id = null
  formRef.value?.resetFields()
}

const openCreateDialog = () => {
  resetForm()
  dialogVisible.value = true
}

const openEditDialog = (item: ApiTokenItem) => {
  resetForm()
  editingId.value = item.id
  form.name = item.name
  // 已吊销/高危 scope 若不在当前角色允许集合内，仍保留显示，避免编辑时静默丢失
  const allowed = new Set(scopeOptions.value.map((s) => s.value))
  form.scopes = item.scopes.filter((s) => allowed.has(s))
  dialogVisible.value = true
}

const handleSubmit = async () => {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch {
    return
  }

  saving.value = true
  try {
    if (editingId.value) {
      const res = await updateToken(editingId.value, {
        name: form.name,
        scopes: form.scopes
      })
      if (res.code === 1) {
        ElMessage.success(t('admin.tokens.msg.updated'))
        dialogVisible.value = false
        loadList()
      }
      return
    }

    const payload = {
      name: form.name,
      scopes: form.scopes,
      expires_in_days: form.expires_in_days ? form.expires_in_days : null,
      user_id: props.isAdmin ? form.user_id : undefined
    }
    const res = await createToken(payload)
    if (res.code === 1 && res.data) {
      dialogVisible.value = false
      plainToken.value = res.data.token
      plainVisible.value = true
      loadList()
    }
  } catch (error) {
    console.error('save token failed:', error)
  } finally {
    saving.value = false
  }
}

const handleRevoke = (item: ApiTokenItem) => {
  ElMessageBox.confirm(
    t('admin.tokens.revoke_confirm', { name: item.name }),
    t('admin.tokens.title'),
    {
      confirmButtonText: t('admin.tokens.action.revoke'),
      cancelButtonText: t('admin.tokens.cancel'),
      type: 'warning'
    }
  )
    .then(async () => {
      try {
        const res = await revokeToken(item.id)
        if (res.code === 1) {
          ElMessage.success(t('admin.tokens.msg.revoked'))
          loadList()
        }
      } catch (error) {
        console.error('revoke token failed:', error)
      }
    })
    .catch(() => {})
}

const handleDelete = (item: ApiTokenItem) => {
  ElMessageBox.confirm(
    t('admin.tokens.delete_confirm', { name: item.name }),
    t('admin.tokens.title'),
    {
      confirmButtonText: t('admin.tokens.action.delete'),
      cancelButtonText: t('admin.tokens.cancel'),
      type: 'warning'
    }
  )
    .then(async () => {
      try {
        const res = await deleteToken(item.id)
        if (res.code === 1) {
          ElMessage.success(t('admin.tokens.msg.deleted'))
          loadList()
        }
      } catch (error) {
        console.error('delete token failed:', error)
      }
    })
    .catch(() => {})
}

const plainVisible = ref(false)
const plainToken = ref('')

const copyText = async (text: string) => {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success(t('admin.tokens.msg.copied'))
  } catch {
    // 非安全上下文（http）下 clipboard API 不可用，退回 execCommand
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    ElMessage[ok ? 'success' : 'error'](
      ok ? t('admin.tokens.msg.copied') : t('admin.tokens.msg.copy_failed')
    )
  }
}

const formatTime = (timestamp: number | null) => {
  if (!timestamp) return '-'
  const lang = locale.value === 'zh-CN' ? 'zh-CN' : 'en-US'
  return new Date(timestamp * 1000).toLocaleString(lang)
}

onMounted(() => {
  loadList()
  loadUsers()
})
</script>

<style scoped>
.token-page {
  padding: 20px;
  max-width: 1200px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  margin-bottom: 16px;
  padding-bottom: 15px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  gap: 16px;
}

.page-header h1 {
  margin: 0 0 5px;
  font-size: 24px;
  font-weight: 600;
}

.page-header p {
  margin: 0;
  color: var(--el-text-color-secondary);
  font-size: 14px;
}

.security-alert {
  margin-bottom: 16px;
}

.list-card {
  border-radius: 8px;
}

.token-prefix {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.scope-tag {
  margin: 2px 4px 2px 0;
}

.scope-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
}

.scope-option {
  height: auto;
  align-items: flex-start;
  margin-right: 0;
}

.scope-desc {
  display: block;
  font-size: 12px;
  line-height: 1.4;
  color: var(--el-text-color-secondary);
  white-space: normal;
}

.form-tip {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.4;
  margin-top: 2px;
}

.edit-tip {
  margin-top: 4px;
}

.plain-alert {
  margin-bottom: 16px;
}

.plain-token {
  padding: 12px;
  border-radius: 6px;
  background: var(--el-fill-color-light);
  color: var(--el-text-color-primary);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
  line-height: 1.6;
  word-break: break-all;
  user-select: all;
}
</style>
