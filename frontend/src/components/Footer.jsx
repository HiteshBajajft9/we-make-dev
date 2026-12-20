const COLUMNS = [
  ['Explore', [['Search homes', '#search'], ['Winter by city', '#cities'], ['Back to top', '#top']]],
  ['Data', [
    ['Weather and air: Open-Meteo', 'https://open-meteo.com/'],
    ['Places and map: OpenStreetMap', 'https://www.openstreetmap.org/copyright'],
    ['Homes: 99acres, via Kaggle', null],
  ]],
]

export default function Footer() {
  return (
    <footer className="relative mt-16 overflow-hidden">
      <div className="relative z-10 mx-auto grid max-w-7xl gap-8 px-4 pt-12 sm:grid-cols-[1.6fr_1fr_1.4fr] sm:px-6 lg:absolute lg:top-[9%] lg:right-[11%] lg:left-[32%] xl:right-[6%] xl:left-[33%] lg:p-0">
        <div>
          <div className="font-display text-3xl font-semibold text-ink">Winter Flat Finder</div>
          <p className="mt-2 max-w-xs text-sm leading-6 text-ink/80">Because the same flat can feel very different in December.</p>
          <p className="mt-4 text-xs text-ink/75">Built for WeMakeDevs × AWS Winter Hacks, 2026.</p>
        </div>
        {COLUMNS.map(([title, links]) => (
          <div key={title}>
            <h2 className="text-xs font-bold tracking-[0.12em] text-ink uppercase">{title}</h2>
            <ul className="mt-3 space-y-2 text-sm text-ink/80">
              {links.map(([label, href]) => (
                <li key={label}>{href ? <a href={href} className="hover:text-brick hover:underline">{label}</a> : label}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <img src="/footer.webp" alt="" loading="lazy" className="footer-art block w-full" />
    </footer>
  )
}
