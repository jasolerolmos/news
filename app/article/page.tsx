'use client';

import { Suspense, useCallback, useEffect, useState } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import Link from 'next/link';

interface Article {
  title: string;
  body: string;
  url: string;
  cached?: boolean;
  cachedAt?: string;
  hitCount?: number;
}

function extractKeywords(title: string): string {
  const stop = new Set(['el','la','los','las','un','una','unos','unas','que','pero','ante','bajo','con','contra','desde','durante','entre','hasta','para','por','según','sobre','tras','del','sus','son','esta','este','estos','estas']);
  return title.toLowerCase().replace(/[.,:;¡!¿?"'()[\]{}]/g, '').split(/\s+/).filter(word => word.length > 3 && !stop.has(word)).sort((a, b) => b.length - a.length).slice(0, 2).join(' ');
}

function ArticleContent() {
  const params = useSearchParams();
  const router = useRouter();
  const url = params.get('url');
  const [article, setArticle] = useState<Article | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  let elpaisUrl: string | null = null;
  try { const parsed = new URL(url || ''); if (parsed.protocol === 'https:' && ['elpais.com', 'www.elpais.com'].includes(parsed.hostname) && !parsed.port && !parsed.username && !parsed.password) elpaisUrl = parsed.toString(); } catch { /* invalid links are not rendered */ }

  const fetchArticle = useCallback(async (forceRefresh = false, signal?: AbortSignal) => {
    setArticle(null); setError(''); setLoading(true);
    if (!url) { setError('Falta la dirección de la noticia.'); setLoading(false); return; }
    try {
      const endpoint = `/api/article?url=${encodeURIComponent(url)}${forceRefresh ? '&refresh=1' : ''}`;
      const response = await fetch(endpoint, { signal });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'No se pudo cargar el artículo.');
      if (!signal?.aborted) setArticle(data);
    } catch (err) {
      if (!signal?.aborted) setError(err instanceof Error ? err.message : 'No se pudo cargar el artículo.');
    } finally { if (!signal?.aborted) setLoading(false); }
  }, [url]);

  useEffect(() => {
    const controller = new AbortController();
    void fetchArticle(false, controller.signal);
    return () => controller.abort();
  }, [fetchArticle]);

  return <main className="news-shell" style={{ maxWidth: '860px' }}>
    <Link className="news-item-action" href="/">← Volver a la portada</Link>
    {loading ? <p className="news-loading" role="status">Cargando artículo…</p> : error || !article ? <div className="news-alert" role="alert">{error || 'No se pudo cargar el artículo.'}{elpaisUrl && <p><a href={elpaisUrl} target="_blank" rel="noopener noreferrer">Abrir la fuente original ↗</a></p>}</div> : <article style={{ marginTop: '2rem', borderTop: '1px solid var(--ink)', paddingTop: '2rem' }}>
      <p className="news-eyebrow">
        {article.cached
          ? `Lectura · Base de datos local${article.hitCount && article.hitCount > 1 ? ` (lectura #${article.hitCount})` : ''}`
          : 'Lectura · Fuente externa (guardado en base de datos)'}
      </p>
      <h1 style={{ fontSize: 'clamp(2.2rem, 5vw, 3.5rem)', lineHeight: 1.15 }}>{article.title || 'Artículo sin título'}</h1>
      <p style={{ color: 'var(--muted)', margin: '1rem 0 1.75rem' }}>
        {article.cached
          ? 'Artículo recuperado de la base de datos local sin realizar peticiones al medio original.'
          : 'El texto disponible puede estar incompleto. Consulta siempre la publicación original.'}
      </p>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '.7rem', marginBottom: '2rem' }}>
        <a className="news-button" href={article.url} target="_blank" rel="noopener noreferrer" style={{ textDecoration: 'none' }}>Abrir fuente original ↗</a>
        <button type="button" className="news-button secondary" onClick={() => router.push(`/?search=${encodeURIComponent(extractKeywords(article.title))}`)}>Buscar noticias relacionadas</button>
        {article.cached && <button type="button" className="news-button secondary" onClick={() => void fetchArticle(true)}>Recargar desde la web</button>}
      </div>
      {article.body ? <div style={{ borderTop: '1px solid var(--line)', paddingTop: '2rem', whiteSpace: 'pre-wrap', fontFamily: 'Georgia, serif', fontSize: '1.12rem', lineHeight: 1.85, overflowWrap: 'anywhere' }}>{article.body}</div> : <p className="news-alert">No se ha encontrado texto legible. Puedes consultar la fuente original.</p>}
    </article>}
  </main>;
}

export default function ArticlePage() {
  return <Suspense fallback={<main className="news-shell"><p className="news-loading">Cargando artículo…</p></main>}><ArticleContent /></Suspense>;
}
