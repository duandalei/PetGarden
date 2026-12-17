export class ApiError extends Error {
  status: number
  code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

interface ErrorBody {
  error?: { code?: string; message?: string }
}

// 启动令牌：启动器以 ?t= 打开页面并种 cookie；这里再从 URL 取一份放 header 双保险。
// 只存 sessionStorage（关窗即清），不存业务偏好。
function launchToken(): string | null {
  const fromUrl = new URLSearchParams(window.location.search).get('t')
  if (fromUrl) {
    sessionStorage.setItem('petgarden.token', fromUrl)
    const url = new URL(window.location.href)
    url.searchParams.delete('t')
    window.history.replaceState(null, '', url.toString())
    return fromUrl
  }
  return sessionStorage.getItem('petgarden.token')
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    const token = launchToken()
    const headers = new Headers(init?.headers)
    if (token) headers.set('x-petgarden-token', token)
    res = await fetch(path, { ...init, headers })
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', '连接中断，请检查服务是否运行。')
  }
  if (res.status === 204) {
    return undefined as T
  }
  const data = (await res.json().catch(() => null)) as (ErrorBody & T) | null
  if (!res.ok) {
    const code = data?.error?.code ?? 'UNKNOWN'
    const message = data?.error?.message ?? '请求失败，请稍后再试。'
    throw new ApiError(res.status, code, message)
  }
  return data as T
}

function jsonInit(method: string, body?: unknown): RequestInit {
  return {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  }
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>(path, jsonInit('POST', body)),
  patch: <T>(path: string, body?: unknown) => request<T>(path, jsonInit('PATCH', body)),
  delete: <T>(path: string, body?: unknown) => request<T>(path, jsonInit('DELETE', body)),
}