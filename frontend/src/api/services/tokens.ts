import { request } from '../http'

/** 令牌列表项（与后端 app.models.schemas.api_token.TokenItem 对齐） */
export interface ApiTokenItem {
  id: number
  name: string
  /** 明文前缀 wblive_xxxx，仅用于识别，不能还原明文 */
  prefix: string
  scopes: string[]
  revoked: number
  /** Unix 秒；null 表示永不过期 */
  expires_at: number | null
  last_used_at: number | null
  createtime: number
  owner_id?: number | null
  owner_username?: string | null
  expired: boolean
}

export interface ApiTokenListData {
  items: ApiTokenItem[]
  total: number
}

export interface ApiTokenCreateData {
  name: string
  scopes: string[]
  /** 不传或 null 表示永不过期 */
  expires_in_days?: number | null
  /** 仅 Admin 生效；Author 传入会被服务端忽略并强制为本人 */
  user_id?: number | null
}

export interface ApiTokenCreatedData {
  /** 明文令牌，服务端仅此一次返回 */
  token: string
  item: ApiTokenItem
}

interface ApiResult<T> {
  code: number
  msg?: string
  data: T
}

/** 列出令牌：Admin 全部，Author 仅自己 */
export const listTokens = () =>
  request<ApiResult<ApiTokenListData>>({
    url: '/tokens',
    method: 'GET'
  })

/** 创建令牌；明文只在本次响应的 data.token 中出现一次 */
export const createToken = (data: ApiTokenCreateData) =>
  request<ApiResult<ApiTokenCreatedData>>({
    url: '/tokens',
    method: 'POST',
    data
  })

/** 修改名称或 scope；有效期与归属用户不可改 */
export const updateToken = (id: number, data: { name?: string; scopes?: string[] }) =>
  request<ApiResult<ApiTokenItem>>({
    url: `/tokens/${id}`,
    method: 'PUT',
    data
  })

/** 吊销令牌（软删除，保留审计记录） */
export const revokeToken = (id: number) =>
  request<ApiResult<ApiTokenItem>>({
    url: `/tokens/${id}/revoke`,
    method: 'POST'
  })

/** 物理删除令牌记录 */
export const deleteToken = (id: number) =>
  request<ApiResult<{ deleted: number }>>({
    url: `/tokens/${id}`,
    method: 'DELETE'
  })
