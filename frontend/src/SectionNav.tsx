import { useEffect, useState } from 'react'

const SECTIONS = [
  { id: 'console', label: 'Chase console' },
  { id: 'replay', label: 'Match replay' },
  { id: 'simulator', label: 'Simulator' },
  { id: 'predict', label: 'Predictions' },
  { id: 'analysis', label: 'Players and teams' },
  { id: 'research', label: 'Research lab' },
]

export default function SectionNav() {
  const [active, setActive] = useState('console')

  useEffect(() => {
    const update = () => {
      let current = SECTIONS[0].id
      for (const { id } of SECTIONS) {
        const el = document.getElementById(id)
        if (el && el.getBoundingClientRect().top <= 120) current = id
      }
      setActive(current)
    }
    update()
    window.addEventListener('scroll', update, { passive: true })
    return () => window.removeEventListener('scroll', update)
  }, [])

  return (
    <nav className="ci-nav" aria-label="Page sections">
      {SECTIONS.map(({ id, label }) => (
        <a key={id} href={`#${id}`} aria-current={active === id ? 'location' : undefined}>
          {label}
        </a>
      ))}
    </nav>
  )
}