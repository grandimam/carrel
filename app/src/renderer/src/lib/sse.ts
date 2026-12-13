/**
 * Follows a background job on the server (a page or a tutor reply being
 * written). EventSource can't send our auth header, so this reads the
 * server-sent events from fetch directly.
 */
import { authHeaders, url } from './api'

export type StreamEnd =
  | { kind: 'done'; data: Record<string, unknown> }
  | { kind: 'error'; message: string }
  | { kind: 'none' } // nothing was being written

export async function followStream(
  path: string,
  onText: (text: string) => void,
  signal: AbortSignal,
): Promise<StreamEnd> {
  const response = await fetch(url(path), { headers: authHeaders(), signal })
  if (response.status === 204) return { kind: 'none' }
  if (!response.ok || !response.body) {
    return { kind: 'error', message: `Couldn't follow the writing (${response.status}).` }
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let boundary: number
    while ((boundary = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, boundary)
      buffer = buffer.slice(boundary + 2)
      let event = 'message'
      let data = ''
      for (const line of block.split('\n')) {
        if (line.startsWith('event: ')) event = line.slice(7)
        else if (line.startsWith('data: ')) data += line.slice(6)
      }
      const payload = data ? JSON.parse(data) : {}
      if (event === 'delta') onText(payload.text)
      else if (event === 'done') return { kind: 'done', data: payload }
      else if (event === 'error') return { kind: 'error', message: payload.message }
    }
  }
  return { kind: 'error', message: 'The connection closed before the writing finished.' }
}
