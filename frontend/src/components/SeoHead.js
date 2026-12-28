import { useEffect } from 'react';
import { Helmet } from 'react-helmet-async';

/**
 * Componente SEO/Open Graph riusabile.
 *
 * Props:
 *  - title: string (required) - Titolo pagina (mostrato nel tab + Google)
 *  - description: string - Meta description (<=160 char consigliato)
 *  - image: string - URL immagine per Open Graph (idealmente 1200x630)
 *  - url: string - URL canonico (default: window.location.href)
 *  - type: 'website'|'article'|'product' (default 'website')
 *  - jsonLd: object - schema.org JSON-LD (opzionale)
 *  - noindex: bool - se true aggiunge robots noindex
 */
export function SeoHead({
  title,
  description = '',
  image = '',
  url = '',
  type = 'website',
  siteName = 'Artes&Tramas 3D',
  jsonLd = null,
  noindex = false,
  imageAlt = '',
  socialTitle = '',
  article = null,
}) {
  // Canonical: rimuove query string per evitare duplicati indicizzati da Google
  let canonical = url;
  if (!canonical && typeof window !== 'undefined') {
    canonical = window.location.origin + window.location.pathname;
  }
  const cleanDesc = (description || '').slice(0, 300);
  // I tag statici/prerender (data-rh) vengono sostituiti da quelli della pagina
  useEffect(() => { document.querySelectorAll('head [data-rh="true"]').forEach(el => el.remove()); }, []);

  return (
    <Helmet prioritizeSeoTags>
      <title>{title}</title>
      {cleanDesc && <meta name="description" content={cleanDesc} />}
      <link rel="canonical" href={canonical} />
      {noindex && <meta name="robots" content="noindex, nofollow" />}
      {!noindex && <meta name="robots" content="index, follow" />}

      {/* Open Graph */}
      <meta property="og:type" content={type} />
      <meta property="og:title" content={socialTitle || title} />
      {cleanDesc && <meta property="og:description" content={cleanDesc} />}
      {image && <meta property="og:image" content={image} />}
      {image && imageAlt && <meta property="og:image:alt" content={imageAlt} />}
      {article?.published_time && <meta property="article:published_time" content={article.published_time} />}
      {article?.modified_time && <meta property="article:modified_time" content={article.modified_time} />}
      {article?.author && <meta property="article:author" content={article.author} />}
      {article?.section && <meta property="article:section" content={article.section} />}
      {canonical && <meta property="og:url" content={canonical} />}
      <meta property="og:site_name" content={siteName} />
      <meta property="og:locale" content="it_IT" />

      {/* Twitter Card */}
      <meta name="twitter:card" content={image ? 'summary_large_image' : 'summary'} />
      <meta name="twitter:title" content={socialTitle || title} />
      {cleanDesc && <meta name="twitter:description" content={cleanDesc} />}
      {image && <meta name="twitter:image" content={image} />}
      {image && imageAlt && <meta name="twitter:image:alt" content={imageAlt} />}

      {/* JSON-LD structured data (Product/Organization) */}
      {jsonLd && (
        <script type="application/ld+json">
          {JSON.stringify(jsonLd)}
        </script>
      )}
    </Helmet>
  );
}
