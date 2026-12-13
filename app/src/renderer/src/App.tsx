import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { HashRouter, Navigate, Route, Routes } from 'react-router'
import { SearchProvider } from '@/components/shell/search-dialog'
import { Toaster } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'
import { ContentsPage } from '@/features/books/contents-page'
import { NewBookPage } from '@/features/books/new/new-book-page'
import { LibraryPage } from '@/features/library/library-page'
import { AllThreadsPage } from '@/features/threads/all-threads-page'
import { ThreadPage } from '@/features/threads/thread-page'
import { TopicPage } from '@/features/topics/topic-page'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { refetchOnWindowFocus: false, retry: 1, staleTime: 5_000 },
  },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider delayDuration={400}>
        {/* Hash routing: the renderer is loaded from a file in the packaged app. */}
        <HashRouter>
          <SearchProvider>
            <Routes>
              <Route path="/" element={<LibraryPage />} />
              <Route path="/books/new" element={<NewBookPage />} />
              <Route path="/books/new/:draftId" element={<NewBookPage />} />
              <Route path="/books/:bookId" element={<ContentsPage />} />
              <Route path="/books/:bookId/topics/:topicId" element={<TopicPage />} />
              <Route path="/books/:bookId/topics/:topicId/threads/new" element={<ThreadPage />} />
              <Route path="/books/:bookId/topics/:topicId/threads/:threadId" element={<ThreadPage />} />
              <Route path="/threads" element={<AllThreadsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </SearchProvider>
        </HashRouter>
        <Toaster position="bottom-right" />
      </TooltipProvider>
    </QueryClientProvider>
  )
}
