// Shapes returned by the Python API (server/src/carrel/*/schemas.py).

export type Depth = 'overview' | 'standard' | 'deep'
export type SourceKind = 'book' | 'write-up' | 'link' | 'notes'
export type BuildStateName = 'building' | 'ready' | 'failed' | 'stopped'

// ---- books ------------------------------------------------------------------

export interface SourceIn {
  kind: SourceKind
  title: string
  url?: string
  /** A notes file's text. */
  text?: string
}

export interface BookInputs {
  area: string
  goal: string
  known: string
  depth: Depth
  search_web: boolean
  sources: SourceIn[]
}

export interface Stage {
  key: 'understand' | 'sources' | 'contents' | 'merge' | 'check'
  state: 'wait' | 'run' | 'done' | 'skip'
  label: string
  detail: string
}

export interface Build {
  state: BuildStateName
  stages: Stage[]
  /** The part being drafted, and how many are planned, while merging. */
  part: number
  parts: number
  understanding: string
  changes: string
  error: string | null
}

export interface SourceOut {
  id: number
  origin: 'user' | 'found'
  kind: SourceKind
  title: string
  author: string
  url: string
  contents_count: number
}

export interface Outline {
  title: string
  description: string
  parts: { title: string; topics: { title: string; brief: string }[] }[]
}

export interface TopicRef {
  id: number
  number: number
  title: string
}

export interface PartRef {
  id: number
  position: number
  title: string
}

export interface TopicOut extends TopicRef {
  part_id: number
  brief: string
  written: boolean
  read: boolean
  thread_count: number
}

export interface PartOut extends PartRef {
  topics: TopicOut[]
}

export interface BookSummary {
  id: number
  number: number
  status: 'draft' | 'active'
  title: string
  description: string
  area: string
  topic_count: number
  read_count: number
  thread_count: number
  last_topic_id: number | null
  opened_at: string | null
  created_at: string
  build_state: BuildStateName | null
}

export interface BookDetail extends BookSummary {
  goal: string
  known: string
  depth: Depth
  search_web: boolean
  sources: SourceOut[]
  parts: PartOut[]
  build: Build | null
}

export interface Revised {
  book: BookDetail
  changes: string
}

// ---- threads ----------------------------------------------------------------

export interface ThreadSummary {
  id: number
  title: string
  quote: string
  topic_id: number
  topic_number: number
  topic_title: string
  book_id: number
  book_title: string
  message_count: number
  updated_at: string
}

export interface Message {
  id: number
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

export interface ThreadDetail extends ThreadSummary {
  messages: Message[]
  pending: boolean
}

// ---- topics -----------------------------------------------------------------

export interface TopicDetail {
  id: number
  book_id: number
  book_status: 'draft' | 'active'
  number: number
  title: string
  brief: string
  content: string | null
  written_at: string | null
  read: boolean
  reading_minutes: number
  part: PartRef
  topic_count: number
  prev: TopicRef | null
  next: TopicRef | null
  threads: ThreadSummary[]
  writing: boolean
}

// ---- library and search -----------------------------------------------------

export interface Library {
  books: BookSummary[]
  drafts: BookSummary[]
  continue_reading: { book: BookSummary; topic: TopicRef; part: PartRef } | null
  recent_threads: ThreadSummary[]
  totals: { books: number; topics: number; threads: number }
}

export interface SearchHit {
  kind: 'book' | 'topic' | 'thread'
  id: number
  book_id: number
  topic_id: number | null
  title: string
  context: string
  snippet: string
}

export interface SearchResults {
  books: SearchHit[]
  topics: SearchHit[]
  threads: SearchHit[]
}
