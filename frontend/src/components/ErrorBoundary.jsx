import { Component } from 'react'

export default class ErrorBoundary extends Component {
  state = { hasError: false }

  static getDerivedStateFromError() {
    return { hasError: true }
  }

  componentDidCatch(error, info) {
    console.error('Application rendering failed:', error, info.componentStack)
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="flex min-h-screen items-center justify-center px-4 py-10">
          <section role="alert" className="w-full max-w-md rounded-3xl border border-ink/12 bg-white p-7 text-center shadow-[0_24px_65px_rgba(7,42,66,0.16)]">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-paper text-2xl text-brick">❄</div>
            <h1 className="mt-4 text-xl font-bold tracking-tight text-ink">Something went wrong</h1>
            <p className="mt-2 text-sm leading-6 text-ink/75">The page hit an unexpected error. Return to search to start again.</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-5 rounded-xl bg-ink px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-700"
            >
              Return to search
            </button>
          </section>
        </main>
      )
    }

    return this.props.children
  }
}
