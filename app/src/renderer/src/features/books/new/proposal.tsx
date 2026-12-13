/** The proposed book's card, shared by the Build and Review steps. */
import { ChevronDown, ChevronRight, Plus, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { BookCover } from '@/components/book-cover'
import { Bar, Eyebrow, Meta, Num, Spinner } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Input } from '@/components/ui/input'
import { plural } from '@/lib/format'
import type { BookDetail, Outline, PartOut } from '@/lib/types'
import { cn } from '@/lib/utils'

export function ProposalCard({ label, children }: { label: string; children: ReactNode }) {
  return (
    <section
      aria-label={label}
      className="flex min-w-0 flex-[1_1_440px] flex-col rounded-lg border border-line bg-surface shadow-e1"
    >
      {children}
    </section>
  )
}

export function ProposalHeader({
  book,
  eyebrow,
  meta,
  action,
}: {
  book: BookDetail
  eyebrow: string
  meta: ReactNode
  action?: ReactNode
}) {
  return (
    <div className="flex items-center gap-[18px] border-b border-line p-[22px]">
      <BookCover number={book.number} title={book.title || book.area} size="xs" />
      <div className="flex min-w-0 flex-1 flex-col gap-[5px]">
        <Eyebrow>{eyebrow}</Eyebrow>
        <h2 className="m-0 font-serif text-[26px] leading-[1.08] font-medium tracking-[-0.02em]">
          {book.title || <span className="text-ink-3">Untitled</span>}
        </h2>
        <Meta>{meta}</Meta>
      </div>
      {action}
    </div>
  )
}

export function ProposalFooter({ children, note }: { children: ReactNode; note?: ReactNode }) {
  return (
    <div className="flex flex-col gap-3.5 border-t border-line px-[22px] pt-[18px] pb-[22px]">
      <div className="flex flex-wrap items-center gap-2">{children}</div>
      {note && <Meta className="leading-normal">{note}</Meta>}
    </div>
  )
}

function PartRow({ part, open, aside }: { part: PartOut; open: boolean; aside: ReactNode }) {
  return (
    <>
      {open ? (
        <ChevronDown className="size-3.5 text-ink-3" strokeWidth={1.75} aria-hidden />
      ) : (
        <ChevronRight className="size-3.5 text-ink-3" strokeWidth={1.75} aria-hidden />
      )}
      <span className="min-w-0 flex-1 truncate">
        Part {part.position} · {part.title}
      </span>
      {aside}
    </>
  )
}

const partRow = 'flex h-10 w-full items-center gap-2.5 rounded-md px-3 text-left text-[14px] font-medium text-ink'
const topicList = 'mb-1.5 ml-[18px] flex flex-col border-l border-line pl-2'

function TopicLine({ number, title, brief }: { number: number; title: string; brief?: string }) {
  return (
    <div title={brief} className="flex min-h-[30px] items-center gap-3 px-2.5 text-ink-2">
      <Num n={number} />
      <span>{title}</span>
    </div>
  )
}

/** Review: every part, collapsible; the first opens by default. */
export function PartsList({ book }: { book: BookDetail }) {
  return (
    <div className="flex flex-col gap-px p-2.5">
      {book.parts.map((part, i) => (
        <Collapsible key={part.id} defaultOpen={i === 0}>
          <PartCollapsible part={part} />
        </Collapsible>
      ))}
    </div>
  )
}

function PartCollapsible({ part }: { part: PartOut }) {
  return (
    <>
      <CollapsibleTrigger className={cn(partRow, 'group hover:bg-hover')}>
        <ChevronRight className="size-3.5 text-ink-3 group-data-[state=open]:hidden" strokeWidth={1.75} aria-hidden />
        <ChevronDown className="hidden size-3.5 text-ink-3 group-data-[state=open]:block" strokeWidth={1.75} aria-hidden />
        <span className="min-w-0 flex-1 truncate">
          Part {part.position} · {part.title}
        </span>
        <Meta>{plural(part.topics.length, 'topic')}</Meta>
      </CollapsibleTrigger>
      <CollapsibleContent className={topicList}>
        {part.topics.map((topic) => (
          <TopicLine key={topic.id} number={topic.number} title={topic.title} brief={topic.brief} />
        ))}
      </CollapsibleContent>
    </>
  )
}

/** Build: parts as they're drafted; the last one is still being written. */
export function DraftingParts({ book, merging }: { book: BookDetail; merging: boolean }) {
  const planned = Math.max(book.build?.parts ?? 0, book.parts.length)
  const waiting = Math.max(0, planned - book.parts.length)
  return (
    <div className="flex flex-col gap-px p-2.5">
      {book.parts.map((part, i) => {
        const current = merging && i === book.parts.length - 1
        return (
          <div key={part.id}>
            <div className={partRow}>
              <PartRow
                part={part}
                open={current}
                aside={
                  current ? (
                    <Meta className="inline-flex items-center gap-1.5 text-brand">
                      <Spinner className="size-3 text-brand" /> Drafting
                    </Meta>
                  ) : (
                    <Meta>{plural(part.topics.length, 'topic')}</Meta>
                  )
                }
              />
            </div>
            {current && (
              <div className={topicList}>
                {part.topics.map((topic) => (
                  <TopicLine key={topic.id} number={topic.number} title={topic.title} />
                ))}
                {[44, 32].map((width) => (
                  <div key={width} className="flex min-h-[30px] items-center gap-3 px-2.5">
                    <Bar className="w-4" />
                    <Bar style={{ width: `${width}%` }} />
                  </div>
                ))}
              </div>
            )}
          </div>
        )
      })}
      {Array.from({ length: book.parts.length ? waiting : 4 }, (_, i) => (
        <div key={i} aria-hidden className="flex h-10 items-center gap-3 px-3">
          <Bar className="w-3.5" />
          <Bar style={{ width: `${[38, 30, 42, 34][i % 4]}%` }} />
        </div>
      ))}
    </div>
  )
}

export function toOutline(book: BookDetail): Outline {
  return {
    title: book.title,
    description: book.description,
    parts: book.parts.map((p) => ({ title: p.title, topics: p.topics.map((t) => ({ title: t.title, brief: t.brief })) })),
  }
}

/** Review: edit topics by hand before the book is added. */
export function OutlineEditor({ value, onChange }: { value: Outline; onChange: (outline: Outline) => void }) {
  const setPart = (i: number, part: Outline['parts'][number]) =>
    onChange({ ...value, parts: value.parts.map((p, j) => (j === i ? part : p)) })
  const small = 'h-8 text-[13.5px]'
  let number = 0

  return (
    <div className="flex flex-col gap-4 p-4">
      <Input
        className={cn(small, 'font-semibold')}
        value={value.title}
        aria-label="Book title"
        onChange={(e) => onChange({ ...value, title: e.target.value })}
      />
      {value.parts.map((part, i) => (
        <div key={i} className="flex flex-col gap-1.5">
          <div className="flex items-center gap-2">
            <Eyebrow className="w-12 shrink-0">Part {i + 1}</Eyebrow>
            <Input
              className={cn(small, 'font-medium')}
              value={part.title}
              aria-label={`Part ${i + 1} title`}
              onChange={(e) => setPart(i, { ...part, title: e.target.value })}
            />
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={`Remove part ${i + 1}`}
              disabled={value.parts.length === 1}
              onClick={() => onChange({ ...value, parts: value.parts.filter((_, j) => j !== i) })}
            >
              <X />
            </Button>
          </div>
          {part.topics.map((topic, k) => {
            number += 1
            return (
              <div key={k} className="flex items-center gap-2 pl-14">
                <Num n={number} className="w-5 shrink-0" />
                <Input
                  className={small}
                  value={topic.title}
                  aria-label={`Topic ${number} title`}
                  onChange={(e) =>
                    setPart(i, {
                      ...part,
                      topics: part.topics.map((t, m) => (m === k ? { ...t, title: e.target.value } : t)),
                    })
                  }
                />
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove topic ${number}`}
                  disabled={part.topics.length === 1}
                  onClick={() => setPart(i, { ...part, topics: part.topics.filter((_, m) => m !== k) })}
                >
                  <X />
                </Button>
              </div>
            )
          })}
          <div className="pl-[84px]">
            <Button
              variant="ghost"
              size="sm"
              className="text-brand"
              onClick={() => setPart(i, { ...part, topics: [...part.topics, { title: 'New topic', brief: '' }] })}
            >
              <Plus /> Add topic
            </Button>
          </div>
        </div>
      ))}
      <div>
        <Button
          variant="outline"
          size="sm"
          onClick={() =>
            onChange({ ...value, parts: [...value.parts, { title: 'New part', topics: [{ title: 'New topic', brief: '' }] }] })
          }
        >
          <Plus /> Add part
        </Button>
      </div>
    </div>
  )
}
