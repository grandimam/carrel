/**
 * The renderer's client for the local Python API. The main process tells us
 * where it is and which token to send (see src/main/server.ts).
 */
import type {
  BookDetail,
  BookInputs,
  Library,
  Outline,
  Revised,
  SearchResults,
  ThreadDetail,
  ThreadSummary,
  TopicDetail,
} from './types'

let base = ''
let token = ''

export function configure(config: { apiBase: string; token: string }): void {
  base = config.apiBase
  token = config.token
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message)
  }
}

export function authHeaders(): Record<string, string> {
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export function url(path: string): string {
  return `${base}${path}`
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(url(path), {
      method,
      headers: { ...authHeaders(), ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, "Can't reach Carrel's server. Restart the app if this keeps happening.")
  }
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const data = await response.json()
      if (typeof data.detail === 'string') message = data.detail
      else if (Array.isArray(data.detail)) message = data.detail.map((d: { msg: string }) => d.msg).join('; ')
    } catch {
      // not JSON
    }
    throw new ApiError(response.status, message)
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

const get = <T>(path: string) => request<T>('GET', path)
const post = <T>(path: string, body?: unknown) => request<T>('POST', path, body)
const put = <T>(path: string, body?: unknown) => request<T>('PUT', path, body)
const del = <T = void>(path: string) => request<T>('DELETE', path)

export const api = {
  library: () => get<Library>('/api/library'),

  book: (id: number) => get<BookDetail>(`/api/books/${id}`),
  /** Save the answers as a draft and start building it. */
  createBook: (inputs: BookInputs) => post<BookDetail>('/api/books', inputs),
  /** Build again: from new answers, or with none just draft the outline again. */
  rebuild: (id: number, inputs: BookInputs | null) => post<BookDetail>(`/api/books/${id}/build`, { inputs }),
  stopBuild: (id: number) => del<BookDetail>(`/api/books/${id}/build`),
  revise: (id: number, instruction: string) => post<Revised>(`/api/books/${id}/revise`, { instruction }),
  editOutline: (id: number, outline: Outline) => put<BookDetail>(`/api/books/${id}/outline`, outline),
  publish: (id: number) => post<BookDetail>(`/api/books/${id}/publish`),
  deleteBook: (id: number) => del(`/api/books/${id}`),

  topic: (id: number) => get<TopicDetail>(`/api/topics/${id}`),
  writePage: (id: number, rewrite = false) =>
    post<{ writing: boolean }>(`/api/topics/${id}/write${rewrite ? '?rewrite=true' : ''}`),
  stopWriting: (id: number) => del(`/api/topics/${id}/write`),
  visit: (id: number) => post<void>(`/api/topics/${id}/visit`),
  setRead: (id: number, read: boolean) => put<void>(`/api/topics/${id}/read`, { read }),

  threads: () => get<ThreadSummary[]>('/api/threads'),
  thread: (id: number) => get<ThreadDetail>(`/api/threads/${id}`),
  startThread: (topicId: number, quote: string, content: string) =>
    post<ThreadDetail>(`/api/topics/${topicId}/threads`, { quote, content }),
  ask: (id: number, content: string) => post<ThreadDetail>(`/api/threads/${id}/messages`, { content }),
  retryReply: (id: number) => post<ThreadDetail>(`/api/threads/${id}/respond`),
  deleteThread: (id: number) => del(`/api/threads/${id}`),

  search: (q: string) => get<SearchResults>(`/api/search?q=${encodeURIComponent(q)}`),
}
