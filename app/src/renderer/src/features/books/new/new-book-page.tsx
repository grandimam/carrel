/**
 * New book in three steps: Describe, Build, Review. The draft lives on the
 * server, so its URL survives leaving the page or restarting the app.
 */
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Check } from 'lucide-react'
import { Fragment, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router'
import { Notice, Page } from '@/components/common'
import { AppShell } from '@/components/shell/app-shell'
import { Skeleton } from '@/components/ui/skeleton'
import { api } from '@/lib/api'
import { plural } from '@/lib/format'
import type { BookDetail, BookInputs } from '@/lib/types'
import { cn } from '@/lib/utils'
import { keys, useBook } from '../queries'
import { BuildStep } from './build-step'
import { DescribeStep, EMPTY_INPUTS } from './describe-step'
import { ReviewStep } from './review-step'

type Step = 'describe' | 'build' | 'review'
const STEPS: { key: Step; label: string }[] = [
  { key: 'describe', label: 'Describe' },
  { key: 'build', label: 'Build' },
  { key: 'review', label: 'Review' },
]

function Steps({
  current,
  canSelect,
  onSelect,
}: {
  current: Step
  canSelect: (step: Step) => boolean
  onSelect: (step: Step) => void
}) {
  const at = STEPS.findIndex((s) => s.key === current)
  return (
    <nav aria-label="New book steps" className="flex flex-wrap items-center gap-2.5 text-[12.5px] text-ink-3">
      {STEPS.map((step, i) => {
        const done = i < at
        const on = i === at
        const content = (
          <>
            <span
              className={cn(
                'flex size-5 shrink-0 items-center justify-center rounded-full border border-line-strong bg-surface font-mono text-[10.5px] text-ink-2',
                on && 'border-ink bg-ink text-white',
                done && 'border-transparent bg-ok-soft text-ok',
              )}
            >
              {done ? <Check className="size-3" strokeWidth={1.75} aria-hidden /> : i + 1}
            </span>
            {step.label}
          </>
        )
        const style = cn('inline-flex items-center gap-2 font-medium', on && 'font-semibold text-ink', done && 'text-ink-2')
        return (
          <Fragment key={step.key}>
            {i > 0 && <span aria-hidden className="h-px w-7 bg-line-strong" />}
            {done && canSelect(step.key) ? (
              <button type="button" className={cn(style, 'hover:text-ink')} onClick={() => onSelect(step.key)}>
                {content}
              </button>
            ) : (
              <span className={style} aria-current={on ? 'step' : undefined}>
                {content}
              </span>
            )}
          </Fragment>
        )
      })}
    </nav>
  )
}

function inputsOf(book: BookDetail): BookInputs {
  return {
    area: book.area,
    goal: book.goal,
    known: book.known,
    depth: book.depth,
    search_web: book.search_web,
    // A file's text stays on the server, which keeps it when the file is sent back by name.
    sources: book.sources.filter((s) => s.origin === 'user').map(({ kind, title, url }) => ({ kind, title, url })),
  }
}

export function NewBookPage() {
  const params = useParams()
  const draftId = params.draftId ? Number(params.draftId) : undefined
  const draft = useBook(draftId)
  const navigate = useNavigate()
  const client = useQueryClient()
  const [editingAnswers, setEditingAnswers] = useState(false)

  const saved = (book: BookDetail) => {
    client.setQueryData(keys.book(book.id), book)
    void client.invalidateQueries({ queryKey: keys.library })
  }

  const propose = useMutation({
    mutationFn: (inputs: BookInputs) => (draftId ? api.rebuild(draftId, inputs) : api.createBook(inputs)),
    onSuccess: (book) => {
      saved(book)
      setEditingAnswers(false)
      if (!draftId) navigate(`/books/new/${book.id}`)
    },
  })
  const again = useMutation({ mutationFn: () => api.rebuild(draftId!, null), onSuccess: saved })
  const stop = useMutation({ mutationFn: () => api.stopBuild(draftId!), onSuccess: saved })

  const book = draft.data
  if (book?.status === 'active') return <Navigate to={`/books/${book.id}`} replace />

  const state = book?.build?.state
  const step: Step =
    !book || editingAnswers || state === 'stopped' ? 'describe' : state === 'building' || state === 'failed' ? 'build' : 'review'
  const running = book?.build?.stages.find((s) => s.state === 'run')
  const stepIndex = STEPS.findIndex((s) => s.key === step)

  const selectable = (target: Step) => {
    if (!book || state === 'building') return false
    if (target === 'describe') return true
    if (target === 'review') return state === 'ready'
    return false
  }
  const select = (target: Step) => setEditingAnswers(target === 'describe')

  let body
  if (draftId && draft.isPending) {
    body = <Skeleton className="h-[480px] rounded-lg" />
  } else if (draftId && draft.isError) {
    body = <Notice>{draft.error.message}</Notice>
  } else if (step === 'describe') {
    body = (
      <DescribeStep
        key={book ? `${book.id}-${state}` : 'new'}
        initial={book ? inputsOf(book) : EMPTY_INPUTS}
        busy={propose.isPending}
        error={propose.error?.message ?? null}
        notice={
          state === 'stopped' && !editingAnswers ? (
            <Notice tone="info">Stopped. Your answers are kept; propose again when you’re ready.</Notice>
          ) : undefined
        }
        onSubmit={(inputs) => propose.mutate(inputs)}
      />
    )
  } else if (step === 'build') {
    body = (
      <BuildStep
        book={book!}
        stopping={stop.isPending}
        onStop={() => stop.mutate()}
        retrying={again.isPending}
        onRetry={() => again.mutate()}
        onEdit={() => setEditingAnswers(true)}
      />
    )
  } else {
    body = (
      <ReviewStep
        book={book!}
        onEditAnswers={() => setEditingAnswers(true)}
        proposing={again.isPending}
        onProposeAgain={() => again.mutate()}
      />
    )
  }

  const progress =
    step === 'build' && running
      ? running.key === 'merge' && book?.build?.parts
        ? `Merging part ${book.build.part} of ${book.build.parts}`
        : running.label
      : step === 'build' && state === 'failed'
        ? 'Stopped with an error'
        : STEPS[stepIndex].label

  return (
    <AppShell
      crumbs={[{ label: 'Library', to: '/' }, { label: 'New book' }]}
      meta="Draft"
      rail="library"
      status={{
        label: 'New book',
        items: [`Step ${stepIndex + 1} of 3`, progress],
        right: book?.sources.length ? plural(book.sources.length, 'source') : 'Draft',
      }}
    >
      <Page className="gap-8 pt-9">
        <Steps current={step} canSelect={selectable} onSelect={select} />
        {body}
      </Page>
    </AppShell>
  )
}
