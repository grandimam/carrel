/**
 * Writes a page the first time its topic is opened, and follows the writing
 * as it streams. The writing runs on the server, so leaving the page doesn't
 * stop it; coming back reattaches. Each page is written automatically once per
 * session: after a failure or a stop, the reader starts it again themselves.
 */
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'
import { keys } from '@/features/books/queries'
import { api } from '@/lib/api'
import { followStream } from '@/lib/sse'
import type { TopicDetail } from '@/lib/types'

export type WriterState = 'idle' | 'writing' | 'stopped' | 'failed'

const STOPPED = 'Stopped.'
/** How this session's last attempt at each page ended, so coming back shows it. */
const outcomes = new Map<number, { state: 'stopped' | 'failed'; error: string | null }>()
const attempted = new Set<number>()

export function usePageWriter(topic: TopicDetail | undefined) {
  const client = useQueryClient()
  const [text, setText] = useState('')
  const [state, setState] = useState<WriterState>('idle')
  const [error, setError] = useState<string | null>(null)
  const follower = useRef<AbortController | null>(null)

  const topicId = topic?.id
  const bookId = topic?.book_id
  const needsPage = topic !== undefined && topic.content === null && topic.book_status === 'active'
  const alreadyWriting = topic?.writing ?? false

  const refresh = useCallback(() => {
    if (topicId === undefined || bookId === undefined) return
    void client.invalidateQueries({ queryKey: keys.topic(topicId) })
    void client.invalidateQueries({ queryKey: keys.book(bookId) })
  }, [client, topicId, bookId])

  const run = useCallback(
    async (start: boolean) => {
      if (topicId === undefined) return
      follower.current?.abort()
      const controller = new AbortController()
      follower.current = controller
      setText('')
      setError(null)
      try {
        if (start) {
          attempted.add(topicId)
          outcomes.delete(topicId)
          await api.writePage(topicId)
        }
        setState('writing')
        const end = await followStream(
          `/api/topics/${topicId}/stream`,
          (chunk) => setText((previous) => previous + chunk),
          controller.signal,
        )
        if (end.kind === 'error') {
          const outcome = end.message === STOPPED
            ? { state: 'stopped' as const, error: null }
            : { state: 'failed' as const, error: end.message }
          outcomes.set(topicId, outcome)
          if (controller.signal.aborted) return
          setState(outcome.state)
          setError(outcome.error)
        } else {
          outcomes.delete(topicId)
          if (controller.signal.aborted) return
          setState('idle')
        }
        refresh()
      } catch (err) {
        if (controller.signal.aborted) return
        outcomes.set(topicId, { state: 'failed', error: (err as Error).message })
        setState('failed')
        setError((err as Error).message)
      }
    },
    [topicId, refresh],
  )

  useEffect(() => {
    if (!needsPage || topicId === undefined) {
      setState('idle')
      setText('')
      return
    }
    const outcome = outcomes.get(topicId)
    if (alreadyWriting) void run(false)
    else if (!attempted.has(topicId)) void run(true)
    else if (outcome) {
      setState(outcome.state)
      setError(outcome.error)
    }
    return () => follower.current?.abort()
    // Re-run only when the topic changes or its page appears; not on every refetch.
  }, [topicId, needsPage])

  const stop = useCallback(async () => {
    if (topicId === undefined) return
    try {
      await api.stopWriting(topicId)
    } catch {
      // It may have finished in the meantime; the stream says how it ended.
    }
  }, [topicId])

  return { text, state, error, write: () => run(true), stop }
}
