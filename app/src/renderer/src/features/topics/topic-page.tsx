/** A topic's page: written on first open, then fixed. Select text to start a thread. */
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, Check, Plus } from 'lucide-react'
import { type MouseEvent, useCallback, useEffect, useMemo, useRef } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { Bar, Meta, Notice } from '@/components/common'
import { Markdown } from '@/components/markdown'
import { Button } from '@/components/ui/button'
import { keys, refreshBook } from '@/features/books/queries'
import { api } from '@/lib/api'
import { pad, plural } from '@/lib/format'
import type { TopicDetail, TopicRef } from '@/lib/types'
import { cn } from '@/lib/utils'
import { SelectionPopover } from './selection-popover'
import { useTopic } from './queries'
import { TopicLayout } from './topic-layout'
import { usePageWriter } from './use-page-writer'

function StepLink({ topic, bookId, direction, onClick }: { topic: TopicRef; bookId: number; direction: 'prev' | 'next'; onClick?: () => void }) {
  const next = direction === 'next'
  return (
    <Link
      to={`/books/${bookId}/topics/${topic.id}`}
      onClick={onClick}
      className={cn(
        'flex flex-[0_1_260px] flex-col gap-1 rounded-lg border border-line bg-surface px-3.5 py-3 text-[14px] font-medium shadow-e1 hover:border-line-strong hover:bg-[#fafaf8]',
        next && 'items-end text-right',
      )}
    >
      <Meta className="flex items-center gap-1.5 font-normal">
        {!next && <ArrowLeft className="size-[13px]" strokeWidth={1.75} aria-hidden />}
        {next ? 'Next' : 'Previous'} · {pad(topic.number)}
        {next && <ArrowRight className="size-[13px]" strokeWidth={1.75} aria-hidden />}
      </Meta>
      {topic.title}
    </Link>
  )
}

function Placeholder() {
  return (
    <div aria-hidden className="flex flex-col gap-4 pt-1">
      <div className="flex flex-col gap-4">
        <Bar className="w-full" />
        <Bar className="w-[94%]" />
        <Bar className="w-[62%]" />
      </div>
      <div className="flex flex-col gap-4 pt-5">
        <Bar className="h-4 w-[34%]" />
        <Bar className="w-full" />
        <Bar className="w-[97%]" />
        <Bar className="w-[88%]" />
        <Bar className="w-[45%]" />
      </div>
    </div>
  )
}

function PageBody({ topic, writer }: { topic: TopicDetail; writer: ReturnType<typeof usePageWriter> }) {
  const navigate = useNavigate()
  const client = useQueryClient()
  const article = useRef<HTMLElement>(null)
  const base = `/books/${topic.book_id}/topics/${topic.id}`

  const anchors = useMemo(
    () => topic.threads.filter((t) => t.quote).map((t) => ({ quote: t.quote, threadId: t.id })),
    [topic.threads],
  )

  const setRead = useMutation({
    mutationFn: (read: boolean) => api.setRead(topic.id, read),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: keys.topic(topic.id) })
      refreshBook(client, topic.book_id)
    },
  })

  const startThread = useCallback(
    (quote: string) => {
      window.getSelection()?.removeAllRanges()
      navigate(`${base}/threads/new`, { state: { quote } })
    },
    [navigate, base],
  )

  const openQuote = (event: MouseEvent) => {
    const mark = (event.target as HTMLElement).closest('mark.quote') as HTMLElement | null
    if (mark?.dataset.thread && window.getSelection()?.isCollapsed) navigate(`${base}/threads/${mark.dataset.thread}`)
  }

  const content = topic.content ?? (writer.text || null)
  const writing = writer.state === 'writing'

  return (
    <article ref={article} className="relative mx-auto flex w-full max-w-[760px] flex-col gap-[22px] px-8 pt-7 pb-16" onClick={openQuote}>
      {writing && (
        <div className="flex flex-wrap items-center gap-x-3.5 gap-y-2.5 rounded-lg border border-line bg-ground px-3.5 py-3">
          <span className="flex-[1_1_300px] leading-normal text-ink-2">
            Pages are written once, the first time you open a topic, and then stay fixed. Threads open when the page is done.
          </span>
          <Button variant="outline" size="sm" onClick={() => void writer.stop()}>
            Stop
          </Button>
        </div>
      )}
      {writer.state === 'failed' && (
        <Notice action={<Button size="sm" onClick={() => void writer.write()}>Try again</Button>}>
          {writer.error ?? 'The page couldn’t be written.'}
        </Notice>
      )}
      {topic.content === null && !writing && writer.state !== 'failed' && topic.book_status === 'active' && (
        <Notice
          tone="info"
          action={
            <Button size="sm" onClick={() => void writer.write()}>
              Write this page
            </Button>
          }
        >
          {writer.state === 'stopped' ? 'Stopped. Nothing was saved.' : 'This page hasn’t been written yet.'}
        </Notice>
      )}

      {content ? (
        <Markdown anchors={writing ? [] : anchors} streaming={writing}>
          {content}
        </Markdown>
      ) : (
        writing && <Placeholder />
      )}
      {writing && content && <Placeholder />}

      {topic.content && (
        <>
          <div className="flex flex-wrap items-center gap-3.5 pt-2.5">
            <Button variant="outline" onClick={() => navigate(`${base}/threads/new`)}>
              <Plus /> Start a thread
            </Button>
            <Meta className="flex-1">or select any text to start from it</Meta>
            <Button
              variant="ghost"
              size="sm"
              className={cn(topic.read && 'text-ok')}
              onClick={() => setRead.mutate(!topic.read)}
              aria-pressed={topic.read}
            >
              <Check /> {topic.read ? 'Read' : 'Mark as read'}
            </Button>
          </div>
          <SelectionPopover container={article} onStart={startThread} />
        </>
      )}

      {(topic.prev || topic.next) && (
        <div className="mt-3.5 flex flex-wrap justify-between gap-3 border-t border-line pt-6">
          {topic.prev ? <StepLink topic={topic.prev} bookId={topic.book_id} direction="prev" /> : <span />}
          {topic.next && (
            <StepLink
              topic={topic.next}
              bookId={topic.book_id}
              direction="next"
              onClick={() => topic.content && !topic.read && setRead.mutate(true)}
            />
          )}
        </div>
      )}
    </article>
  )
}

export function TopicPage() {
  const params = useParams()
  const bookId = Number(params.bookId)
  const topicId = Number(params.topicId)
  const client = useQueryClient()
  const topic = useTopic(topicId)
  const writer = usePageWriter(topic.data)
  const writing = writer.state === 'writing'

  // Remember this as the reader's place in the book.
  useEffect(() => {
    if (Number.isNaN(topicId)) return
    void api.visit(topicId).then(() => client.invalidateQueries({ queryKey: keys.library }))
  }, [topicId, client])

  return (
    <TopicLayout
      bookId={bookId}
      topicId={topicId}
      tab="page"
      writing={writing}
      status={(data) => ({
        label: 'Page',
        items: data.content
          ? ['Read-only', `${data.reading_minutes} min read`]
          : [writing ? 'Writing' : 'Not written yet', `Topic ${pad(data.number)}`],
        right: data.threads.length ? plural(data.threads.length, 'thread') : 'No threads yet',
      })}
    >
      {(data) => <PageBody key={data.id} topic={data} writer={writer} />}
    </TopicLayout>
  )
}
