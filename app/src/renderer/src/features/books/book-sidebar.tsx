/** The book's table of contents beside a page or thread. */
import { ChevronDown, ChevronRight } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { BookCover } from '@/components/book-cover'
import { Num, Progress, ReadMark, ThreadCount } from '@/components/common'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import type { BookDetail, PartOut } from '@/lib/types'
import { cn } from '@/lib/utils'

function Part({ book, part, currentTopicId }: { book: BookDetail; part: PartOut; currentTopicId: number }) {
  const holdsCurrent = part.topics.some((t) => t.id === currentTopicId)
  const [open, setOpen] = useState(holdsCurrent)
  useEffect(() => {
    if (holdsCurrent) setOpen(true)
  }, [holdsCurrent])

  return (
    <Collapsible open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger
        className={cn(
          'flex h-8 w-full items-center gap-2.5 rounded-md px-2.5 text-left text-[13.5px] text-ink-2 hover:bg-hover hover:text-ink',
          open && 'font-semibold text-ink',
        )}
      >
        {open ? (
          <ChevronDown className="size-3.5 text-ink-3" strokeWidth={1.75} aria-hidden />
        ) : (
          <ChevronRight className="size-3.5 text-ink-3" strokeWidth={1.75} aria-hidden />
        )}
        <span className="min-w-0 flex-1 truncate">
          Part {part.position} · {part.title}
        </span>
        <Num n={part.topics.length} className="font-normal" />
      </CollapsibleTrigger>
      <CollapsibleContent className="mt-0.5 mb-1.5 ml-4 flex flex-col gap-px border-l border-line pl-1.5">
        {part.topics.map((topic) => {
          const current = topic.id === currentTopicId
          return (
            <Link
              key={topic.id}
              to={`/books/${book.id}/topics/${topic.id}`}
              aria-current={current ? 'page' : undefined}
              className={cn(
                'flex h-8 items-center gap-2.5 rounded-md px-2.5 text-[13.5px] text-ink-2 hover:bg-hover hover:text-ink',
                current && 'bg-brand-soft font-medium text-ink hover:bg-brand-soft',
              )}
            >
              <Num n={topic.number} className={cn(current && 'text-brand')} />
              <span className="min-w-0 flex-1 truncate">{topic.title}</span>
              <ThreadCount count={topic.thread_count} />
              {topic.read && <ReadMark />}
            </Link>
          )
        })}
      </CollapsibleContent>
    </Collapsible>
  )
}

export function BookSidebar({ book, currentTopicId }: { book: BookDetail; currentTopicId: number }) {
  return (
    <>
      <Link
        to={`/books/${book.id}`}
        className="flex h-11 items-center gap-2.5 rounded-md px-2.5 font-semibold text-ink hover:bg-hover"
      >
        <BookCover number={book.number} title={book.title} size="mini" />
        <span className="min-w-0 flex-1 truncate">{book.title}</span>
      </Link>
      <div className="flex items-center gap-3 px-2.5 pt-0.5 pb-3.5">
        <Progress value={book.read_count} total={book.topic_count} className="flex-1" />
        <span className="text-[12.5px] whitespace-nowrap text-ink-3">
          {book.read_count} / {book.topic_count}
        </span>
      </div>
      {book.parts.map((part) => (
        <Part key={part.id} book={book} part={part} currentTopicId={currentTopicId} />
      ))}
    </>
  )
}
