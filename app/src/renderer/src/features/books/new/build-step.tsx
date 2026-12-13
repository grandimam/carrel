/** Step 2: the draft builds in the background; progress is polled from the server. */
import { Check, Minus } from 'lucide-react'
import { Eyebrow, Meta, Notice, Progress, Spinner } from '@/components/common'
import { Button } from '@/components/ui/button'
import { plural } from '@/lib/format'
import type { BookDetail, Stage } from '@/lib/types'
import { cn } from '@/lib/utils'
import { DEPTHS } from './describe-step'
import { DraftingParts, ProposalCard, ProposalFooter, ProposalHeader } from './proposal'

function Dot({ state }: { state: Stage['state'] }) {
  const base = 'flex size-[22px] shrink-0 items-center justify-center rounded-full'
  if (state === 'done')
    return (
      <span className={cn(base, 'bg-ok-soft text-ok')}>
        <Check className="size-[13px]" strokeWidth={1.75} aria-label="Done" />
      </span>
    )
  if (state === 'run')
    return (
      <span className={cn(base, 'bg-brand-soft')}>
        <Spinner className="size-[13px] text-brand" />
      </span>
    )
  if (state === 'skip')
    return (
      <span className={cn(base, 'bg-sunken text-ink-3')}>
        <Minus className="size-[13px]" strokeWidth={1.75} aria-label="Skipped" />
      </span>
    )
  return <span className={cn(base, 'border border-dashed border-line-strong')} aria-label="Waiting" />
}

function Timeline({ book }: { book: BookDetail }) {
  const build = book.build!
  return (
    <ol className="m-0 list-none rounded-lg border border-line bg-surface px-[18px] py-1 shadow-e1">
      {build.stages.map((stage) => (
        <li key={stage.key} className="flex gap-3 border-b border-line py-[13px] last:border-b-0">
          <Dot state={stage.state} />
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <div className={cn(stage.state === 'wait' || stage.state === 'skip' ? 'font-medium text-ink-3' : 'font-semibold')}>
              {stage.label}
            </div>
            {stage.key === 'merge' && stage.state === 'run' && build.parts > 0 ? (
              <div className="flex max-w-[300px] items-center gap-3 pt-0.5">
                <Progress value={Math.max(build.part - 0.5, 0)} total={build.parts} className="flex-1" />
                <Meta className="whitespace-nowrap">
                  Part {build.part} of {build.parts}
                </Meta>
              </div>
            ) : (
              stage.detail && <Meta className="leading-normal">{stage.detail}</Meta>
            )}
          </div>
        </li>
      ))}
    </ol>
  )
}

export function BuildStep({
  book,
  stopping,
  onStop,
  onRetry,
  onEdit,
  retrying,
}: {
  book: BookDetail
  stopping: boolean
  onStop: () => void
  onRetry: () => void
  onEdit: () => void
  retrying: boolean
}) {
  const build = book.build!
  const failed = build.state === 'failed'
  const merging = build.stages.some((s) => s.key === 'merge' && s.state === 'run')
  const depth = DEPTHS.find((d) => d.value === book.depth)!
  const topics = book.parts.reduce((n, p) => n + p.topics.length, 0)

  return (
    <div className="flex flex-wrap items-start gap-x-16 gap-y-11">
      <section className="flex min-w-0 flex-[1_1_400px] flex-col gap-[22px]">
        <div className="flex flex-col gap-3">
          <Eyebrow>{failed ? 'The proposal stopped' : 'Building the proposal'}</Eyebrow>
          <h1 className="m-0 font-serif text-[36px] leading-[1.08] font-medium tracking-[-0.02em]">
            Reading the sources and drafting your contents
          </h1>
          <p className="m-0 max-w-[460px] text-[14.5px] leading-[1.55] text-ink-2">
            {[book.area, book.goal, `${depth.label} depth`].filter(Boolean).join(' · ')}
          </p>
        </div>
        <Timeline book={book} />
        {failed ? (
          <>
            <Notice>{build.error ?? 'Something went wrong while building.'}</Notice>
            <div className="flex flex-wrap items-center gap-2">
              <Button onClick={onRetry} disabled={retrying}>
                {retrying && <Spinner className="text-white" />} Try again
              </Button>
              <Button variant="outline" onClick={onEdit}>
                Edit your answers
              </Button>
            </div>
          </>
        ) : (
          <div className="flex flex-wrap items-center gap-3.5">
            <Button variant="outline" onClick={onStop} disabled={stopping}>
              {stopping && <Spinner />} Stop
            </Button>
            <Meta>You can leave this page. The draft keeps building.</Meta>
          </div>
        )}
      </section>

      <ProposalCard label="Proposal so far">
        <ProposalHeader
          book={book}
          eyebrow={failed ? 'Draft' : 'Drafting'}
          meta={
            book.parts.length
              ? merging
                ? `${book.parts.length} of ${Math.max(build.parts, book.parts.length)} parts so far`
                : `${plural(book.parts.length, 'part')} · ${plural(topics, 'topic')}`
              : 'Parts appear here as they’re drafted'
          }
        />
        <DraftingParts book={book} merging={merging} />
        <ProposalFooter>
          <Button disabled>Add to library</Button>
          <Meta>Available when the draft is complete</Meta>
        </ProposalFooter>
      </ProposalCard>
    </div>
  )
}
