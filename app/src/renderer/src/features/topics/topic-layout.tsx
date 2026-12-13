/**
 * The frame shared by a topic's page and its threads: the book sidebar, the
 * topic's title, and tabs for the page, each thread, and a new thread.
 */
import { FileText, MessageSquare, Plus } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Eyebrow, Meta, Notice, Spinner } from '@/components/common'
import { AppShell } from '@/components/shell/app-shell'
import { Skeleton } from '@/components/ui/skeleton'
import { BookSidebar } from '@/features/books/book-sidebar'
import { useBook } from '@/features/books/queries'
import { pad, plural } from '@/lib/format'
import type { TopicDetail } from '@/lib/types'
import { cn } from '@/lib/utils'
import { useTopic } from './queries'

export type Tab = 'page' | 'new' | number

const tabStyle =
  'mb-[-1px] inline-flex h-[38px] max-w-[260px] items-center gap-2 rounded-t-md px-3 text-[13px] font-medium text-ink-2 hover:bg-hover hover:text-ink [&_svg]:size-[15px] [&_svg]:shrink-0'
const onStyle = 'font-semibold text-ink shadow-[inset_0_-2px_0_var(--brand)] hover:bg-transparent'

function Tabs({ topic, tab, writing }: { topic: TopicDetail; tab: Tab; writing: boolean }) {
  const base = `/books/${topic.book_id}/topics/${topic.id}`
  return (
    <nav aria-label="Page and threads" className="-ml-3 flex flex-wrap gap-0.5">
      <Link to={base} className={cn(tabStyle, tab === 'page' && onStyle)} aria-current={tab === 'page' ? 'page' : undefined}>
        <FileText strokeWidth={1.75} aria-hidden /> Page
      </Link>
      {topic.threads.map((thread) => (
        <Link
          key={thread.id}
          to={`${base}/threads/${thread.id}`}
          title={thread.title}
          className={cn(tabStyle, tab === thread.id && onStyle)}
          aria-current={tab === thread.id ? 'page' : undefined}
        >
          <MessageSquare strokeWidth={1.75} aria-hidden />
          <span className="truncate">{thread.title}</span>
          <span className="rounded-full bg-pressed px-[7px] py-px font-mono text-[10.5px] font-normal text-ink-2">
            {thread.message_count}
          </span>
        </Link>
      ))}
      {writing ? (
        <span className={cn(tabStyle, 'pointer-events-none text-[#a1a39f]')} aria-disabled="true">
          <Plus strokeWidth={1.75} aria-hidden /> New thread
        </span>
      ) : (
        <Link
          to={`${base}/threads/new`}
          className={cn(tabStyle, 'text-brand hover:text-brand', tab === 'new' && onStyle)}
          aria-current={tab === 'new' ? 'page' : undefined}
        >
          <Plus strokeWidth={1.75} aria-hidden /> New thread
        </Link>
      )}
    </nav>
  )
}

export function TopicLayout({
  bookId,
  topicId,
  tab,
  writing = false,
  status,
  children,
}: {
  bookId: number
  topicId: number
  tab: Tab
  writing?: boolean
  status: (topic: TopicDetail) => { label: string; items?: ReactNode[]; right?: ReactNode }
  children: (topic: TopicDetail) => ReactNode
}) {
  const book = useBook(bookId)
  const topic = useTopic(topicId)
  const data = topic.data

  return (
    <AppShell
      crumbs={[
        { label: 'Library', to: '/' },
        { label: book.data?.title ?? '…', to: `/books/${bookId}` },
        { label: data?.title ?? '…' },
      ]}
      meta={data && `${pad(data.number)} of ${pad(data.topic_count)}`}
      rail="contents"
      bookId={bookId}
      sidebar={book.data && <BookSidebar book={book.data} currentTopicId={topicId} />}
      status={data ? status(data) : { label: tab === 'page' ? 'Page' : 'Thread' }}
      surface
      scrollKey={`${topicId}-${tab}`}
    >
      <div className="flex min-h-full flex-col">
        <div className="border-b border-line">
          <div className="mx-auto flex w-full max-w-[760px] flex-col gap-2.5 px-8 pt-9">
            {data ? (
              <>
                <Eyebrow>
                  Part {data.part.position} · {data.part.title}
                </Eyebrow>
                <h1 className="m-0 font-serif text-[42px] leading-[1.08] font-medium tracking-[-0.02em]">{data.title}</h1>
                {writing ? (
                  <Meta className="flex items-center gap-2 pb-3.5 text-brand">
                    <Spinner className="size-[13px] text-brand" /> Writing this page for the first time
                  </Meta>
                ) : (
                  <Meta className="pb-3.5">
                    Topic {pad(data.number)}
                    {data.reading_minutes > 0 && ` · ${data.reading_minutes} min read`}
                    {data.threads.length > 0 && ` · ${plural(data.threads.length, 'thread')}`}
                    {data.read && ' · Read'}
                  </Meta>
                )}
                <Tabs topic={data} tab={tab} writing={writing} />
              </>
            ) : topic.isError ? (
              <div className="pb-6">
                <Notice>{topic.error.message}</Notice>
              </div>
            ) : (
              <div className="flex flex-col gap-3 pb-6">
                <Skeleton className="h-4 w-40" />
                <Skeleton className="h-11 w-2/3" />
                <Skeleton className="h-4 w-56" />
              </div>
            )}
          </div>
        </div>
        {data && children(data)}
      </div>
    </AppShell>
  )
}
