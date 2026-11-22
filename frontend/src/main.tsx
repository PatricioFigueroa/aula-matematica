import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';
import bundledCatalog from '../../data/catalog.json';
type Block = {
    type: 'text';
    text: string;
} | {
    type: 'table';
    caption: string;
    headers: string[];
    rows: string[][];
};
type Activity = {
    id: string;
    title: string;
    lesson: number;
    oa: string;
    representation: string;
    alignment: string;
    blocks: Block[];
    url: string;
    author: string;
    license: string;
    modified: boolean;
};
type Result = {
    status: 'found' | 'clarify' | 'no_evidence' | 'degraded';
    message: string;
    activity_id: string | null;
    evidence: string | null;
    candidate_ids: string[];
};
const examples = ['Busco dos tablas para distinguir una relación proporcional', 'Quiero una actividad con ecuaciones para trabajar proporcionalidad directa', 'Quiero distinguir con tablas una relación proporcional de otra que no lo es'];
function App() {
    const [query, setQuery] = useState('');
    const [representation, setRepresentation] = useState('');
    const [activities, setActivities] = useState<Activity[]>([]);
    const [catalogOpen, setCatalogOpen] = useState(false);
    const [catalogError, setCatalogError] = useState(false);
    const [result, setResult] = useState<Result | null>(null);
    const [selected, setSelected] = useState<Activity | null>(null);
    const [busy, setBusy] = useState(false);
    useEffect(() => { fetch('/actividades').then(r => { if (!r.ok)
        throw Error(); return r.json(); }).then(data => setActivities(data.activities)).catch(() => { setActivities(bundledCatalog.activities as Activity[]); setCatalogError(true); }); }, []);
    async function search(e: React.FormEvent) {
        e.preventDefault();
        if (!query.trim())
            return;
        setBusy(true);
        setSelected(null);
        setResult(null);
        try {
            const response = await fetch('/buscar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query: query.trim(), ...(representation && { representation }) }) });
            if (!response.ok)
                throw Error();
            const found: Result = await response.json();
            setResult(found);
            if (found.status === 'found' && found.activity_id) {
                const activityResponse = await fetch(`/actividades/${encodeURIComponent(found.activity_id)}`);
                if (!activityResponse.ok)
                    throw Error();
                setSelected(await activityResponse.json());
            }
        }
        catch {
            setResult({ status: 'degraded', message: 'No fue posible conectar con el servicio de búsqueda. Puedes revisar el catálogo disponible.', activity_id: null, evidence: null, candidate_ids: [] });
        }
        finally {
            setBusy(false);
        }
    }
    function choose(activity: Activity) { setSelected(activity); setResult(null); setCatalogOpen(false); setTimeout(() => document.getElementById('resultado')?.scrollIntoView({ behavior: 'smooth' }), 0); }
    return <>
    <header className="topbar">
        <a className="brand" href="#inicio">
        <span className="brand-mark">A<span>·</span>M</span>
        <span>Aula<br />Matemática</span>
        </a>
        <span className="top-note">Recursos para enseñar <b> / </b> 7° básico</span>
        <button className="catalog-link" onClick={() => setCatalogOpen(!catalogOpen)} aria-expanded={catalogOpen} aria-controls="catalogo">{catalogOpen ? 'Cerrar catálogo' : 'Explorar catálogo'} <span aria-hidden="true">↗</span>
        </button>
        </header>
    <main id="inicio">
      <section className="hero">
        <div className="hero-copy">
        <div className="eyebrow">
        <span className="dot"/> UNIDAD DE PROPORCIONALIDAD</div>
        <h1>Una buena actividad<br />
        <em>cambia la clase.</em>
        </h1>
        <p className="intro">Encuentra actividades de matemática para 7° básico, con su fuente y el contexto que necesitas para elegir.</p>
        <a className="text-link" href="#buscar">Empezar a buscar <span aria-hidden="true">↓</span>
        </a>
        </div>
        <div className="hero-sheet" aria-label="«Vueltas a la pista» · Illustrative Mathematics de una tabla de proporcionalidad">
        <div className="sheet-top">
        <span>CUADERNO DE AULA</span>
        <span>FIG. 01</span>
        </div>
        <p className="sheet-kicker">UNA ACTIVIDAD EN TABLAS</p>
        <h2>Vueltas y distancia</h2>
        <p>¿Corrió Han a un ritmo constante?</p>
        <table>
        <thead>
        <tr>
        <th>Vueltas</th>
        <th>2</th>
        <th>4</th>
        <th>6</th>
        <th>8</th>
        </tr>
        </thead>
        <tbody>
        <tr>
        <th>Tiempo (min)</th>
        <td>4</td>
        <td>9</td>
        <td>15</td>
        <td>23</td>
        </tr>
        </tbody>
        </table>
        <div className="sheet-bottom">
        <span>OBSERVAR · RELACIONAR · EXPLICAR</span>
        <span>✳</span>
        </div>
        <div className="sheet-caption">«Vueltas a la pista» · Illustrative Mathematics</div>
        </div>
        </section>
      <section className="search-section" id="buscar">
        <div className="section-heading">
        <div>
        <div className="eyebrow">
        <span className="dot"/> BUSCADOR DE ACTIVIDADES</div>
        <h2>¿Qué necesitas<br />
        <em>para tu clase?</em>
        </h2>
        </div>
        <p>Describe el tema o la forma en que te gustaría trabajarlo. Buscaremos entre las actividades del catálogo.</p>
        </div>
        <form onSubmit={search} className="search-form">
        <label htmlFor="query">Describe tu búsqueda</label>
        <div className="input-row">
        <input id="query" value={query} onChange={e => setQuery(e.target.value)} placeholder="Por ejemplo: proporcionalidad con tablas" required/>
        <button className="primary" disabled={busy}>{busy ? 'Buscando…' : 'Buscar actividad'} <span aria-hidden="true">↗</span>
        </button>
        </div>
        <div className="form-bottom">
        <label htmlFor="representation">Formato <span>(opcional)</span>
        </label>
        <select id="representation" value={representation} onChange={e => setRepresentation(e.target.value)}>
        <option value="">Cualquier formato</option>
        <option value="tablas">Tablas</option>
        <option value="graficos">Gráficos</option>
        <option value="ecuaciones">Ecuaciones</option>
        <option value="otra">Otro</option>
        </select>
        </div>
        </form>
        <div className="examples">
        <span>PRUEBA CON</span>{examples.map(x => <button key={x} onClick={() => { setQuery(x); document.getElementById('query')?.focus(); }}>{x} <span aria-hidden="true">↗</span>
        </button>)}</div>
        </section>
      {catalogOpen && <section id="catalogo" className="catalog">
        <div className="catalog-head">
        <div>
        <div className="eyebrow">
        <span className="dot"/> RECURSOS DISPONIBLES</div>
        <h2>Explora el catálogo<span>.</span>
        </h2>
        </div>
        <p>Selecciona una actividad para ver su ficha.</p>
        </div>{catalogError && <p role="status">Se muestra la copia local del catálogo; el servidor no está disponible.</p>}{activities.length ? <div className="catalog-grid">{activities.map(a => <button key={a.id} className="catalog-card" onClick={() => choose(a)}>
        <span>LECCIÓN {String(a.lesson).padStart(2, '0')} <i>↗</i>
        </span>
        <strong>{a.title}</strong>
        <small>{a.oa} · {a.representation}</small>
        </button>)}</div> : <p>Cargando catálogo…</p>}</section>}
      {(result || selected) && <section id="resultado" className="result" aria-live="polite">
        <div className="result-label">
        <span className="dot"/> {selected ? 'ACTIVIDAD SELECCIONADA' : 'RESULTADO DE LA BÚSQUEDA'}</div>{result && !selected && <div className="feedback">
        <h2>{result.status === 'clarify' ? 'Afinemos la búsqueda.' : result.status === 'no_evidence' ? 'No encontramos suficiente evidencia.' : 'La búsqueda no está disponible.'}</h2>
        <p>{result.message}</p>
        <button className="outline" onClick={() => setCatalogOpen(true)}>Explorar el catálogo ↗</button>
        </div>}{selected && <article className="activity">
        <div className="activity-head">
        <div>
        <div className="activity-meta">7° BÁSICO <span> / </span> LECCIÓN {String(selected.lesson).padStart(2, '0')} <span> / </span> {selected.oa}</div>
        <h2>{selected.title}<span>.</span>
        </h2>
        <p>{selected.alignment}</p>
        </div>
        <button className="outline print-button" onClick={() => window.print()}>Imprimir ficha <span aria-hidden="true">↗</span>
        </button>
        </div>{result?.evidence && <div className="evidence">
        <strong>POR QUÉ PUEDE SERVIRTE</strong>
        <p>{result.evidence}</p>
        </div>}<div className="activity-body">
        <div className="activity-side">
        <span>LA ACTIVIDAD</span>
        <p>Lee, observa y desarrolla.</p>
        </div>
        <div className="blocks">{selected.blocks.map((b, i) => b.type === 'text' ? <p key={i}>{b.text}</p> : <figure key={i}>
        <figcaption>{b.caption}</figcaption>
        <div className="table-scroll">
        <table>
        <thead>
        <tr>{b.headers.map((h, j) => <th key={j}>{h}</th>)}</tr>
        </thead>
        <tbody>{b.rows.map((row, j) => <tr key={j}>{row.map((cell, k) => <td key={k}>{cell}</td>)}</tr>)}</tbody>
        </table>
        </div>
        </figure>)}</div>
        </div>
        <div className="workspace">
        <span>ESPACIO PARA DESARROLLAR</span>
        <div />
        </div>
        <div className="attribution">
        <strong>FUENTE Y ATRIBUCIÓN</strong>
        <p>{selected.author} · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noreferrer">{selected.license}</a><span className="print-url">{selected.license}: https://creativecommons.org/licenses/by/4.0/</span> · {selected.modified ? 'Adaptada' : 'Sin modificaciones'}<br />
        <a href={selected.url} target="_blank" rel="noreferrer">Ver recurso original ↗</a>
        <span className="print-url">{selected.url}</span>
        </p>
        </div>
        </article>}</section>}
    </main>
        <footer>
        <div>
        <span className="brand-mark">A<span>·</span>M</span>
        <p>Aula Matemática</p>
        </div>
        <p>Material para pensar, conversar y aprender.</p>
        <span>7° BÁSICO / PROPORCIONALIDAD</span>
        </footer>
  </>;
}
createRoot(document.getElementById('root')!).render(<App />);
