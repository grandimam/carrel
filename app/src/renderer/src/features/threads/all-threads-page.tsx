/** Every thread, most recent first; optionally one book's. */
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { Meta, Notice, Page } from '@/components/common'
import { AppShell } from '@/components/shell/app-shell'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { keys } from '@/features/books/queries'
import { api } from '@/lib/api'
import { ago, pad, plural } from '@/lib/format'

export function AllThreadsPage() {
  const [params] = useSearchParams()
  const bookFilter = params.get('book') ? Number(params.get('book')) : undefined
  const threads = useQuery({ queryKey: keys.threads, queryFn: api.threads })
  const shown = (threads.data ?? []).filter((t) => bookFilter === undefined || t.book_id === bookFilter)
  const bookTitle = bookFilter !== undefined ? shown[0]?.book_title : undefined

  return (
    <AppShell
      crumbs={[{ label: 'Library', to: '/' }, { label: 'All threads' }]}
      meta={threads.data && plural(shown.length, 'thread')}
      rail="threads"
      bookId={bookFilter}
      status={{ label: 'Threads', items: bookTitle ? [bookTitle] : ['All books'], right: plural(shown.length, 'thread') }}
    >
      <Page className="max-w-[860px] gap-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-col gap-2">
            <h1 className="m-0 font-serif text-[44px] leading-[1.08] font-medium tracking-[-0.02em]">Threads</h1>
            <Meta>{bookTitle ? `In ${bookTitle}` : 'Across your library'}</Meta>
          </div>
          {bookFilter !== undefined && (
            <Button variant="outline" asChild>
              <Link to="/threads">All books</Link>
            </Button>
          )}
        </div>
        {threads.isError && <Notice>{threads.error.message}</Notice>}
        {threads.isPending && <Skeleton className="h-64 rounded-lg" />}
        {threads.data && shown.length === 0 && (
          <Notice tone="info">No threads yet. Select a passage on any page to start one.</Notice>
        )}
        {shown.length > 0 && (
          <section className="flex flex-col gap-0.5 rounded-lg border border-line bg-surface p-2 shadow-e1">
            {shown.map((thread) => (
              <Link
                key={thread.id}
                to={`/books/${thread.book_id}/topics/${thread.topic_id}/threads/${thread.id}`}
                className="flex flex-col gap-[3px] rounded-md px-3 py-[9px] hover:bg-hover"
              >
                <span className="font-medium">{thread.title}</span>
                {thread.quote && (
                  <span className="truncate font-serif text-[14px] text-ink-2">“…{thread.quote}…”</span>
                )}
                <Meta>
                  {bookFilter === undefined && `${thread.book_title} · `}
                  {pad(thread.topic_number)} {thread.topic_title} · {plural(thread.message_count, 'message')} ·{' '}
                  {ago(thread.updated_at)}
                </Meta>
              </Link>
            ))}
          </section>
        )}
      </Page>
    </AppShell>
  )
}
