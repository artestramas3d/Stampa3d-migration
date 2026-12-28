import { useState, useEffect } from 'react';
import { Link, useParams, useNavigate } from 'react-router-dom';
import { getPublicNewsDetail, markNewsRead, getRelatedNews } from '../lib/api';
import { ShareButtons } from '../components/ShareButtons';
import { NewsCard } from './NewsListPage';
import { Newspaper, ArrowLeft, Calendar, Eye, Home, Share2 } from 'lucide-react';
import { SeoHead } from '../components/SeoHead';
import { NEWS_PROSE } from '../components/NewsContentEditor';
import { toast } from 'sonner';

export default function NewsDetailPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const [n, setN] = useState(null);
  const [related, setRelated] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    setLoading(true);
    getPublicNewsDetail(slug).then(d => {
      if (d.slug && d.slug !== slug) navigate(`/news/${d.slug}`, { replace: true });
      setN(d);
      window.scrollTo(0, 0);
      getRelatedNews(d.slug).then(setRelated).catch(() => setRelated([]));
      if (document.cookie.includes('has_session=')) markNewsRead(d.id).then(() => window.dispatchEvent(new Event('news-read'))).catch(() => {});
    }).catch(() => setNotFound(true)).finally(() => setLoading(false));
  }, [slug, navigate]);

  if (loading) return <div className="min-h-screen flex items-center justify-center bg-[#fafafa]"><p className="text-gray-400">Caricamento...</p></div>;
  if (notFound || !n) return (
    <div className="min-h-screen flex items-center justify-center bg-[#fafafa] p-6 text-center">
      <div>
        <Newspaper className="w-14 h-14 text-gray-300 mx-auto mb-3" />
        <p className="text-gray-500 mb-4">Notizia non trovata</p>
        <Link to="/news" className="text-orange-500 font-semibold">← Torna alle notizie</Link>
      </div>
    </div>
  );

  const share = async () => {
    const url = n.seo?.canonical || window.location.href;
    if (navigator.share) {
      try { await navigator.share({ title: n.title, text: n.excerpt, url }); } catch { /* user cancelled */ }
    } else {
      await navigator.clipboard.writeText(url);
      toast.success('Link copiato');
    }
  };

  const seo = n.seo || {};

  return (
    <div className="min-h-screen bg-[#fafafa]" data-testid="news-detail-page">
      <SeoHead
        title={seo.full_title || n.title}
        socialTitle={seo.title}
        description={seo.description || n.excerpt || n.title}
        image={seo.image || ''}
        imageAlt={seo.image_alt}
        url={seo.canonical}
        type="article"
        article={seo}
        jsonLd={seo.json_ld}
      />

      {n.cover_image && (
        <div className="relative h-64 sm:h-96 overflow-hidden">
          <img src={n.cover_image} alt={n.cover_image_alt || n.title} title={n.cover_image_title || n.title} loading="eager" fetchPriority="high" className="w-full h-full object-cover" data-testid="news-cover-img" />
          <div className="absolute inset-0 bg-gradient-to-t from-black/70 to-transparent" />
          {n.cover_image_caption && <p className="absolute right-4 top-4 max-w-md text-right text-xs italic text-white/90 drop-shadow" data-testid="news-cover-caption">{n.cover_image_caption}</p>}
        </div>
      )}

      <article className="max-w-3xl mx-auto px-4 py-8 -mt-16 relative">
        <div className="bg-white rounded-2xl shadow-lg p-6 sm:p-10">
          <div className="text-xs text-gray-500 mb-3 flex items-center gap-2">
            <Link to="/" className="inline-flex items-center gap-1 hover:text-orange-500"><Home className="w-3 h-3" />Home</Link>
            <span>/</span>
            <Link to="/news" className="hover:text-orange-500">Notizie</Link>
            <span>/</span>
            <span className="text-gray-700 font-medium">{n.category}</span>
          </div>

          <h1 className="text-3xl sm:text-4xl font-bold text-gray-900 leading-tight">{n.title}</h1>

          <div className="flex flex-wrap items-center gap-3 mt-3 mb-6 text-xs text-gray-500 pb-4 border-b border-gray-100">
            <span className="inline-flex items-center gap-1"><Calendar className="w-3 h-3" />{(n.created_at || '').slice(0, 10)}</span>
            <span className="inline-flex items-center gap-1"><Eye className="w-3 h-3" />{n.views} letture</span>
            <span>di {n.author_name || 'Artes&Tramas'}</span>
            <button onClick={share} className="ml-auto inline-flex items-center gap-1 text-orange-500 font-semibold hover:text-orange-600" data-testid="news-share">
              <Share2 className="w-3.5 h-3.5" />Condividi
            </button>
          </div>

          <div
            className={NEWS_PROSE}
            dangerouslySetInnerHTML={{ __html: n.content_html || '<p class="text-gray-400 italic">Contenuto non ancora disponibile.</p>' }}
          />

          <ShareButtons url={n.seo?.canonical || window.location.href} title={n.title} />

          <div className="mt-8 pt-6 border-t border-gray-100">
            <Link to="/news" className="inline-flex items-center gap-1.5 text-orange-500 font-semibold hover:text-orange-600" data-testid="news-back"><ArrowLeft className="w-4 h-4" />Torna alle notizie</Link>
          </div>
        </div>
        {related.length > 0 && (
          <section className="mt-10" data-testid="news-related">
            <h2 className="text-xl font-bold text-gray-900 mb-4">Potrebbe interessarti anche</h2>
            <div className="grid sm:grid-cols-3 gap-4">
              {related.map(r => <NewsCard key={r.id} n={r} />)}
            </div>
          </section>
        )}
      </article>
    </div>
  );
}
