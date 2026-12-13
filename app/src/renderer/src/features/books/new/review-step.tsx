/** Step 3: the reader reviews the proposal, asks for changes, and adds it. */
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { BookOpen, ChevronDown, ChevronRight, ExternalLink, Pencil, RefreshCw } from 'lucide-react'
import { type FormEvent, useState } from 'react'
import { useNavigate } from 'react-router'
import { toast } from 'sonner'
import { Chip, Eyebrow, Meta, Notice, Spinner } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Input } from '@/components/ui/input'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { api } from '@/lib/api'
import { plural } from '@/lib/format'
import type { BookDetail, Outline } from '@/lib/types'
import { keys } from '../queries'
import { DEPTHS } from './describe-step'
import { OutlineEditor, PartsList, ProposalCard, ProposalFooter, ProposalHeader, toOutline } from './proposal'

function AskForChange({ book }: { book: BookDetail }) {
  const client = useQueryClient()
  const [instruction, setInstruction] = useState('')
  const revise = useMutation({
    mutationFn: (text: string) => api.revise(book.id, text),
    onSuccess: ({ book: revised, changes }) => {
      client.setQueryData(keys.book(book.id), revised)
      setInstruction('')
      toast(changes || 'Revised.')
    },
  })
  const send = (text: string) => {
    if (text.trim().length >= 2 && !revise.isPending) revise.mutate(text.trim())
  }
  const submit = (event: FormEvent) => {
    event.preventDefault()
    send(instruction)
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-2.5 rounded-lg border border-line-strong bg-surface p-3.5 shadow-e1">
      <label className="flex flex-col gap-1.5">
        <span className="text-[12.5px] font-semibold text-ink-2">Ask for a change</span>
        <Input
          value={instruction}
          disabled={revise.isPending}
          placeholder="Add a part on evaluation"
          onChange={(e) => setInstruction(e.target.value)}
        />
      </label>
      <div className="flex flex-wrap items-center gap-2">
        <Chip onClick={() => send('Make it shorter')}>Make it shorter</Chip>
        {book.known && <Chip onClick={() => send('Skip what I already know')}>Skip what I already know</Chip>}
        <Button type="submit" variant="outline" size="sm" className="ml-auto" disabled={revise.isPending || instruction.trim().length < 2}>
          {revise.isPending && <Spinner />} {revise.isPending ? 'Revising' : 'Revise'}
        </Button>
      </div>
      {revise.isError && <Notice>{revise.error.message}</Notice>}
    </form>
  )
}

function Answers({ book, onEdit }: { book: BookDetail; onEdit: () => void }) {
  const depth = DEPTHS.find((d) => d.value === book.depth)!
  const rows: [string, string][] = [
    ['Area', book.area],
    ['Goal', book.goal],
    ['You know', book.known],
    ['Depth', `${depth.label}, about ${depth.topics} topics`],
  ]
  return (
    <div className="flex flex-col gap-2">
      <span className="text-[12.5px] font-semibold text-ink-2">Your answers</span>
      <div className="overflow-hidden rounded-lg border border-line bg-surface shadow-e1">
        {rows
          .filter(([, value]) => value)
          .map(([label, value]) => (
            <div key={label} className="flex min-h-[38px] items-center gap-2.5 border-b border-line px-3">
              <Meta className="w-[92px] shrink-0">{label}</Meta>
              <span className="min-w-0 flex-1 truncate">{value}</span>
            </div>
          ))}
        <button
          type="button"
          onClick={onEdit}
          className="flex h-[38px] w-full items-center gap-2.5 px-3 text-left font-medium text-brand hover:bg-hover"
        >
          <Pencil className="size-[15px]" strokeWidth={1.75} aria-hidden />
          <span className="flex-1">Edit your answers</span>
        </button>
      </div>
    </div>
  )
}

function BuiltFrom({ book }: { book: BookDetail }) {
  const [open, setOpen] = useState(false)
  if (!book.sources.length) return null
  return (
    <Collapsible open={open} onOpenChange={setOpen} className="rounded-lg border border-line bg-surface shadow-e1">
      <CollapsibleTrigger className="flex h-11 w-full items-center gap-2.5 rounded-lg px-3.5 text-left hover:bg-hover">
        <BookOpen className="size-[15px] text-ink-3" strokeWidth={1.75} aria-hidden />
        <span className="flex-1">Built from {plural(book.sources.length, 'source')}</span>
        {open ? (
          <ChevronDown className="size-3.5 text-ink-3" strokeWidth={1.75} aria-hidden />
        ) : (
          <ChevronRight className="size-3.5 text-ink-3" strokeWidth={1.75} aria-hidden />
        )}
      </CollapsibleTrigger>
      <CollapsibleContent className="border-t border-line">
        {book.sources.map((source) => (
          <div key={source.id} className="flex items-start gap-2.5 border-b border-line px-3.5 py-2.5 last:border-b-0">
            <div className="flex min-w-0 flex-1 flex-col gap-0.5">
              <span className="font-medium">{source.title}</span>
              <Meta>
                {[
                  source.author,
                  source.kind === 'write-up' || source.kind === 'link' ? 'Write-up' : source.kind === 'notes' ? 'Your file' : 'Book',
                  source.origin === 'user' ? 'yours' : 'found',
                  source.contents_count ? plural(source.contents_count, 'title') + ' read' : '',
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </Meta>
            </div>
            {source.url && (
              <a
                href={source.url}
                target="_blank"
                rel="noreferrer"
                aria-label={`Open ${source.title}`}
                className="flex size-7 items-center justify-center rounded-md text-ink-3 hover:bg-hover hover:text-ink"
              >
                <ExternalLink className="size-3.5" strokeWidth={1.75} />
              </a>
            )}
          </div>
        ))}
      </CollapsibleContent>
    </Collapsible>
  )
}

export function ReviewStep({
  book,
  onEditAnswers,
  onProposeAgain,
  proposing,
}: {
  book: BookDetail
  onEditAnswers: () => void
  onProposeAgain: () => void
  proposing: boolean
}) {
  const client = useQueryClient()
  const navigate = useNavigate()
  const [editing, setEditing] = useState<Outline | null>(null)
  const topics = book.parts.reduce((n, p) => n + p.topics.length, 0)

  const save = useMutation({
    mutationFn: (outline: Outline) => api.editOutline(book.id, outline),
    onSuccess: (saved) => {
      client.setQueryData(keys.book(book.id), saved)
      setEditing(null)
    },
  })
  const publish = useMutation({
    mutationFn: () => api.publish(book.id),
    onSuccess: (added) => {
      client.setQueryData(keys.book(book.id), added)
      void client.invalidateQueries({ queryKey: keys.library })
      navigate(`/books/${added.id}`)
    },
  })
  const error = save.error ?? publish.error

  return (
    <div className="flex flex-wrap items-start gap-x-16 gap-y-11">
      <section className="flex min-w-0 flex-[1_1_400px] flex-col gap-[22px]">
        <div className="flex flex-col gap-3">
          <Eyebrow>Review the proposal</Eyebrow>
          <h1 className="m-0 font-serif text-[36px] leading-[1.08] font-medium tracking-[-0.02em]">
            Does this cover what you want?
          </h1>
          <p className="m-0 max-w-[460px] text-[14.5px] leading-[1.55] text-ink-2">
            Ask for changes in plain words, or edit topics by hand. The book is added only when you approve.
          </p>
        </div>
        <AskForChange book={book} />
        <Answers book={book} onEdit={onEditAnswers} />
        <BuiltFrom book={book} />
      </section>

      <ProposalCard label="Proposed book">
        <ProposalHeader
          book={book}
          eyebrow="Proposed"
          meta={`${plural(book.parts.length, 'part')} · ${plural(topics, 'topic')}`}
          action={
            <Tooltip>
              <TooltipTrigger asChild>
                <Button variant="outline" size="icon" aria-label="Propose again" onClick={onProposeAgain} disabled={proposing}>
                  {proposing ? <Spinner /> : <RefreshCw className="size-4" />}
                </Button>
              </TooltipTrigger>
              <TooltipContent>Propose again from the same sources</TooltipContent>
            </Tooltip>
          }
        />
        {editing ? <OutlineEditor value={editing} onChange={setEditing} /> : <PartsList book={book} />}
        {error && (
          <div className="px-[22px] pb-1">
            <Notice>{error.message}</Notice>
          </div>
        )}
        <ProposalFooter note="Topics are fixed once the book is added. Each page is written the first time you open it.">
          {editing ? (
            <>
              <Button onClick={() => save.mutate(editing)} disabled={save.isPending}>
                {save.isPending && <Spinner className="text-white" />} Save topics
              </Button>
              <Button variant="outline" onClick={() => setEditing(null)}>
                Cancel
              </Button>
            </>
          ) : (
            <>
              <Button onClick={() => publish.mutate()} disabled={publish.isPending}>
                {publish.isPending && <Spinner className="text-white" />} Add to library
              </Button>
              <Button variant="outline" onClick={() => setEditing(toOutline(book))}>
                <Pencil /> Edit topics
              </Button>
            </>
          )}
        </ProposalFooter>
      </ProposalCard>
    </div>
  )
}
