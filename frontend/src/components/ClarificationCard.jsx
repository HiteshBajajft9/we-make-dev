import { useState } from 'react'

// One round only (API_CONTRACT.md): the next request always returns READY.
export default function ClarificationCard({ questions, onAnswer, onUseDefaults, loading }) {
  const [answers, setAnswers] = useState({})

  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
      <div className="text-sm font-semibold text-amber-900">Quick check before we search</div>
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
              className="mt-1 w-full rounded-lg border border-amber-300 bg-white px-3 py-2 text-sm focus:ring-2 focus:ring-amber-200 focus:outline-none"
            />
          </label>
        ))}
        <div className="flex gap-2">
          <button
            type="submit"
            disabled={loading}
            className="flex-1 rounded-lg bg-amber-600 px-3 py-2 text-sm font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
          >
            Continue
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={onUseDefaults}
            className="flex-1 rounded-lg border border-amber-300 bg-white px-3 py-2 text-sm font-medium text-amber-900 hover:bg-amber-100 disabled:opacity-60"
          >
            Use smart defaults
          </button>
        </div>
      </form>
    </div>
  )
}
