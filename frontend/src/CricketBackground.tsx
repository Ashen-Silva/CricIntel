import './CricketBackground.css'

const shapes = {
  bat: (
    <g stroke="#f8ff3a">
      <path d="M43 8h14v30l9 9v44q0 5-5 5H39q-5 0-5-5V47l9-9z" />
      <path d="M43 14h14M43 21h14M43 28h14M50 47v40" />
    </g>
  ),
  ball: (
    <g stroke="#ff2bd6">
      <circle cx="50" cy="50" r="38" />
      <path d="M41 13q17 37 0 74M59 13q-17 37 0 74" strokeDasharray="4 5" />
    </g>
  ),
  stumps: (
    <g stroke="#00f0ff">
      <path d="M26 24v70M50 24v70M74 24v70" strokeWidth="7" />
      <path d="M25 16h23M52 16h23" strokeWidth="6" />
    </g>
  ),
  bail: (
    <g stroke="#00f0ff">
      <path d="M8 50h12M80 50h12" strokeWidth="6" />
      <path d="M20 44h60v12H20z" />
    </g>
  ),
  four: (
    <g stroke="#8c7bff">
      <path d="M12 16h76v60H12zM30 76v18M70 76v18" />
      <path d="M57 28L34 57h33M57 28v40" strokeWidth="6" />
    </g>
  ),
  six: (
    <g stroke="#f8ff3a">
      <path d="M12 16h76v60H12zM30 76v18M70 76v18" />
      <path d="M62 28q-26 8-26 28a14 13 0 1 0 14-13q-10 0-14 9" strokeWidth="6" />
    </g>
  ),
}

// left and top are % of the screen; size in px; seconds is one drift cycle
const items: { shape: keyof typeof shapes; left: number; top: number; size: number; seconds: number }[] = [
  { shape: 'bat', left: 3, top: 12, size: 120, seconds: 14 },
  { shape: 'ball', left: 88, top: 9, size: 80, seconds: 11 },
  { shape: 'six', left: 70, top: 24, size: 130, seconds: 17 },
  { shape: 'stumps', left: 90, top: 48, size: 110, seconds: 15 },
  { shape: 'four', left: 2, top: 52, size: 100, seconds: 13 },
  { shape: 'bail', left: 80, top: 72, size: 90, seconds: 10 },
  { shape: 'ball', left: 7, top: 80, size: 60, seconds: 9 },
  { shape: 'bat', left: 92, top: 82, size: 100, seconds: 18 },
]

export default function CricketBackground() {
  return (
    <div className="cricket-bg" aria-hidden="true">
      {items.map(({ shape, left, top, size, seconds }, i) => (
        <svg
          key={i}
          viewBox="0 0 100 100"
          width={size}
          height={size}
          fill="none"
          strokeWidth="3"
          strokeLinejoin="round"
          strokeLinecap="round"
          style={{
            left: `${left}%`,
            top: `${top}%`,
            animationDuration: `${seconds}s`,
            animationDelay: `${-i * 2}s`,
          }}
        >
          {shapes[shape]}
        </svg>
      ))}
    </div>
  )
}