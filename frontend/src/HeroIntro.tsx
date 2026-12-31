import { useEffect, useRef } from 'react'
import './HeroIntro.css'

// 0 before `from`, 1 after `to`, smooth in between
const range = (p: number, from: number, to: number) =>
  Math.min(1, Math.max(0, (p - from) / (to - from)))
const mix = (a: number, b: number, t: number) => a + (b - a) * t

export default function HeroIntro() {
  const track = useRef<HTMLElement>(null)

  useEffect(() => {
    const root = track.current
    if (!root || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

    const find = <T extends Element>(s: string) => root.querySelector<T>(s)!
    const title = find<HTMLElement>('h1')
    const copy = find<HTMLElement>('.hero p')
    const hint = find<HTMLElement>('.intro-hint')
    const smoke = find<HTMLElement>('.intro-smoke')
    const scene = find<SVGElement>('.intro-scene')
    const bat = find<SVGElement>('.bat')
    const ball = find<SVGElement>('.ball')
    const impact = find<SVGElement>('.impact')
    const six = find<SVGElement>('.six')
    let frame = 0

    const smokeOut = (el: HTMLElement, t: number) => {
      el.style.opacity = String(1 - t)
      el.style.filter = `blur(${t * 18}px)`
      el.style.transform = `translateY(${-90 * t}px) scale(${1 + 0.25 * t})`
    }

    const draw = () => {
      frame = 0
      const box = root.getBoundingClientRect()
      const p = range(-box.top, 0, box.height - window.innerHeight)

      // 1. heading and text drift away like smoke
      smokeOut(title, range(p, 0.06, 0.32))
      smokeOut(copy, range(p, 0.1, 0.36))
      hint.style.opacity = String(1 - range(p, 0, 0.05))
      const s = range(p, 0.08, 0.45)
      smoke.style.opacity = String(Math.sin(s * Math.PI))
      smoke.style.transform = `translateY(${-120 * s}px) scale(${0.6 + s})`

      // 2. bat and ball
      scene.style.opacity = String(range(p, 0.28, 0.4) * (1 - range(p, 0.84, 0.95)))
      const t = range(p, 0.34, 0.86)
      const hit = 0.45

      let angle: number
      if (t < 0.28) angle = mix(20, 75, t / 0.28) // backswing
      else if (t < hit) angle = mix(75, 0, (t - 0.28) / (hit - 0.28)) // downswing
      else angle = mix(0, -120, range(t, hit, 0.7)) // follow through
      bat.setAttribute('transform', `rotate(${angle} 300 130)`)

      let x: number, y: number, scale = 1
      if (t < hit) {
        const k = t / hit
        x = mix(860, 340, k)
        y = mix(220, 330, k * k)
      } else {
        const k = range(t, hit, 1)
        x = mix(340, 880, k)
        y = mix(330, -70, k) - Math.sin(k * Math.PI) * 60
        scale = 1 + k * 0.8
      }
      ball.setAttribute('transform', `translate(${x} ${y}) scale(${scale}) rotate(${t * 900})`)

      const flash = range(t, hit, hit + 0.18)
      impact.style.opacity = String(t < hit ? 0 : 1 - flash)
      impact.setAttribute('r', String(20 + flash * 80))
      six.style.opacity = String(range(t, 0.58, 0.72))
    }

    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(draw)
    }
    draw()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  }, [])

  return (
    <section className="intro-track" ref={track} aria-labelledby="page-title">
      <div className="intro-stage">
        <div className="intro-smoke" aria-hidden="true" />

        <div className="hero">
          <h1 id="page-title">
            Every over changes <span>the equation.</span>
          </h1>
          <p>
            Who’s winning the chase? Enter the runs, balls and wickets left to
            get an estimate learned from past men’s IPL matches. You can also
            replay old chases ball by ball, forecast a first-innings total and
            compare players and teams.
          </p>
        </div>

        <svg className="intro-scene" viewBox="0 0 800 450" aria-hidden="true">
          <g fill="none" stroke="#00f0ff" strokeWidth="7" strokeLinecap="round">
            <path d="M165 250v150M195 250v150M225 250v150M163 242h30M197 242h30" />
          </g>
          <path d="M80 400h640" stroke="#3d3575" strokeWidth="4" />
          <circle className="impact" cx="325" cy="330" r="20" fill="none"
            stroke="#f8ff3a" strokeWidth="5" opacity="0" />
          <g className="bat" fill="#161230" stroke="#f8ff3a" strokeWidth="5"
            strokeLinejoin="round">
            <path d="M291 130h18v80l13 16v135q0 12-12 12h-20q-12 0-12-12V226l13-16z" />
            <path d="M291 148h18M291 166h18M291 184h18M300 232v120" />
          </g>
          <g className="ball" fill="#ff2bd6" stroke="#fff" strokeWidth="2">
            <circle r="18" />
            <path d="M-5-17q9 17 0 34M5-17q-9 17 0 34" fill="none" strokeDasharray="3 3" />
          </g>
          <text className="six" x="560" y="330" fill="#f8ff3a" fontSize="90"
            fontFamily="Bungee, sans-serif" textAnchor="middle" opacity="0">
            SIX!
          </text>
        </svg>

        <span className="intro-hint" aria-hidden="true">Scroll down ↓</span>
      </div>
    </section>
  )
}