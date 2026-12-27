export default function Desktop({onLauncher}: {onLauncher:()=>void}) {
  return <div className="hero-container">
    <div className="hero-bg"/>
    <div className="hero-center"><h1 className="hero-title">Desktop tools</h1>
      <p className="hero-sub">Open a file or application window.</p>
      <button className="hero-btn" aria-haspopup="dialog" onClick={onLauncher}>workspace</button>
    </div>
  </div>;
}
