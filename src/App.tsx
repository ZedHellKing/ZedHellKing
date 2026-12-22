import {
  Activity,
  ArrowUpRight,
  Github,
  Orbit,
  Radio,
  Zap,
} from 'lucide-react';

import wormGif from '../github-profile/assets/zedhellking-worm.gif';

const telemetry = [
  { label: 'TARGETS TRACKED', value: '04', tone: 'violet' },
  { label: 'GROWTH PROTOCOL', value: 'ACTIVE', tone: 'green' },
  { label: 'PALETTE CYCLE', value: '07 COLORS', tone: 'cyan' },
];

const capabilities = [
  {
    icon: Orbit,
    eyebrow: '01 / HUNT',
    title: 'Signal seeking',
    description: 'A living trail continuously locks onto the nearest energy source.',
    tone: 'violet',
  },
  {
    icon: Zap,
    eyebrow: '02 / CONSUME',
    title: 'Energy response',
    description: 'Every collision triggers a burst of particles and a longer body.',
    tone: 'pink',
  },
  {
    icon: Radio,
    eyebrow: '03 / EVOLVE',
    title: 'Color rotation',
    description: 'Seven neon states blend through the identity without a hard cut.',
    tone: 'cyan',
  },
];

function App() {
  return (
    <main className="identity-shell">
      <div className="ambient ambient-violet" />
      <div className="ambient ambient-cyan" />

      <nav className="topbar" aria-label="Primary navigation">
        <a className="brand-lockup" href="#top" aria-label="ZedHellKing home">
          <span className="brand-mark"><Orbit size={18} strokeWidth={1.8} /></span>
          <span>ZEDHELLKING</span>
        </a>
        <div className="topbar-right">
          <span className="live-status"><span className="status-dot" /> SIGNAL ONLINE</span>
          <a className="github-link" href="https://github.com/ZedHellKing" target="_blank" rel="noreferrer">
            <Github size={16} />
            <span>GITHUB</span>
            <ArrowUpRight size={14} />
          </a>
        </div>
      </nav>

      <section className="hero" id="top">
        <div className="hero-kicker"><Activity size={14} /> PERSONAL DIGITAL SIGNATURE / 001</div>
        <h1>Keep moving<br /><span>through the signal.</span></h1>
        <p className="hero-copy">
          A GitHub identity with a pulse — built around a neon entity that hunts,
          grows, and never takes the same path twice.
        </p>
      </section>

      <section className="preview-section" aria-labelledby="preview-heading">
        <div className="section-heading">
          <div>
            <p className="section-label">LIVE TRANSMISSION</p>
            <h2 id="preview-heading">The loop is the signature.</h2>
          </div>
          <span className="frame-label">GIF / 10.0 SEC / LOOP 00</span>
        </div>

        <div className="animation-frame">
          <div className="frame-corner corner-tl" />
          <div className="frame-corner corner-tr" />
          <div className="frame-corner corner-bl" />
          <div className="frame-corner corner-br" />
          <img
            src={wormGif}
            alt="Animated neon worm hunting energy orbs under the ZedHellKing wordmark"
          />
          <div className="frame-scanline" />
        </div>

        <div className="telemetry-grid" aria-label="Animation telemetry">
          {telemetry.map((item) => (
            <div className={`telemetry-item telemetry-${item.tone}`} key={item.label}>
              <span>{item.label}</span>
              <strong>{item.value}</strong>
            </div>
          ))}
        </div>
      </section>

      <section className="capability-section" aria-labelledby="capability-heading">
        <div className="section-heading compact-heading">
          <div>
            <p className="section-label">BEHAVIORAL PROFILE</p>
            <h2 id="capability-heading">Built to feel alive.</h2>
          </div>
          <p className="section-aside">No static welcome banner.<br />Just motion, signal, and intent.</p>
        </div>

        <div className="capability-grid">
          {capabilities.map((capability) => {
            const Icon = capability.icon;
            return (
              <article className={`capability-card card-${capability.tone}`} key={capability.eyebrow}>
                <div className="capability-icon"><Icon size={20} strokeWidth={1.6} /></div>
                <p className="card-eyebrow">{capability.eyebrow}</p>
                <h3>{capability.title}</h3>
                <p>{capability.description}</p>
                <div className="card-line" />
              </article>
            );
          })}
        </div>
      </section>

      <footer className="footer">
        <span><span className="footer-pulse" /> ZEDHELLKING / SIGNAL ONLINE</span>
        <span>DESIGNED FOR THE OPEN WEB</span>
      </footer>
    </main>
  );
}

export default App;
