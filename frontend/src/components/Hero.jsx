export default function Hero() {
  return (
    <header className="relative isolate flex h-[94svh] max-h-[960px] min-h-[600px] lg:h-[100svh] lg:max-h-none lg:min-h-[58vw] flex-col overflow-hidden bg-[#f9f2e2]">
      <img
        src="/hero.webp"
        alt=""
        fetchPriority="high"
        className="hero-art absolute inset-0 -z-10 h-full w-full object-cover object-[55%_100%] sm:object-bottom"
      />
      <nav className="mx-auto flex w-full max-w-7xl items-center justify-between gap-4 px-4 py-5 sm:px-6 lg:px-8" aria-label="Main">
        <a href="#top" className="rounded-full bg-paper/90 px-4 py-2 font-display text-lg font-semibold text-ink shadow-sm">Winter Flat Finder</a>
        <div className="flex items-center gap-1 rounded-full bg-paper/90 p-1 text-sm font-medium text-ink shadow-sm">
          <a href="#cities" className="hidden rounded-full px-4 py-1.5 hover:bg-ink/10 sm:block">Winter by city</a>
          <a href="#search" className="rounded-full bg-ink px-4 py-1.5 text-white hover:bg-ink/85">Search</a>
        </div>
      </nav>
      <div className="page-enter mx-auto mt-[3vh] max-w-3xl lg:mt-[1.5vw] lg:max-w-[62vw] px-5 text-center">
        <h1 className="font-display text-[42px] leading-[1.04] font-medium tracking-[-0.025em] text-ink sm:text-6xl lg:text-[5vw]">
          Find a home that feels <br className="hidden lg:block" />good in <em className="text-brick">winter.</em>
        </h1>
        <p className="mx-auto mt-4 max-w-md text-base leading-6 text-ink/85 sm:text-lg lg:mt-[1.1vw] lg:max-w-none lg:whitespace-nowrap">
          Flats in Gurgaon and Mumbai, ranked by smog, fog and rain, not just rent.
        </p>
        <a
          href="#search"
          className="mt-6 lg:mt-5 inline-flex items-center gap-2 rounded-full bg-ink px-7 py-3.5 text-base font-semibold text-white shadow-[0_12px_30px_rgba(31,42,68,0.3)] transition hover:-translate-y-0.5 hover:bg-brick focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
        >
          Find my winter home <span aria-hidden="true">↓</span>
        </a>
      </div>
    </header>
  )
}
