import { useEffect, useState } from 'react'

const STEPS = ['Reading what you need…', 'Checking the air…', 'Counting foggy mornings…', 'Measuring distances…', 'Writing why each home fits…']

export default function LoadingHomes() {
  const [step, setStep] = useState(0)
  useEffect(() => {
    const timer = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 1300)
    return () => clearInterval(timer)
  }, [])

  return (
    <div className="space-y-3">
      <p role="status" className="px-1 text-xl font-bold text-ink sm:text-2xl">{STEPS[step]}</p>
      <div aria-hidden="true" className="grid gap-3 min-[560px]:grid-cols-2">
        {Array.from({ length: 4 }, (_, i) => (
          <div key={i} className="animate-pulse rounded-2xl border border-ink/12 bg-white p-4">
            <div className="flex justify-between">
              <div className="h-5 w-24 rounded-full bg-ink/[0.07]" />
              <div className="h-14 w-14 rounded-full border-4 border-ink/12" />
            </div>
            <div className="mt-3 h-6 w-32 rounded bg-ink/[0.07]" />
            <div className="mt-2 h-4 w-40 rounded bg-ink/[0.07]" />
            <div className="mt-5 h-20 rounded-xl bg-ink/[0.04]" />
          </div>
        ))}
      </div>
    </div>
  )
}
