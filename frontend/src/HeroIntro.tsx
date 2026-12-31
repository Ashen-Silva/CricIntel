import { useEffect, useRef, useState } from 'react'
import './HeroIntro.css'

const range = (p: number, from: number, to: number) =>
  Math.min(1, Math.max(0, (p - from) / (to - from)))
const mix = (a: number, b: number, k: number) => a + (b - a) * k

// Each pose: time, bat angle, then x,y pairs:
// head, neck, hip, hands, back elbow, front elbow, back knee, back foot, front knee, front foot
const POSES = [
  // stance
  [0, 100, 338,162, 325,198, 305,275, 345,262, 305,240, 358,232, 285,333, 275,390, 350,333, 365,390],
  // backlift
  [0.28, 230, 318,160, 305,196, 295,272, 258,185, 262,232, 316,222, 268,330, 262,390, 347,330, 375,390],
  // contact
  [0.45, 352, 306,162, 294,198, 300,272, 350,215, 308,242, 340,196, 262,328, 250,390, 338,330, 335,390],
  // follow-through
  [0.65, 170, 322,160, 308,196, 312,270, 268,175, 270,224, 322,168, 296,328, 266,390, 345,328, 340,390],
  [1, 155, 325,160, 310,196, 313,270, 264,188, 268,236, 320,176, 298,328, 268,390, 346,328, 340,390],
]

function poseAt(t: number) {
  const i = Math.max(1, POSES.findIndex((pose) => pose[0] >= t))
  const a = POSES[i - 1]
  const b = POSES[i]
  let k = range(t, a[0], b[0])
  k = b[0] === 0.45 ? k * k : k * k * (3 - 2 * k) // the downswing speeds up
  return a.map((value, n) => mix(value, b[n], k))
}

function Limb({ d, width, colour }: { d: string; width: number; colour: string }) {
  return (
    <g fill="none" strokeLinecap="round" strokeLinejoin="round">
      <path d={d} stroke="#0a0817" strokeWidth={width + 6} />
      <path d={d} stroke={colour} strokeWidth={width} />
    </g>
  )
}

function Scene({ t }: { t: number }) {
  const [, angle, hx, hy, nx, ny, px, py, gx, gy, ax, ay, bx, by, kx, ky, fx, fy, lx, ly, mx, my] =
    poseAt(t)
  const hit = 0.45

  // short ball: pitches, rises to the bat, then sails away
  let x: number, y: number, size = 1
  if (t < 0.28) {
    const k = t / 0.28
    x = mix(780, 610, k)
    y = mix(220, 388, k * k)
  } else if (t < hit) {
    const k = range(t, 0.28, hit)
    x = mix(610, 448, k)
    y = mix(388, 207, k)
  } else {
    const k = range(t, hit, 1)
    x = mix(448, 880, k)
    y = mix(207, -80, k) - Math.sin(k * Math.PI) * 70
    size = 1 + k
  }
  const flash = range(t, hit, hit + 0.18)

  return (
    <>
      <path d="M175 270v130M198 270v130M221 270v130M173 263h23M200 263h23" fill="none"
        stroke="#00f0ff" strokeWidth="6" strokeLinecap="round" />
      <path d="M80 402h640" stroke="#3d3575" strokeWidth="4" />

      <Limb d={`M${nx} ${ny}L${ax} ${ay}L${gx} ${gy}`} width={16} colour="#5b4fc4" />
      <Limb d={`M${px} ${py}L${kx} ${ky}`} width={26} colour="#5b4fc4" />
      <Limb d={`M${kx} ${ky}L${fx} ${fy}`} width={24} colour="#aea8da" />
      <Limb d={`M${fx} ${fy}l24 4`} width={13} colour="#00f0ff" />
      <Limb d={`M${nx} ${ny}L${px} ${py}`} width={46} colour="#8c7bff" />
      <Limb d={`M${px} ${py}L${lx} ${ly}`} width={28} colour="#8c7bff" />
      <Limb d={`M${lx} ${ly}L${mx} ${my}`} width={28} colour="#f4f2ff" />
      <Limb d={`M${mx} ${my}l24 4`} width={14} colour="#00f0ff" />

      <g transform={`translate(${gx} ${gy}) rotate(${angle})`} stroke="#f8ff3a" strokeWidth="4"
        strokeLinejoin="round" fill="#161230">
        <path d="M-6-5H40l10-9h82q8 0 8 8v12q0 8-8 8H50L40 5H-6z" />
        <path d="M6-5v10M17-5v10M28-5v10M55 0h70" />
      </g>

      <g transform={`translate(${hx} ${hy})`}>
        <path d="M-10 8q2 20 14 24" stroke="#d9a27a" strokeWidth="14" fill="none" />
        <path d="M4 8h16q3 12-6 19H4z" fill="#d9a27a" />
        <path d="M-23 6a23 23 0 0 1 46-7l13 3-13 6v3h-44z" fill="#ff2bd6"
          stroke="#0a0817" strokeWidth="3" />
        <path d="M2 13h23M4 21h20M23 9q5 14-9 23" fill="none" stroke="#00f0ff" strokeWidth="3" />
      </g>

      <Limb d={`M${nx} ${ny}L${bx} ${by}L${gx} ${gy}`} width={17} colour="#ff2bd6" />
      <g transform={`translate(${gx} ${gy})`} fill="#f4f2ff" stroke="#0a0817" strokeWidth="3">
        <circle r="13" />
        <circle cx="10" cy="3" r="10" />
      </g>

      {t >= hit && (
        <circle cx="448" cy="207" r={18 + flash * 70} fill="none" stroke="#f8ff3a"
          strokeWidth="5" opacity={1 - flash} />
      )}
      <g transform={`translate(${x} ${y}) scale(${size}) rotate(${t * 900})`} fill="#ff2bd6"
        stroke="#fff" strokeWidth="2">
        <circle r="13" />
        <path d="M-4-12q7 12 0 24M4-12q-7 12 0 24" fill="none" strokeDasharray="3 3" />
      </g>
      <text x="610" y="310" fill="#f8ff3a" fontSize="96" fontFamily="Bungee, sans-serif"
        textAnchor="middle" opacity={range(t, 0.6, 0.74)}>
        SIX!
      </text>
    </>
  )
}

export default function HeroIntro() {
  const track = useRef<HTMLElement>(null)
  const [p, setP] = useState(0) // scroll progress through the intro, 0 to 1

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    let frame = 0
    const update = () => {
      frame = 0
      const box = track.current?.getBoundingClientRect()
      if (box) setP(range(-box.top, 0, box.height - window.innerHeight))
    }
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update)
    }
    update()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  }, [])

  const smokeOut = (k: number) => ({
    opacity: 1 - k,
    filter: `blur(${k * 18}px)`,
    transform: `translateY(${-90 * k}px) scale(${1 + 0.25 * k})`,
  })
  const s = range(p, 0.08, 0.45)

  return (
    <section className="intro-track" ref={track} aria-labelledby="page-title">
      <div className="intro-stage">
        <div className="intro-smoke" aria-hidden="true"
          style={{ opacity: Math.sin(s * Math.PI), transform: `translateY(${-120 * s}px) scale(${0.6 + s})` }} />

        <div className="hero">
          <h1 id="page-title" style={smokeOut(range(p, 0.06, 0.32))}>
            Every over changes <span>the equation.</span>
          </h1>
          <p style={smokeOut(range(p, 0.1, 0.36))}>
            Who’s winning the chase? Enter the runs, balls and wickets left to
            get an estimate learned from past men’s IPL matches. You can also
            replay old chases ball by ball, forecast a first-innings total and
            compare players and teams.
          </p>
        </div>

        <svg className="intro-scene" viewBox="0 0 800 450" aria-hidden="true"
          style={{ opacity: range(p, 0.28, 0.4) * (1 - range(p, 0.84, 0.95)) }}>
          <Scene t={range(p, 0.34, 0.86)} />
        </svg>

        <span className="intro-hint" aria-hidden="true" style={{ opacity: 1 - range(p, 0, 0.05) }}>
          Scroll down ↓
        </span>
      </div>
    </section>
  )
}