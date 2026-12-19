import { memo } from 'react'

const SNOWFLAKE_COUNT = 144
const FLAKE_SIZES = [1, 2, 2, 2, 3, 3, 4, 5, 6]

const SNOWFLAKES = Array.from({ length: SNOWFLAKE_COUNT }, (_, index) => ({
  left: `${(((index * 73) % SNOWFLAKE_COUNT) / SNOWFLAKE_COUNT) * 100}%`,
  top: `${(((index * 89) % SNOWFLAKE_COUNT) / SNOWFLAKE_COUNT) * 100}%`,
  size: `${FLAKE_SIZES[(index * 5) % FLAKE_SIZES.length]}px`,
  opacity: 0.22 + ((index * 17) % 43) / 100,
  duration: `${13 + ((index * 7) % 13)}s`,
  delay: `-${((index * 11) % 29) + 1}s`,
}))

function PineTree({ className = '' }) {
  return (
    <svg aria-hidden="true" className={`winter-pine-tree ${className}`} viewBox="0 0 120 240" fill="none">
      <path d="M60 8 38 55h15L27 98h19L12 147h32L6 194h108l-38-47h32L74 98h19L67 55h15L60 8Z" fill="#285b82" />
      <path d="m60 8-10 22 11-4-16 31 14-5-19 37 16-7-21 40 18-8-24 40h18l13-26 13 26h18l-24-40 18 8-21-40 16 7-19-37 14 5-16-31 11 4L60 8Z" fill="#f4fbff" />
      <path d="M54 190h12v39H54z" fill="#765e50" />
    </svg>
  )
}

function Snowman({ className = '' }) {
  return (
    <svg aria-hidden="true" className={`winter-snowman ${className}`} viewBox="0 0 140 210" fill="none">
      <ellipse cx="70" cy="197" rx="48" ry="9" fill="#8fb5d0" fillOpacity=".3" />
      <path d="m32 111-22-20m22 20L13 127m95-16 22-20m-22 20 19 16" stroke="#765e50" strokeWidth="5" strokeLinecap="round" />
      <path d="m20 99 4-13m94 13-4-13" stroke="#765e50" strokeWidth="3" strokeLinecap="round" />
      <circle cx="70" cy="151" r="42" fill="#fbfdff" stroke="#c7dff1" strokeWidth="3" />
      <circle cx="70" cy="94" r="31" fill="#fbfdff" stroke="#c7dff1" strokeWidth="3" />
      <circle cx="70" cy="39" r="24" fill="#fbfdff" stroke="#c7dff1" strokeWidth="3" />
      <path d="M39 78h62l-8 17H47l-8-17Z" fill="#b94e57" />
      <path d="M88 87v34l-13-7V93l13-6Z" fill="#b94e57" />
      <path d="M42 22h56v8H42zM49 22V8h42v14" fill="#123c62" />
      <path d="M49 22V8h42v14" stroke="#123c62" strokeWidth="3" strokeLinejoin="round" />
      <path d="M50 29h40v5H50z" fill="#7fb5e5" />
      <circle cx="62" cy="39" r="2.5" fill="#173c5a" />
      <circle cx="78" cy="39" r="2.5" fill="#173c5a" />
      <path d="m70 44 19 5-19 5v-10Z" fill="#e8924b" />
      <circle cx="61" cy="51" r="1.7" fill="#b94e57" />
      <circle cx="68" cy="53" r="1.7" fill="#b94e57" />
      <circle cx="75" cy="52" r="1.7" fill="#b94e57" />
      <circle cx="70" cy="91" r="3" fill="#173c5a" />
      <circle cx="70" cy="106" r="3" fill="#173c5a" />
      <circle cx="70" cy="139" r="3.5" fill="#173c5a" />
      <circle cx="70" cy="155" r="3.5" fill="#173c5a" />
      <circle cx="70" cy="171" r="3.5" fill="#173c5a" />
    </svg>
  )
}

function WinterBackdrop() {
  return (
    <div aria-hidden="true" className="winter-backdrop pointer-events-none absolute inset-0 z-[1] overflow-hidden">
      <div className="winter-sky absolute inset-0" />
      <svg
        className="winter-landscape absolute inset-x-0 bottom-0 h-72 w-full sm:h-80 lg:h-96"
        viewBox="0 0 1440 360"
        preserveAspectRatio="none"
        fill="none"
      >
        <path d="M0 174c146-75 235-41 374 15 138 56 229-51 367-55 163-4 231 102 365 71 127-30 202-75 334-20v175H0V174Z" fill="#d8ebfb" fillOpacity=".74" />
        <path d="M0 232c171-74 275-13 416 13 150 28 222-46 365-26 151 21 231 99 371 66 105-25 194-26 288 14v61H0v-128Z" fill="#eff8ff" fillOpacity=".9" />
        <path d="M0 296c150-37 250-4 395 12 182 20 260-36 410-13 171 26 264 64 390 31 93-24 164-19 245 4v30H0v-64Z" fill="#fff" fillOpacity=".88" />
      </svg>

      <div className="winter-pines winter-pines-left absolute bottom-[8%] left-0 hidden items-end opacity-60 sm:flex">
        <PineTree className="h-28 w-14" />
        <PineTree className="-ml-7 h-44 w-24" />
        <PineTree className="-ml-8 h-32 w-16" />
      </div>
      <div className="winter-pines winter-pines-right absolute right-0 bottom-[8%] hidden items-end opacity-60 sm:flex">
        <PineTree className="h-32 w-16" />
        <PineTree className="-ml-8 h-44 w-24" />
        <PineTree className="-ml-7 h-28 w-14" />
      </div>

      <div className="winter-pines winter-pines-hero-left absolute top-[180px] left-0 hidden items-end opacity-30 2xl:flex">
        <PineTree className="h-40 w-20" />
        <PineTree className="-ml-4 h-28 w-14" />
      </div>
      <div className="winter-pines winter-pines-hero-right absolute top-[180px] right-0 hidden items-end opacity-30 2xl:flex">
        <PineTree className="h-28 w-14" />
        <PineTree className="-ml-4 h-40 w-20" />
      </div>

      <Snowman className="winter-snowman-hero-left absolute top-[440px] left-0 hidden h-12 w-8 opacity-30 lg:block xl:top-[410px] xl:left-[-0.5rem] xl:h-16 xl:w-10 xl:opacity-35 2xl:top-[350px] 2xl:left-0 2xl:h-32 2xl:w-20 2xl:opacity-40" />
      <Snowman className="winter-snowman-hero-right absolute top-[440px] right-0 hidden h-12 w-8 scale-x-[-1] opacity-30 lg:block xl:top-[410px] xl:right-[-0.5rem] xl:h-16 xl:w-10 xl:opacity-35 2xl:top-[350px] 2xl:right-0 2xl:h-32 2xl:w-20 2xl:opacity-40" />

      <Snowman className="winter-snowman-left absolute bottom-[8%] left-2 hidden h-32 w-20 opacity-90 xl:block" />
      <Snowman className="winter-snowman-right absolute right-2 bottom-[8%] hidden h-32 w-20 scale-x-[-1] opacity-90 xl:block" />

      <div className="winter-snowfall absolute inset-0">
        {SNOWFLAKES.map((flake, index) => (
          <span
            key={index}
            className="winter-flake"
            style={{
              '--flake-left': flake.left,
              '--flake-top': flake.top,
              '--flake-size': flake.size,
              '--flake-opacity': flake.opacity,
              '--flake-duration': flake.duration,
              '--flake-delay': flake.delay,
            }}
          />
        ))}
      </div>
    </div>
  )
}

export default memo(WinterBackdrop)
