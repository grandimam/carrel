/** A thread beside a topic's page: the passage it started from, the conversation, a reply box. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { Notice, SectionLabel } from '@/components/common'
import { Markdown } from '@/components/markdown'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { keys, refreshBook } from '@/features/books/queries'
import { TopicLayout } from '@/features/topics/topic-layout'
import { api } from '@/lib/api'
import { pad, plural } from '@/lib/format'
import { followStream } from '@/lib/sse'
import type { Message, ThreadDetail, TopicDetail } from '@/lib/types'
import { Composer } from './composer'

function Quote({ text, action }: { text: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1.5 rounded-lg border border-line bg-ground px-3.5 py-3">
      <SectionLabel>Started from the page</SectionLabel>
      <span className="min-w-0 flex-1 font-serif text-[15.5px] leading-normal text-read">“…{text}…”</span>
      {action}
    </div>
  )
}

function Tutor({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2 font-semibold">
        <span
          aria-hidden
          className="flex size-[22px] items-center justify-center rounded-md bg-brand-soft font-mono text-[11px] font-medium text-brand"
        >
          T
        </span>
        Tutor
      </div>
      {children}
    </div>
  )
}

function Mine({ children }: { children: string }) {
  return (
    <div className="max-w-[78%] self-end rounded-[14px_14px_4px_14px] bg-[#efefeb] px-3.5 py-2.5 text-[14.5px] leading-[1.55] whitespace-pre-wrap">
      {children}
    </div>
  )
}

function Messages({ messages }: { messages: Message[] }) {
  return (
    <>
      {messages.map((message) =>
        message.role === 'user' ? (
          <Mine key={message.id}>{message.content}</Mine>
        ) : (
          <Tutor key={message.id}>
            <Markdown variant="chat">{message.content}</Markdown>
          </Tutor>
        ),
      )}
    </>
  )
}

/** Follows the tutor's reply while one is being written. */
function useReply(thread: ThreadDetail | undefined, topic: TopicDetail) {
  const client = useQueryClient()
  const [text, setText] = useState('')
  const [error, setError] = useState<string | null>(null)
  const threadId = thread?.id
  const pending = thread?.pending ?? false

  useEffect(() => {
    if (threadId === undefined || !pending) return
    const controller = new AbortController()
    setText('')
    setError(null)
    void followStream(`/api/threads/${threadId}/stream`, (chunk) => setText((t) => t + chunk), controller.signal)
      .then((end) => {
        if (controller.signal.aborted) return
        if (end.kind === 'error') setError(end.message)
        void client.invalidateQueries({ queryKey: keys.thread(threadId) })
        void client.invalidateQueries({ queryKey: keys.topic(topic.id) })
        refreshBook(client, topic.book_id)
      })
      .catch((err: Error) => {
        if (!controller.signal.aborted) setError(err.message)
      })
    return () => controller.abort()
  }, [threadId, pending, client, topic.id, topic.book_id])

  return { text, error, clearError: () => setError(null) }
}

function useScrollToEnd(dependency: unknown) {
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' })
  }, [dependency])
  return end
}

function DeleteThread({ thread, topic }: { thread: ThreadDetail; topic: TopicDetail }) {
  const client = useQueryClient()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const remove = async () => {
    try {
      await api.deleteThread(thread.id)
      await client.invalidateQueries({ queryKey: keys.topic(topic.id) })
      refreshBook(client, topic.book_id)
      navigate(`/books/${topic.book_id}/topics/${topic.id}`)
      toast('Thread deleted')
    } catch (err) {
      toast.error((err as Error).message)
    }
  }
  return (
    <>
      <Button variant="ghost" size="icon-sm" aria-label="Delete thread" onClick={() => setOpen(true)}>
        <Trash2 className="size-3.5" />
      </Button>
      <AlertDialog open={open} onOpenChange={setOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this thread?</AlertDialogTitle>
            <AlertDialogDescription>
              Its {plural(thread.messages.length, 'message')} are deleted. The page isn’t affected.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={remove}>
              Delete thread
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}

function Conversation({ threadId, topic }: { threadId: number; topic: TopicDetail }) {
  const client = useQueryClient()
  const thread = useQuery({ queryKey: keys.thread(threadId), queryFn: () => api.thread(threadId) })
  const reply = useReply(thread.data, topic)
  const end = useScrollToEnd(`${thread.data?.messages.length}-${reply.text.length > 0}`)

  const saved = (detail: ThreadDetail) => {
    client.setQueryData(keys.thread(detail.id), detail)
    void client.invalidateQueries({ queryKey: keys.topic(topic.id) })
  }
  const ask = useMutation({ mutationFn: (content: string) => api.ask(threadId, content), onSuccess: saved })
  const retry = useMutation({ mutationFn: () => api.retryReply(threadId), onSuccess: saved })

  if (thread.isPending) return <Skeleton className="h-40 rounded-lg" />
  if (thread.isError) return <Notice>{thread.error.message}</Notice>

  const data = thread.data
  const last = data.messages.at(-1)
  const unanswered = !data.pending && last?.role === 'user'

  return (
    <>
      {data.quote && <Quote text={data.quote} action={<DeleteThread thread={data} topic={topic} />} />}
      {!data.quote && (
        <div className="-mb-2 flex justify-end">
          <DeleteThread thread={data} topic={topic} />
        </div>
      )}
      <Messages messages={data.messages} />
      {data.pending && (
        <Tutor>
          {reply.text ? (
            <Markdown variant="chat" streaming>
              {reply.text}
            </Markdown>
          ) : (
            <span className="text-[14.5px] text-ink-3">Thinking…</span>
          )}
        </Tutor>
      )}
      {unanswered && (
        <Notice
          action={
            <Button size="sm" onClick={() => retry.mutate()} disabled={retry.isPending}>
              Try again
            </Button>
          }
        >
          {reply.error ?? retry.error?.message ?? 'The tutor didn’t reply.'}
        </Notice>
      )}
      <div className="sticky bottom-0 mt-auto -mx-2 bg-surface px-2 pt-2 pb-5">
        {ask.isError && (
          <div className="pb-2">
            <Notice>{ask.error.message}</Notice>
          </div>
        )}
        <Composer
          label="Reply in this thread"
          placeholder="Ask a follow-up"
          topicNumber={topic.number}
          inThread
          disabled={data.pending}
          sending={ask.isPending}
          onSend={(text) => ask.mutateAsync(text)}
        />
      </div>
      <div ref={end} />
    </>
  )
}

function NewThread({ topic }: { topic: TopicDetail }) {
  const client = useQueryClient()
  const navigate = useNavigate()
  const location = useLocation()
  const quote = (location.state as { quote?: string } | null)?.quote ?? ''
  const start = useMutation({
    mutationFn: (content: string) => api.startThread(topic.id, quote, content),
    onSuccess: (thread) => {
      client.setQueryData(keys.thread(thread.id), thread)
      void client.invalidateQueries({ queryKey: keys.topic(topic.id) })
      refreshBook(client, topic.book_id)
      navigate(`/books/${topic.book_id}/topics/${topic.id}/threads/${thread.id}`, { replace: true })
    },
  })

  return (
    <>
      {quote ? (
        <Quote text={quote} />
      ) : (
        <p className="m-0 text-[14.5px] leading-normal text-ink-2">
          Ask the tutor about this page. To start from a passage, select it on the page.
        </p>
      )}
      {topic.content === null && <Notice tone="info">This page hasn’t been written yet; the tutor answers from the topic’s outline.</Notice>}
      {start.isError && <Notice>{start.error.message}</Notice>}
      <div className="mt-auto pb-5">
        <Composer
          label={quote ? 'Ask about this passage' : 'Ask about this page'}
          placeholder="What do you want to know?"
          topicNumber={topic.number}
          inThread={false}
          disabled={false}
          sending={start.isPending}
          autoFocus
          onSend={(text) => start.mutateAsync(text)}
        />
      </div>
    </>
  )
}

export function ThreadPage() {
  const params = useParams()
  const bookId = Number(params.bookId)
  const topicId = Number(params.topicId)
  const isNew = params.threadId === undefined
  const threadId = Number(params.threadId)
  // Shares the conversation's cache entry; here it keeps the status bar's count current.
  const thread = useQuery({ queryKey: keys.thread(threadId), queryFn: () => api.thread(threadId), enabled: !isNew })

  return (
    <TopicLayout
      bookId={bookId}
      topicId={topicId}
      tab={isNew ? 'new' : threadId}
      status={(topic) => {
        const index = topic.threads.findIndex((t) => t.id === threadId)
        return {
          label: 'Thread',
          items: [
            isNew ? 'New' : thread.data ? plural(thread.data.messages.length, 'message') : '',
            `Topic ${pad(topic.number)}`,
          ].filter(Boolean),
          right:
            index >= 0
              ? `Thread ${index + 1} of ${topic.threads.length}`
              : topic.threads.length
                ? plural(topic.threads.length, 'thread')
                : 'No threads yet',
        }
      }}
    >
      {(topic) => (
        <div className="mx-auto flex w-full max-w-[760px] flex-1 flex-col gap-[22px] px-8 pt-7">
          {isNew ? <NewThread topic={topic} /> : <Conversation key={threadId} threadId={threadId} topic={topic} />}
        </div>
      )}
    </TopicLayout>
  )
}
