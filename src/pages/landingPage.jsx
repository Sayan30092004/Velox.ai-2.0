import { Link } from 'react-router-dom';
import logo from '../assets/logo.png';

const features = [
  { icon: '✦', title: 'Understand faster', text: 'Turn long lectures and dense documents into clear, structured learning notes.' },
  { icon: '⌘', title: 'Learn from any source', text: 'Bring together PDFs, documents, video links and your own text in one workspace.' },
  { icon: '◈', title: 'Make knowledge stick', text: 'Build a foundation for active recall with summaries, questions and revision tools.' },
];

export default function LandingPage() {
  return (
    <div className="landing-shell">
      <nav className="marketing-nav page-width">
        <Link className="brand-lockup" to="/" aria-label="Velox AI home">
          <img src={logo} alt="" /> <span>velox<span className="brand-dot">.</span>ai</span>
        </Link>
        <div className="nav-links"><a href="#features">Features</a><a href="#workflow">How it works</a></div>
        <Link className="nav-cta" to="/auth">Open workspace <span>↗</span></Link>
      </nav>

      <main>
        <section className="hero-section page-width">
          <div className="hero-copy">
            <div className="eyebrow"><span className="eyebrow-pulse" /> YOUR KNOWLEDGE, IN MOTION</div>
            <h1>Make learning<br /><span className="gradient-text">move faster.</span></h1>
            <p className="hero-description">Meet your AI-powered learning space. Turn videos, documents and ideas into knowledge you can actually use.</p>
            <div className="hero-actions"><Link className="primary-button" to="/auth">Explore your workspace <span>↗</span></Link><a className="text-button" href="#features">Discover Velox <span>↓</span></a></div>
            <div className="hero-proof"><div className="proof-avatars"><span>V</span><span>AI</span><span>✦</span></div><p><strong>One space for every source.</strong><br />A smarter way to study, research and revise.</p></div>
          </div>
          <div className="hero-visual" aria-label="Velox AI learning workspace preview">
            <div className="orb orb-one" /><div className="orb orb-two" />
            <div className="preview-window">
              <div className="preview-top"><div className="window-dots"><i /><i /><i /></div><span>YOUR LEARNING SPACE</span><span className="preview-status">● READY</span></div>
              <div className="preview-body">
                <div className="preview-sidebar"><div className="mini-brand">v.</div><b className="mini-active">▦</b><b>▤</b><b>✧</b><b>◫</b></div>
                <div className="preview-content"><div className="preview-greeting">MONDAY, YOUR WAY</div><h3>Good ideas start<br />with <em>curiosity.</em></h3><div className="preview-search">⌕ &nbsp; What would you like to learn today?</div><div className="preview-cards"><div><span>▧</span><b>Documents</b><small>Turn pages into clarity</small></div><div><span>▶</span><b>Video lessons</b><small>Capture the key ideas</small></div></div><div className="preview-note"><span>✦ &nbsp; VELOX INSIGHT</span><p>Small steps, connected ideas, meaningful progress.</p></div></div>
              </div>
            </div>
            <div className="floating-chip chip-top"><span>✦</span> AI-powered notes</div><div className="floating-chip chip-bottom"><span>↗</span> From content to clarity</div>
          </div>
        </section>

        <section className="feature-section page-width" id="features">
          <div className="section-heading"><div className="eyebrow">LESS SCROLLING. MORE UNDERSTANDING.</div><h2>Everything you need to<br /><span className="light-gradient">learn with intention.</span></h2></div>
          <div className="feature-grid">{features.map((feature) => <article className="feature-card" key={feature.title}><div className="feature-icon">{feature.icon}</div><h3>{feature.title}</h3><p>{feature.text}</p><span className="feature-arrow">↗</span></article>)}</div>
        </section>

        <section className="workflow-section page-width" id="workflow"><div><div className="eyebrow">A SIMPLE FLOW</div><h2>From input to<br /><span className="gradient-text">insight.</span></h2></div><div className="workflow-steps"><div><span>01</span><p><b>Bring your material</b><small>Start with a document, a video or a thought.</small></p></div><div><span>02</span><p><b>Let Velox organize it</b><small>Transform raw information into a clear starting point.</small></p></div><div><span>03</span><p><b>Keep moving forward</b><small>Review, explore and build on what you learn.</small></p></div></div></section>
      </main>
      <footer className="marketing-footer page-width"><Link className="brand-lockup" to="/"><img src={logo} alt="" /><span>velox<span className="brand-dot">.</span>ai</span></Link><span>Make learning move faster.</span><span>© {new Date().getFullYear()} Velox.ai</span></footer>
    </div>
  );
}
