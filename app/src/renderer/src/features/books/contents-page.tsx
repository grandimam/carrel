/** A book's contents: its parts and topics, with reading progress. */
import { useQueryClient } from '@tanstack/react-query'
import { ChevronDown, ChevronRight, MoreHorizontal, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router'
import { toast } from 'sonner'
import { BookCover } from '@/components/book-cover'
import { Eyebrow, Meta, Notice, Num, Page, Progress, ReadMark, ThreadCount } from '@/components/common'
import { AppShell } from '@/components/shell/app-shell'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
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
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Skeleton } from '@/components/ui/skeleton'
import { api } from '@/lib/api'
import { pad, plural } from '@/lib/format'
import type { BookDetail, TopicOut } from '@/lib/types'
import { cn } from '@/lib/utils'
import { keys, useBook } from './queries'

function DeleteBook({ book, open, onOpenChange }: { book: BookDetail; open: boolean; onOpenChange: (open: boolean) => void }) {
  const client = useQueryClient()
  const navigate = useNavigate()
  const remove = async () => {
    try {
      await api.deleteBook(book.id)
      client.removeQueries({ queryKey: keys.book(book.id) })
      await client.invalidateQueries({ queryKey: keys.library })
      navigate('/')
      toast(`Deleted “${book.title}”`)
    } catch (error) {
      toast.error((error as Error).message)
    }
  }
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete “{book.title}”?</AlertDialogTitle>
          <AlertDialogDescription>
            Its {plural(book.topic_count, 'topic')}, written pages and {plural(book.thread_count, 'thread')} are deleted
            too. This can’t be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction variant="destructive" onClick={remove}>
            Delete book
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

/** The parts the reader has collapsed in a book, remembered between visits. */
function useCollapsedParts(bookId: number) {
  const key = `carrel:collapsed-parts:${bookId}`
  const [collapsed, setCollapsed] = useState<number[]>(() => {
    try {
      return JSON.parse(localStorage.getItem(key) ?? '[]') as number[]
    } catch {
      return []
    }
  })
  const setOpen = (partId: number, open: boolean) => {
    const next = open ? collapsed.filter((id) => id !== partId) : [...collapsed, partId]
    setCollapsed(next)
    localStorage.setItem(key, JSON.stringify(next))
  }
  return [collapsed, setOpen] as const
}

/** The parts one below another, each opening and closing on its heading. */
function Parts({ book, current }: { book: BookDetail; current?: TopicOut }) {
  const [collapsed, setOpen] = useCollapsedParts(book.id)
  return (
    <div className="flex flex-col gap-5">
      {book.parts.map((part) => (
        <Collapsible
          key={part.id}
          asChild
          open={!collapsed.includes(part.id)}
          onOpenChange={(open) => setOpen(part.id, open)}
        >
          <section className="flex flex-col gap-px rounded-lg border border-line bg-surface p-2 shadow-e1">
            <CollapsibleTrigger className="group flex w-full items-baseline gap-2.5 rounded-md px-3 pt-3 pb-3.5 text-left hover:bg-hover">
              <ChevronRight className="size-4 self-center text-ink-3 group-data-[state=open]:hidden" strokeWidth={1.75} aria-hidden />
              <ChevronDown className="hidden size-4 self-center text-ink-3 group-data-[state=open]:block" strokeWidth={1.75} aria-hidden />
              <Eyebrow>Part {part.position}</Eyebrow>
              <h2 className="m-0 flex-1 font-serif text-[22px] leading-[1.08] font-medium tracking-[-0.02em]">
                {part.title}
              </h2>
              <Meta>{plural(part.topics.length, 'topic')}</Meta>
            </CollapsibleTrigger>
            <CollapsibleContent className="flex flex-col gap-px">
              {part.topics.map((topic) => {
                const isCurrent = topic.id === current?.id
                return (
                  <Link
                    key={topic.id}
                    to={`/books/${book.id}/topics/${topic.id}`}
                    title={topic.brief}
                    aria-current={isCurrent ? 'true' : undefined}
                    className={cn(
                      'flex min-h-9 items-center gap-3 rounded-md px-3 py-[5px] text-[14px] hover:bg-hover',
                      isCurrent && 'bg-brand-soft font-medium hover:bg-brand-soft',
                    )}
                  >
                    <Num n={topic.number} className={cn(isCurrent && 'text-brand')} />
                    <span className="min-w-0 flex-1">{topic.title}</span>
                    {isCurrent && <Eyebrow>Reading</Eyebrow>}
                    <ThreadCount count={topic.thread_count} />
                    {topic.read && <ReadMark />}
                  </Link>
                )
              })}
            </CollapsibleContent>
          </section>
        </Collapsible>
      ))}
    </div>
  )
}

export function ContentsPage() {
  const bookId = Number(useParams().bookId)
  const book = useBook(bookId)
  const [confirming, setConfirming] = useState(false)
  const data = book.data

  if (data?.status === 'draft') return <Navigate to={`/books/new/${data.id}`} replace />

  const topics = data?.parts.flatMap((p) => p.topics) ?? []
  const current = topics.find((t) => t.id === data?.last_topic_id)
  const resume = current ?? topics.find((t) => !t.read) ?? topics[0]

  return (
    <AppShell
      crumbs={[{ label: 'Library', to: '/' }, { label: data?.title ?? '…' }]}
      meta={data && plural(data.topic_count, 'topic')}
      rail="contents"
      bookId={bookId}
      status={{
        label: 'Contents',
        items: data ? [`${data.read_count} of ${data.topic_count} read`, current ? `Reading ${pad(current.number)}` : 'Not started'] : [],
        right: data && plural(data.thread_count, 'thread'),
      }}
    >
      <Page className="gap-9">
        {book.isError && <Notice>{book.error.message}</Notice>}
        {book.isPending && <Skeleton className="h-[235px] rounded-lg" />}
        {data && (
          <>
            <div className="flex flex-wrap items-end gap-9">
              <BookCover number={data.number} title={data.title} size="lg" />
              <div className="flex min-w-0 flex-[1_1_360px] flex-col gap-3">
                <Eyebrow>Book {pad(data.number)}</Eyebrow>
                <h1 className="m-0 font-serif text-[48px] leading-[1.08] font-medium tracking-[-0.02em]">{data.title}</h1>
                {data.description && (
                  <p className="m-0 max-w-[520px] text-[15px] leading-[1.55] text-ink-2">{data.description}</p>
                )}
                <div className="flex max-w-[400px] items-center gap-3 pt-1">
                  <Progress value={data.read_count} total={data.topic_count} className="flex-1" />
                  <Meta className="whitespace-nowrap">
                    {data.read_count} of {data.topic_count} read · {plural(data.thread_count, 'thread')}
                  </Meta>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {resume && (
                  <Button asChild>
                    <Link to={`/books/${data.id}/topics/${resume.id}`}>
                      {current ? `Resume at ${pad(current.number)}` : 'Start reading'}
                    </Link>
                  </Button>
                )}
                <Button variant="outline" asChild>
                  <Link to={`/threads?book=${data.id}`}>All threads</Link>
                </Button>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button variant="ghost" size="icon" aria-label="More">
                      <MoreHorizontal />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem variant="destructive" onSelect={() => setConfirming(true)}>
                      <Trash2 /> Delete book
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>
            </div>

            <Parts key={data.id} book={data} current={current} />
            <DeleteBook book={data} open={confirming} onOpenChange={setConfirming} />
          </>
        )}
      </Page>
    </AppShell>
  )
}
