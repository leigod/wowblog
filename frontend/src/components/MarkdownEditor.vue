<template>
  <div class="markdown-editor" v-if="editor" @click.stop>
    <!-- 工具栏 -->
    <div class="editor-toolbar" @click.stop>
      <button type="button" @click.stop.prevent="safeCommand('toggleBold')"
        :class="{ 'is-active': editor.isActive('bold') }" class="toolbar-btn" title="粗体 (Ctrl+B)">
        <strong>B</strong>
      </button>
      <button type="button" @click.stop.prevent="safeCommand('toggleItalic')"
        :class="{ 'is-active': editor.isActive('italic') }" class="toolbar-btn" title="斜体 (Ctrl+I)">
        <em>I</em>
      </button>
      <button type="button" @click.stop.prevent="safeCommand('toggleStrike')"
        :class="{ 'is-active': editor.isActive('strike') }" class="toolbar-btn" title="删除线">
        <s>S</s>
      </button>
      <button type="button" @click.stop.prevent="safeCommand('toggleCode')"
        :class="{ 'is-active': editor.isActive('code') }" class="toolbar-btn" title="行内代码">
        &lt;/&gt;
      </button>

      <div class="toolbar-divider"></div>

      <button type="button" @click.stop.prevent="safeCommand('toggleHeading', { level: 1 })"
        :class="{ 'is-active': editor.isActive('heading', { level: 1 }) }" class="toolbar-btn" title="标题 1">
        H1
      </button>
      <button type="button" @click.stop.prevent="safeCommand('toggleHeading', { level: 2 })"
        :class="{ 'is-active': editor.isActive('heading', { level: 2 }) }" class="toolbar-btn" title="标题 2">
        H2
      </button>
      <button type="button" @click.stop.prevent="safeCommand('toggleHeading', { level: 3 })"
        :class="{ 'is-active': editor.isActive('heading', { level: 3 }) }" class="toolbar-btn" title="标题 3">
        H3
      </button>

      <div class="toolbar-divider"></div>

      <button type="button" @click.stop.prevent="safeCommand('toggleBulletList')"
        :class="{ 'is-active': editor.isActive('bulletList') }" class="toolbar-btn" title="无序列表">
        <IconifyIcon icon="lucide:list" color="#606266" />
      </button>
      <button type="button" @click.stop.prevent="safeCommand('toggleOrderedList')"
        :class="{ 'is-active': editor.isActive('orderedList') }" class="toolbar-btn" title="有序列表">
        <IconifyIcon icon="lucide:list-ordered" color="#606266" />
      </button>
      <button type="button" @click.stop.prevent="safeCommand('toggleBlockquote')"
        :class="{ 'is-active': editor.isActive('blockquote') }" class="toolbar-btn" title="引用">
        <IconifyIcon icon="lucide:quote" color="#606266" />
      </button>
      <button type="button" @click.stop.prevent="safeCommand('toggleCodeBlock')"
        :class="{ 'is-active': editor.isActive('codeBlock') }" class="toolbar-btn" title="代码块">
        &lt;&gt;
      </button>

      <div class="toolbar-divider"></div>

      <button type="button" @click.stop.prevent="setLink" class="toolbar-btn"
        :class="{ 'is-active': editor.isActive('link') }" title="插入链接">
        <IconifyIcon icon="lucide:link" color="#606266" />
      </button>
      <button type="button" @click.stop.prevent="insertTable" class="toolbar-btn"
        :class="{ 'is-active': editor.isActive('table') }" title="插入表格">
        <IconifyIcon icon="lucide:table-2" color="#606266" />
      </button>

      <div class="toolbar-divider"></div>

      <button type="button" @click.stop.prevent="insertImage" class="toolbar-btn" title="从URL插入图片">
        <IconifyIcon icon="lucide:image" color="#606266" />
      </button>
      <button type="button" @click.stop.prevent="uploadImage" class="toolbar-btn" title="上传图片">
        <IconifyIcon icon="lucide:image-up" color="#606266" />
      </button>

      <div class="toolbar-divider"></div>

      <button type="button" @click.stop.prevent="safeCommand('setHorizontalRule')" class="toolbar-btn" title="分割线">
        ―
      </button>
      <button type="button" @click.stop.prevent="safeCommand('undo')" class="toolbar-btn" title="撤销 (Ctrl+Z)"
        :disabled="!editor.can().undo()">
        <IconifyIcon icon="lucide:undo" color="#606266" />
      </button>
      <button type="button" @click.stop.prevent="safeCommand('redo')" class="toolbar-btn" title="重做 (Ctrl+Shift+Z)"
        :disabled="!editor.can().redo()">
        <IconifyIcon icon="lucide:redo" color="#606266" />
      </button>
    </div>

    <!-- 编辑器内容 -->
    <editor-content :editor="editor" class="editor-content" />

    <!-- 表格气泡菜单：光标在表格内时出现，可增删行列与删除表格 -->
    <bubble-menu
      v-if="editor"
      :editor="editor"
      plugin-key="markdownEditorTableMenu"
      :tippy-options="{ duration: 100 }"
      :should-show="() => editor?.isActive('table') ?? false"
    >
      <div class="md-editor-table-bubble">
        <button type="button" title="左侧插入列" @click.stop.prevent="tableCommand('addColumnBefore')">
          列前+
        </button>
        <button type="button" title="右侧插入列" @click.stop.prevent="tableCommand('addColumnAfter')">
          列后+
        </button>
        <button type="button" title="删除当前列" @click.stop.prevent="tableCommand('deleteColumn')">
          列 -
        </button>
        <span class="md-editor-table-bubble-sep"></span>
        <button type="button" title="上方插入行" @click.stop.prevent="tableCommand('addRowBefore')">
          行前+
        </button>
        <button type="button" title="下方插入行" @click.stop.prevent="tableCommand('addRowAfter')">
          行后+
        </button>
        <button type="button" title="删除当前行" @click.stop.prevent="tableCommand('deleteRow')">
          行 -
        </button>
        <span class="md-editor-table-bubble-sep"></span>
        <button
          type="button"
          class="is-danger"
          title="删除表格"
          @click.stop.prevent="tableCommand('deleteTable')"
        >
          删表
        </button>
      </div>
    </bubble-menu>

    <!-- 提示 -->
    <div class="editor-hint">
      支持 Markdown 语法：# 标题、**粗体**、*斜体*、`代码`、> 引用、- 列表、[文字](链接)、| 表格 |（可粘贴 Markdown 表格；光标置于表格内可增删行列）
    </div>

    <!-- 链接对话框 -->
    <el-dialog v-model="dialogLinkVisible" title="插入链接" width="500">
      <el-form :model="linkForm" label-width="90px">
        <el-form-item label="显示文字">
          <el-input v-model="linkForm.text" placeholder="留空则使用选中的文字" />
        </el-form-item>
        <el-form-item label="链接地址">
          <el-input v-model="linkForm.url" placeholder="https://example.com" />
        </el-form-item>
        <el-form-item label="新窗口打开">
          <el-switch v-model="linkForm.newWindow" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogLinkVisible = false">取消</el-button>
        <el-button type="primary" @click="onSubmitLink">确认</el-button>
      </template>
    </el-dialog>

    <!-- 插入表格对话框：行列数可指定，不再固定 3×3 -->
    <el-dialog v-model="dialogTableVisible" title="插入表格" width="420">
      <el-form :model="tableForm" label-width="90px">
        <el-form-item label="行数">
          <el-input-number v-model="tableForm.rows" :min="1" :max="20" />
        </el-form-item>
        <el-form-item label="列数">
          <el-input-number v-model="tableForm.cols" :min="1" :max="20" />
        </el-form-item>
        <el-form-item label="包含表头">
          <el-switch v-model="tableForm.withHeaderRow" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogTableVisible = false">取消</el-button>
        <el-button type="primary" @click="onSubmitTable">插入</el-button>
      </template>
    </el-dialog>

    <!-- URL插入图片对话框 -->
    <el-dialog v-model="dialogInsertImageVisible" title="从URL插入图片" width="500">
      <el-form :model="insertImageForm">
        <el-form-item label="URL">
          <el-input v-model="insertImageForm.url" placeholder="请输入图片URL" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogInsertImageVisible = false">取消</el-button>
        <el-button type="primary" @click="onSubmitInsertImage">确认</el-button>
      </template>
    </el-dialog>

    <!-- 上传图片对话框 -->
    <el-dialog v-model="dialogUploadImageVisible" title="上传图片" width="500">
      <el-upload drag :auto-upload="false" :on-change="handleFileChange" :show-file-list="false"
        accept="image/jpeg,image/jpg,image/png,image/gif">
        <el-icon class="el-icon--upload">
          <UploadFilled />
        </el-icon>
        <div class="el-upload__text">
          拖拽文件到此处或 <em>点击上传</em>
        </div>
        <template #tip>
          <div class="el-upload__tip">
            支持 JPG、PNG、GIF 格式，文件大小不超过 2MB
          </div>
        </template>
      </el-upload>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { BubbleMenu, useEditor, EditorContent } from '@tiptap/vue-3'
import { Extension, InputRule } from '@tiptap/core'
import StarterKit from '@tiptap/starter-kit'
import Placeholder from '@tiptap/extension-placeholder'
import Link from '@tiptap/extension-link'
import Image from '@tiptap/extension-image'
import Table from '@tiptap/extension-table'
import TableRow from '@tiptap/extension-table-row'
import TableHeader from '@tiptap/extension-table-header'
import TableCell from '@tiptap/extension-table-cell'
import CodeBlockLowlight from '@tiptap/extension-code-block-lowlight'
import { all, createLowlight } from 'lowlight'
import MarkdownIt from 'markdown-it'
import IconifyIcon from '@/components/IconIfy.vue'
import { uploadFile } from '@/api/services/common'

// 创建 lowlight 实例
const lowlight = createLowlight(all)

// 用于把粘贴的 Markdown 表格/链接转为 HTML
const md = new MarkdownIt({ html: false, linkify: true, breaks: true })

/**
 * Tiptap 自带的 Link 扩展只支持裸 URL 自动识别（linkifyjs），
 * 不认 [文字](url) 这种 Markdown 语法。这里补一条输入规则：
 * 输入完整 [文字](url) 后自动转成真正的链接 mark。
 */
const MarkdownLink = Extension.create({
  name: 'markdownLink',
  addInputRules() {
    const linkType = this.editor.schema.marks.link
    if (!linkType) return []
    return [
      new InputRule({
        find: /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/,
        handler: ({ state, range, match }) => {
          const { tr } = state
          const text = match[1]
          const href = match[2]
          const node = state.schema.text(text, [linkType.create({ href })])
          tr.replaceWith(range.from, range.to, node)
        }
      })
    ]
  }
})

/**
 * 判断粘贴的纯文本是否为 Markdown 表格：
 * 至少两行，且存在由 | 与 - 组成的分隔行（如 |---|---|）
 */
const isMarkdownTable = (text: string): boolean => {
  const lines = text.trim().split(/\r?\n/)
  if (lines.length < 2) return false
  return lines.some((line) => /^\s*\|?[\s|:-]*-[\s|:-]*\|?\s*$/.test(line) && line.includes('|'))
    && lines.some((line) => line.includes('|') && !/^\s*\|?[\s|:-]*-[\s|:-]*\|?\s*$/.test(line))
}

/**
 * 判断粘贴的纯文本是否为 Markdown 链接（[文字](url)）
 */
const isMarkdownLink = (text: string): boolean =>
  /\[[^\]]+\]\(https?:\/\/[^\s)]+\)/.test(text)

interface Props {
  modelValue: string
  placeholder?: string
}

interface Emits {
  (e: 'update:modelValue', value: string): void
}

const props = withDefaults(defineProps<Props>(), {
  placeholder: '输入内容...（支持 Markdown 快捷键）'
})

const emit = defineEmits<Emits>()

// 图片对话框状态
const dialogInsertImageVisible = ref(false)
const dialogUploadImageVisible = ref(false)
const insertImageForm = reactive({
  url: ''
})

// 链接对话框状态
const dialogLinkVisible = ref(false)
const linkForm = reactive({
  text: '',
  url: '',
  newWindow: false
})

// 插入表格对话框状态
const dialogTableVisible = ref(false)
const tableForm = reactive({
  rows: 3,
  cols: 3,
  withHeaderRow: true
})

const editor = useEditor({
  content: props.modelValue || '',
  extensions: [
    StarterKit.configure({
      heading: {
        levels: [1, 2, 3, 4, 5, 6]
      },
      codeBlock: false // 禁用默认的 codeBlock，使用 CodeBlockLowlight
    }),
    CodeBlockLowlight.configure({
      lowlight
    }),
    Placeholder.configure({
      placeholder: props.placeholder,
      emptyEditorClass: 'is-editor-empty'
    }),
    Link.configure({
      openOnClick: false,
      autolink: true,
      linkOnPaste: true
    }),
    MarkdownLink,
    Image,
    Table.configure({
      resizable: true,
      lastColumnResizable: true
    }),
    TableRow,
    TableHeader,
    TableCell
  ],
  editorProps: {
    handlePaste: (view, event) => {
      const text = event.clipboardData?.getData('text/plain') || ''
      if (!isMarkdownTable(text) && !isMarkdownLink(text)) return false

      const html = md.render(text)
      // 延后一拍插入，避免在 paste 事件处理中改动视图状态
      setTimeout(() => {
        if (editor.value) {
          editor.value.chain().focus().insertContent(html).run()
        }
      }, 0)
      return true
    }
  },
  onUpdate: ({ editor }) => {
    try {
      const html = editor.getHTML()
      emit('update:modelValue', html)
    } catch (e) {
      console.error('Editor update error:', e)
    }
  },
  onCreate: () => {
    // 确保编辑器正确初始化
    console.log('Editor created')
  }
})

// 安全执行命令
const safeCommand = (command: string, ...args: any[]) => {
  if (!editor.value) {
    console.warn('Editor not initialized')
    return false
  }

  try {
    const chain = editor.value.chain().focus()

    switch (command) {
      case 'toggleBold':
        chain.toggleBold().run()
        break
      case 'toggleItalic':
        chain.toggleItalic().run()
        break
      case 'toggleStrike':
        chain.toggleStrike().run()
        break
      case 'toggleCode':
        chain.toggleCode().run()
        break
      case 'toggleHeading':
        chain.toggleHeading(args[0]).run()
        break
      case 'toggleBulletList':
        chain.toggleBulletList().run()
        break
      case 'toggleOrderedList':
        chain.toggleOrderedList().run()
        break
      case 'toggleBlockquote':
        chain.toggleBlockquote().run()
        break
      case 'toggleCodeBlock':
        chain.toggleCodeBlock().run()
        break
      case 'setHorizontalRule':
        chain.setHorizontalRule().run()
        break
      case 'undo':
        if (editor.value.can().undo()) {
          chain.undo().run()
        }
        break
      case 'redo':
        if (editor.value.can().redo()) {
          chain.redo().run()
        }
        break
    }
    return true
  } catch (e) {
    console.error(`Command error (${command}):`, e)
    return false
  }
}

// 插入链接：优先用选中的文字，否则用弹窗输入的显示文字
const setLink = () => {
  if (!editor.value) return
  linkForm.text = editor.value.state.doc.textBetween(
    editor.value.state.selection.from,
    editor.value.state.selection.to,
    ' '
  )
  linkForm.url = editor.value.getAttributes('link').href || ''
  linkForm.newWindow = editor.value.getAttributes('link').target === '_blank'
  dialogLinkVisible.value = true
}

const onSubmitLink = () => {
  if (!editor.value) return
  dialogLinkVisible.value = false

  const url = linkForm.url.trim()
  if (!url) {
    ElMessage.warning('请输入链接地址')
    return
  }

  const attrs = { href: url, target: linkForm.newWindow ? '_blank' : null }
  const text = linkForm.text.trim()
  const chain = editor.value.chain().focus().extendMarkRange('link')

  if (text) {
    chain.insertContent({ type: 'text', text, marks: [{ type: 'link', attrs }] }).run()
  } else {
    chain.setLink(attrs).run()
  }
}

// 插入表格：弹窗指定行列数，不再固定 3×3
const insertTable = () => {
  if (!editor.value) return
  tableForm.rows = 3
  tableForm.cols = 3
  tableForm.withHeaderRow = true
  dialogTableVisible.value = true
}

const onSubmitTable = () => {
  if (!editor.value) return
  const rows = Math.min(20, Math.max(1, Number(tableForm.rows) || 3))
  const cols = Math.min(20, Math.max(1, Number(tableForm.cols) || 3))
  dialogTableVisible.value = false
  editor.value.chain().focus().insertTable({ rows, cols, withHeaderRow: tableForm.withHeaderRow }).run()
}

// 表格气泡菜单命令
type TableCommand =
  | 'addColumnBefore'
  | 'addColumnAfter'
  | 'deleteColumn'
  | 'addRowBefore'
  | 'addRowAfter'
  | 'deleteRow'
  | 'deleteTable'

const tableCommand = (command: TableCommand) => {
  if (!editor.value) return
  const chain = editor.value.chain().focus()
  switch (command) {
    case 'addColumnBefore':
      chain.addColumnBefore().run()
      break
    case 'addColumnAfter':
      chain.addColumnAfter().run()
      break
    case 'deleteColumn':
      chain.deleteColumn().run()
      break
    case 'addRowBefore':
      chain.addRowBefore().run()
      break
    case 'addRowAfter':
      chain.addRowAfter().run()
      break
    case 'deleteRow':
      chain.deleteRow().run()
      break
    case 'deleteTable':
      chain.deleteTable().run()
      break
  }
}

// 从URL插入图片
const insertImage = () => {
  insertImageForm.url = ''
  dialogInsertImageVisible.value = true
}

// 确认URL插入
const onSubmitInsertImage = () => {
  if (!editor.value) return

  dialogInsertImageVisible.value = false

  if (!insertImageForm.url) {
    ElMessage.warning('请输入图片URL')
    return
  }

  editor.value.chain().focus().setImage({ src: insertImageForm.url }).run()
}

// 上传图片
const uploadImage = () => {
  dialogUploadImageVisible.value = true
}

// 处理文件选择 - 上传到服务器（服务端自动加水印）并插入编辑器
const handleFileChange = async (file: any) => {
  const rawFile = file.raw

  // 验证文件类型
  const allowedTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif']
  if (!allowedTypes.includes(rawFile.type)) {
    ElMessage.error('只能上传 JPG、PNG、GIF 格式的图片！')
    return
  }

  // 验证文件大小（与后端上传接口 2MB 限制一致）
  if (rawFile.size / 1024 / 1024 > 2) {
    ElMessage.error('图片大小不能超过 2MB！')
    return
  }

  try {
    const res = await uploadFile({ file: rawFile })
    if (res.code === 1 && res.data?.url) {
      if (editor.value) {
        editor.value.chain().focus().setImage({ src: res.data.url }).run()
      }
      dialogUploadImageVisible.value = false
      ElMessage.success('图片上传成功！')
    } else {
      ElMessage.error(res.msg || '图片上传失败！')
    }
  } catch (error) {
    console.error('图片上传失败:', error)
    ElMessage.error('图片上传失败！')
  }
}

// 监听外部值变化
watch(() => props.modelValue, (newValue) => {
  if (editor.value && editor.value.getHTML() !== newValue) {
    try {
      editor.value.commands.setContent(newValue || '', false)
    } catch (e) {
      console.error('Set content error:', e)
    }
  }
})

onBeforeUnmount(() => {
  if (editor.value) {
    editor.value.destroy()
  }
})
</script>

<style scoped>
.markdown-editor {
  border: 1px solid var(--el-border-color, #dcdfe6);
  border-radius: 4px;
  overflow: hidden;
}

.editor-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  padding: 8px;
  background: var(--el-fill-color-light, #f5f7fa);
  border-bottom: 1px solid var(--el-border-color, #dcdfe6);
}

.toolbar-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 32px;
  height: 32px;
  padding: 0 8px;
  border: 1px solid transparent;
  background: transparent;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 14px;
  color: var(--el-text-color-regular, #606266);
}

.toolbar-btn:hover:not(:disabled) {
  background: var(--el-fill-color, #e4e7ed);
}

.toolbar-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.toolbar-btn.is-active {
  background: var(--el-color-primary, #409eff);
  color: white;
}

.toolbar-divider {
  width: 1px;
  height: 20px;
  margin: 0 4px;
  background: var(--el-border-color, #dcdfe6);
}

.editor-content {
  min-height: 300px;
  max-height: 600px;
  overflow-y: auto;
  padding: 16px;
}

.editor-hint {
  padding: 8px 16px;
  font-size: 12px;
  color: var(--el-text-color-secondary, #909399);
  background: var(--el-fill-color-light, #f5f7fa);
  border-top: 1px solid var(--el-border-color, #dcdfe6);
}

/* Tiptap 编辑器内容样式 */
:deep(.ProseMirror) {
  outline: none;
}

/* refine.css 全局 html.wy-refine :focus-visible (0,2,1) 会给 contenteditable
   加品牌色 outline，且 Chrome 对 contenteditable 始终匹配 :focus-visible。
   这里用 :focus-visible 提权显式摘除；焦点反馈由编辑器容器边框承担。 */
:deep(.tiptap.ProseMirror:focus-visible) {
  outline: none;
  outline-offset: 0;
}

:deep(.ProseMirror p.is-editor-empty:first-child::before) {
  color: var(--el-text-color-placeholder, #a8abb2);
  content: attr(data-placeholder);
  float: left;
  height: 0;
  pointer-events: none;
}

:deep(.ProseMirror h1) {
  font-size: 2em;
  font-weight: bold;
  margin: 0.5em 0;
}

:deep(.ProseMirror h2) {
  font-size: 1.5em;
  font-weight: bold;
  margin: 0.5em 0;
}

:deep(.ProseMirror h3) {
  font-size: 1.25em;
  font-weight: bold;
  margin: 0.5em 0;
}

:deep(.ProseMirror ul) {
  padding-left: 1.5em;
  list-style-type: disc;
}

:deep(.ProseMirror ol) {
  padding-left: 1.5em;
  list-style-type: decimal;
}

:deep(.ProseMirror blockquote) {
  border-left: 4px solid var(--el-border-color, #dcdfe6);
  padding-left: 1em;
  margin: 1em 0;
  color: var(--el-text-color-secondary, #909399);
}

:deep(.ProseMirror code) {
  background-color: var(--gray-3);
  padding: 0.2em 0.4em;
  border-radius: 0.25rem;
  border: 1px solid var(--gray-1);
  font-family: 'Monaco', 'Menlo', monospace;
  font-size: 0.875em;
  display: inline;
}

/* 代码块样式 */
:deep(.ProseMirror pre) {
  overflow-x: auto;
  background: #1e1e1e;
  border-radius: 0.5rem;
  color: #d4d4d4;
  font-family: 'Fira Code', 'JetBrains Mono', 'Consolas', monospace;
  margin: 1.5rem 0;
  padding: 1rem;
}

:deep(.ProseMirror pre code) {
  background: none;
  color: inherit;
  font-size: 0.875rem;
  padding: 0;
  border: none;
  font-family: inherit;
}

/* 代码高亮样式 - 使用 lowlight 默认主题 */
:deep(.ProseMirror pre .hljs) {
  background: transparent;
  color: inherit;
}

:deep(.ProseMirror pre .hljs-comment),
:deep(.ProseMirror pre .hljs-quote) {
  color: #6a9955;
}

:deep(.ProseMirror pre .hljs-variable),
:deep(.ProseMirror pre .hljs-template-variable),
:deep(.ProseMirror pre .hljs-attribute),
:deep(.ProseMirror pre .hljs-tag),
:deep(.ProseMirror pre .hljs-name),
:deep(.ProseMirror pre .hljs-regexp),
:deep(.ProseMirror pre .hljs-link),
:deep(.ProseMirror pre .hljs-selector-id),
:deep(.ProseMirror pre .hljs-selector-class) {
  color: #9cdcfe;
}

:deep(.ProseMirror pre .hljs-number),
:deep(.ProseMirror pre .hljs-meta),
:deep(.ProseMirror pre .hljs-built_in),
:deep(.ProseMirror pre .hljs-builtin-name),
:deep(.ProseMirror pre .hljs-literal),
:deep(.ProseMirror pre .hljs-type),
:deep(.ProseMirror pre .hljs-params) {
  color: #b5cea8;
}

:deep(.ProseMirror pre .hljs-string),
:deep(.ProseMirror pre .hljs-symbol),
:deep(.ProseMirror pre .hljs-bullet) {
  color: #ce9178;
}

:deep(.ProseMirror pre .hljs-title),
:deep(.ProseMirror pre .hljs-section) {
  color: #dcdcaa;
}

:deep(.ProseMirror pre .hljs-keyword),
:deep(.ProseMirror pre .hljs-selector-tag) {
  color: #569cd6;
}

:deep(.ProseMirror pre .hljs-emphasis) {
  font-style: italic;
}

:deep(.ProseMirror pre .hljs-strong) {
  font-weight: bold;
}

:deep(.ProseMirror pre .hljs-function) {
  color: #dcdcaa;
}

:deep(.ProseMirror hr) {
  border: none;
  border-top: 2px solid var(--el-border-color, #dcdfe6);
  margin: 1em 0;
}

/* 图片样式 */
:deep(.ProseMirror img) {
  max-width: 100%;
  height: auto;
  border-radius: 8px;
  margin: 1rem 0;
  display: block;
}

:deep(.ProseMirror img.ProseMirror-selectednode) {
  outline: 3px solid var(--el-color-primary, #409eff);
}

/* 链接样式 */
:deep(.ProseMirror a) {
  color: var(--el-color-primary, #409eff);
  text-decoration: underline;
  cursor: pointer;
}

/* 表格样式 */
:deep(.ProseMirror .tableWrapper) {
  margin: 1em 0;
  overflow-x: auto;
}

:deep(.ProseMirror table) {
  border-collapse: collapse;
  table-layout: fixed;
  width: 100%;
  margin: 0;
}

:deep(.ProseMirror table td,
  .ProseMirror table th) {
  border: 1px solid var(--el-border-color, #dcdfe6);
  box-sizing: border-box;
  min-width: 1em;
  padding: 6px 8px;
  position: relative;
  vertical-align: top;
}

:deep(.ProseMirror table th) {
  background-color: var(--el-fill-color-light, #f5f7fa);
  font-weight: bold;
  text-align: left;
}

/* Tiptap 单元格内默认包一层 <p>，浏览器默认 p 上下 margin 会把单元格撑高 */
:deep(.ProseMirror table td p),
:deep(.ProseMirror table th p) {
  margin: 0;
  line-height: 1.6;
}

:deep(.ProseMirror table .selectedCell::after) {
  background: var(--el-fill-color, #e4e7ed);
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 2;
}

:deep(.ProseMirror table .column-resize-handle) {
  background-color: var(--el-color-primary, #409eff);
  bottom: -2px;
  pointer-events: none;
  position: absolute;
  right: -2px;
  top: 0;
  width: 4px;
}

:deep(.ProseMirror.resize-cursor) {
  cursor: ew-resize;
  cursor: col-resize;
}
</style>

<!-- 气泡菜单由 Tippy 挂到 body 上，scoped 样式命中不到，单独用全局样式 -->
<style>
.md-editor-table-bubble {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 4px;
  border-radius: 6px;
  background: var(--el-bg-color, #ffffff);
  border: 1px solid var(--el-border-color, #dcdfe6);
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.12);
}

.md-editor-table-bubble button {
  border: 0;
  background: transparent;
  color: var(--el-text-color-regular, #606266);
  font-size: 12px;
  line-height: 1;
  padding: 6px 8px;
  border-radius: 4px;
  cursor: pointer;
  white-space: nowrap;
}

.md-editor-table-bubble button:hover {
  background: var(--el-fill-color-light, #f5f7fa);
  color: var(--el-color-primary, #409eff);
}

.md-editor-table-bubble button.is-danger:hover {
  background: var(--el-color-danger-light-9, #fef0f0);
  color: var(--el-color-danger, #f56c6c);
}

.md-editor-table-bubble-sep {
  width: 1px;
  height: 16px;
  margin: 0 2px;
  background: var(--el-border-color, #dcdfe6);
}
</style>
