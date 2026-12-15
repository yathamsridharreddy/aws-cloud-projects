export default function DashboardHero({ icon: Icon, eyebrow, title, subtitle, aside }) {
  return (
    <section className="dash-hero">
      <div className="dash-hero-main">
        <div className="dash-hero-icon"><Icon size={26} aria-hidden="true" /></div>
        <div>
          <span className="eyebrow eyebrow-light">{eyebrow}</span>
          <h1>{title}</h1>
          {subtitle && <p>{subtitle}</p>}
        </div>
      </div>
      {aside && <div className="dash-hero-aside">{aside}</div>}
    </section>
  );
}
