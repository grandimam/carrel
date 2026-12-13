/** The shelf: continue reading, open threads, and every book. */
import { ChevronDown, Plus } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { BookCover } from '@/components/book-cover'
import { Eyebrow, Kbd, Meta, Notice, Page, Progress, Segmented, SectionLabel, Spinner } from '@/components/common'
import { AppShell } from '@/components/shell/app-shell'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Skeleton } from '@/components/ui/skeleton'
import { useLibrary } from '@/features/books/queries'
import { plural } from '@/lib/format'
import type { BookSummary, Library } from '@/lib/types'

type Filter = 'all' | 'reading' | 'unstarted'
type Sort = 'opened' | 'title' | 'newest'

const SORTS: Record<Sort, string> = { opened: 'Recently opened', title: 'Title', newest: 'Newest' }

const started = (b: BookSummary) => b.read_count > 0 || b.opened_at !== null

function sortBooks(books: BookSummary[], sort: Sort): BookSummary[] {
  const copy = [...books]
  if (sort === 'title') return copy.sort((a, b) => a.title.localeCompare(b.title))
  if (sort === 'newest') return copy.sort((a, b) => b.number - a.number)
  return copy // the API already orders by last opened
}

function ContinueReading({ library }: { library: Library }) {
  const current = library.continue_reading!
  const { book, topic, part } = current
  const navigate = useNavigate()
  const resume = `/books/${book.id}/topics/${topic.id}`

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement
      if (event.key !== 'Enter' || event.metaKey || event.ctrlKey || target.closest('input, textarea, [role="dialog"], button, a')) return
      navigate(resume)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [navigate, resume])

  return (
    <section aria-label="Continue reading" className="flex flex-wrap rounded-lg border border-line bg-surface shadow-e1">
      <div className="flex min-w-0 flex-[3_1_460px] flex-wrap items-center gap-7 p-7">
        <Link to={`/books/${book.id}`} className="w-[150px] shrink-0 transition-transform hover:-translate-y-[3px]">
          <BookCover number={book.number} title={book.title} />
        </Link>
        <div className="flex min-w-0 flex-[1_1_260px] flex-col gap-2.5">
          <Eyebrow>Continue reading</Eyebrow>
          <div className="font-serif text-[30px] leading-[1.08] font-medium tracking-[-0.02em]">{topic.title}</div>
          <div className="text-[14px] leading-normal text-ink-2">
            {book.title} · Part {part.position}, {part.title} · Topic {topic.number} of {book.topic_count}
          </div>
          <div className="flex max-w-[340px] items-center gap-3 pt-1">
            <Progress value={book.read_count} total={book.topic_count} className="flex-1" />
            <Meta className="whitespace-nowrap">
              {book.read_count} of {book.topic_count} read
            </Meta>
          </div>
          <div className="flex flex-wrap gap-2 pt-2">
            <Button asChild>
              <Link to={resume}>
                Resume <Kbd onDark>↵</Kbd>
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to={`/books/${book.id}`}>Contents</Link>
            </Button>
          </div>
        </div>
      </div>
      {library.recent_threads.length > 0 && (
        <div className="flex min-w-0 flex-[2_1_300px] flex-col gap-0.5 border-l border-line px-3.5 py-5">
          <SectionLabel className="px-3 pt-1 pb-2">Open threads</SectionLabel>
          {library.recent_threads.map((thread) => (
            <Link
              key={thread.id}
              to={`/books/${thread.book_id}/topics/${thread.topic_id}/threads/${thread.id}`}
              className="flex flex-col gap-[3px] rounded-md px-3 py-[9px] hover:bg-hover"
            >
              <span className="font-medium">{thread.title}</span>
              <Meta>
                {thread.topic_title} · {plural(thread.message_count, 'message')}
              </Meta>
            </Link>
          ))}
        </div>
      )}
    </section>
  )
}

const DRAFT_STATE: Record<string, string> = {
  building: 'Draft · building',
  ready: 'Draft · ready to review',
  failed: 'Draft · didn’t finish',
  stopped: 'Draft · stopped',
}

function Shelf({ books, drafts }: { books: BookSummary[]; drafts: BookSummary[] }) {
  return (
    <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-x-7 gap-y-8">
      {books.map((book) => (
        <div key={book.id} className="flex flex-col gap-2">
          <Link to={`/books/${book.id}`} aria-label={book.title} className="transition-transform hover:-translate-y-[3px]">
            <BookCover number={book.number} title={book.title} />
          </Link>
          <Progress value={book.read_count} total={book.topic_count} className="mt-2.5" />
          <Meta>
            {started(book)
              ? `${book.read_count} of ${book.topic_count} read · ${plural(book.thread_count, 'thread')}`
              : plural(book.topic_count, 'topic')}
          </Meta>
        </div>
      ))}
      {drafts.map((draft) => (
        <div key={draft.id} className="flex flex-col gap-2">
          <Link
            to={`/books/new/${draft.id}`}
            aria-label={`Draft: ${draft.title || draft.area}`}
            className="opacity-80 transition-[transform,opacity] hover:-translate-y-[3px] hover:opacity-100"
          >
            <BookCover number={draft.number} title={draft.title || draft.area} />
          </Link>
          <Meta className="mt-3.5 inline-flex items-center gap-1.5">
            {draft.build_state === 'building' && <Spinner className="size-3 text-brand" />}
            {DRAFT_STATE[draft.build_state ?? 'ready']}
          </Meta>
        </div>
      ))}
      <div className="flex flex-col gap-2">
        <Link
          to="/books/new"
          className="flex aspect-[3/4] flex-col items-center justify-center gap-2 rounded-[2px_6px_6px_2px] border border-dashed border-line-strong text-[13px] font-semibold text-ink-2 hover:border-ink-3 hover:bg-hover hover:text-ink"
        >
          <Plus className="size-[18px]" strokeWidth={1.75} aria-hidden />
          New book
        </Link>
        <Meta className="mt-3.5">Name an area to learn</Meta>
      </div>
    </div>
  )
}

function EmptyLibrary() {
  return (
    <section className="flex flex-col items-start gap-4 rounded-lg border border-line bg-surface p-10 shadow-e1">
      <Eyebrow>Start here</Eyebrow>
      <h2 className="m-0 font-serif text-[30px] leading-[1.08] font-medium tracking-[-0.02em]">Your library is empty</h2>
      <p className="m-0 max-w-[520px] text-[15px] leading-[1.55] text-ink-2">
        Name an area you want to learn. Carrel proposes a book of topics in order; each page is written the first
        time you open it, and you can start a thread with the tutor from any passage.
      </p>
      <Button asChild>
        <Link to="/books/new">
          <Plus /> New book
        </Link>
      </Button>
    </section>
  )
}

export function LibraryPage() {
  const library = useLibrary()
  const [filter, setFilter] = useState<Filter>('all')
  const [sort, setSort] = useState<Sort>('opened')
  const data = library.data

  const books = useMemo(() => {
    const all = data?.books ?? []
    const filtered =
      filter === 'reading' ? all.filter(started) : filter === 'unstarted' ? all.filter((b) => !started(b)) : all
    return sortBooks(filtered, sort)
  }, [data, filter, sort])

  const reading = data?.books.filter(started).length ?? 0

  return (
    <AppShell
      crumbs={[{ label: 'Library' }]}
      meta={data && plural(data.totals.books, 'book')}
      rail="library"
      status={{
        label: 'Library',
        items: data ? [plural(data.totals.books, 'book'), `${reading} reading`] : [],
        right: data && plural(data.totals.threads, 'thread'),
      }}
    >
      <Page className="gap-10">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-col gap-2">
            <h1 className="m-0 font-serif text-[44px] leading-[1.08] font-medium tracking-[-0.02em]">Library</h1>
            {data && (
              <Meta>
                {plural(data.totals.books, 'book')} · {plural(data.totals.topics, 'topic')} ·{' '}
                {plural(data.totals.threads, 'thread')}
              </Meta>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Segmented
              label="Filter"
              value={filter}
              onChange={setFilter}
              options={[
                { value: 'all', label: 'All' },
                { value: 'reading', label: 'Reading' },
                { value: 'unstarted', label: 'Not started' },
              ]}
            />
            <Button variant="outline" asChild>
              <Link to="/books/new">
                <Plus /> New book
              </Link>
            </Button>
          </div>
        </div>

        {library.isError && <Notice>{library.error.message}</Notice>}
        {library.isPending && (
          <div className="flex flex-col gap-6">
            <Skeleton className="h-[260px] rounded-lg" />
            <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-7">
              {[0, 1, 2, 3].map((i) => (
                <Skeleton key={i} className="aspect-[3/4]" />
              ))}
            </div>
          </div>
        )}

        {data && data.books.length === 0 && data.drafts.length === 0 && <EmptyLibrary />}
        {data && data.continue_reading && <ContinueReading library={data} />}
        {data && data.books.length + data.drafts.length > 0 && (
          <section className="flex flex-col gap-[18px]">
            <div className="flex items-center justify-between gap-3">
              <SectionLabel>{filter === 'all' ? 'All books' : filter === 'reading' ? 'Reading' : 'Not started'}</SectionLabel>
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" size="sm" className="font-medium text-ink-2">
                    {SORTS[sort]} <ChevronDown />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuRadioGroup value={sort} onValueChange={(v) => setSort(v as Sort)}>
                    {Object.entries(SORTS).map(([value, label]) => (
                      <DropdownMenuRadioItem key={value} value={value}>
                        {label}
                      </DropdownMenuRadioItem>
                    ))}
                  </DropdownMenuRadioGroup>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
            <Shelf books={books} drafts={filter === 'reading' ? [] : data.drafts} />
          </section>
        )}
      </Page>
    </AppShell>
  )
}
