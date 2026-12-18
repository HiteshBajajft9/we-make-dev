import { useState } from 'react'

// One round only (API_CONTRACT.md): the next request always returns READY.
export default function ClarificationCard({ questions, onAnswer, onUseDefaults, loading }) {
  const [answers, setAnswers] = useState({})

  return (
    <div className="page-enter rounded-2xl border border-amber-300/80 bg-amber-50/95 p-4 shadow-[0_16px_38px_rgba(120,53,15,0.14)] ring-1 ring-amber-200/50">
      <div className="flex items-start gap-3">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white text-amber-700 shadow-sm">?</span>
        <div>
          <div className="text-sm font-bold text-amber-950">Quick Check Before Search</div>
          <div className="mt-0.5 text-xs text-amber-800/80">A couple of details will help narrow your shortlist.</div>
        </div>
      </div>
      <form
        className="mt-3 space-y-3"
        onSubmit={(e) => {
          e.preventDefault()
          const filled = Object.fromEntries(
            questions.map((q) => [q.id, answers[q.id]?.trim() || q.suggested_default]),
          )
          onAnswer(filled)
        }}
      >
        {questions.map((q) => (
          <label key={q.id} className="block">
            <span className="text-sm text-amber-950">{q.question}</span>
            <input
              value={answers[q.id] ?? ''}
              placeholder={q.suggested_default}
              onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}
              className="mt-1 w-full rounded-xl border border-amber-200 bg-white px-3 py-2.5 text-sm focus:border-amber-400 focus:ring-4 focus:ring-amber-100 focus:outline-none"
            />
          </label>
        ))}
        <div className="flex gap-2">
          <button
            type="submit"
            disabled={loading}
            className="flex-1 rounded-xl bg-amber-600 px-3 py-2.5 text-sm font-semibold text-white shadow-sm hover:-translate-y-0.5 hover:bg-amber-700 hover:shadow-md disabled:opacity-60"
          >
            Enter Custom Value
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={onUseDefaults}
            className="flex-1 rounded-xl border border-amber-300 bg-white px-3 py-2.5 text-sm font-medium text-amber-900 hover:-translate-y-0.5 hover:bg-amber-100 disabled:opacity-60"
          >
            Use Smart Defaults
          </button>
        </div>
      </form>
    </div>
  )
}
