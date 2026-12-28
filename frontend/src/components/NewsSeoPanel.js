import { useEffect, useState } from 'react';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Textarea } from './ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './ui/select';
import { Search, CheckCircle2, Circle, RefreshCw } from 'lucide-react';
import { getSiteSettings } from '../lib/api';

export const slugify = (t) => (t || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  .replace(/[^\w\s-]/g, '').trim().replace(/[\s_-]+/g, '-').replace(/^-+|-+$/g, '');

const plain = (h) => (h || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

function Counter({ value, max, testId }) {
  const n = value.length;
  const color = n === 0 ? 'text-muted-foreground' : n > max ? 'text-red-500' : n < max * 0.5 ? 'text-amber-500' : 'text-emerald-500';
  return <span className={`text-[10px] font-mono ${color}`} data-testid={testId}>{n}/{max}</span>;
}

function GooglePreview({ url, title, desc }) {
  return (
    <div className="rounded-lg border border-border bg-white p-4 font-[arial,sans-serif]" data-testid="seo-google-preview">
      <div className="text-[12px] text-[#202124] truncate">{url}</div>
      <div className="text-[18px] leading-6 text-[#1a0dab] truncate">{title}</div>
      <div className="text-[13px] leading-5 text-[#4d5156] line-clamp-2">{desc}</div>
    </div>
  );
}

function KeywordChecks({ kw, checks }) {
  if (!kw) return null;
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px]" data-testid="seo-keyword-checks">
      {checks.map(([label, ok]) => (
        <span key={label} className={`inline-flex items-center gap-1 ${ok ? 'text-emerald-600' : 'text-muted-foreground'}`}>
          {ok ? <CheckCircle2 className="w-3 h-3" /> : <Circle className="w-3 h-3" />}{label}
        </span>
      ))}
    </div>
  );
}

export function NewsSeoPanel({ form, setForm, onSlugTouched }) {
  const [domain, setDomain] = useState('https://calcolatore.artestramas3d.it');
  useEffect(() => { getSiteSettings().then(s => s?.calc_domain && setDomain(s.calc_domain.replace(/\/$/, ''))).catch(() => {}); }, []);
  const set = (k) => (e) => setForm(f => ({ ...f, [k]: e.target.value }));

  const title = form.meta_title || form.title || '';
  const desc = form.meta_description || form.excerpt || plain(form.content_html).slice(0, 160);
  const slug = form.slug || slugify(form.title);
  const url = form.canonical_url || `${domain}/news/${slug}`;
  const kw = (form.focus_keyword || '').toLowerCase().trim();
  const has = (t) => !!kw && (t || '').toLowerCase().includes(kw);
  const checks = [
    ['Nel titolo SEO', has(title)], ['Nella descrizione', has(desc)], ['Nello slug', has(slug.replace(/-/g, ' ')) || has(slug)],
    ['Nel testo', has(plain(form.content_html))], ['Nel testo ALT', has(form.cover_image_alt)],
  ];

  return (
    <div className="space-y-3 rounded-lg border border-border/60 p-4 bg-muted/20" data-testid="news-seo-panel">
      <div className="flex items-center gap-2 text-sm font-semibold"><Search className="w-4 h-4" />Impostazioni SEO</div>
      <p className="text-[11px] text-muted-foreground">I campi vuoti usano automaticamente titolo, riassunto e immagine della notizia.</p>
      <div className="grid sm:grid-cols-2 gap-3">
        <div className="space-y-1">
          <div className="flex justify-between"><Label className="text-xs">Meta title</Label><Counter value={title} max={60} testId="seo-title-counter" /></div>
          <Input value={form.meta_title} onChange={set('meta_title')} placeholder={form.title || 'Titolo per Google'} data-testid="seo-meta-title" />
        </div>
        <div className="space-y-1">
          <Label className="text-xs">Parola chiave principale</Label>
          <Input value={form.focus_keyword} onChange={set('focus_keyword')} placeholder="es. calcolo costi stampa 3D" data-testid="seo-focus-keyword" />
        </div>
        <div className="sm:col-span-2 space-y-1">
          <div className="flex justify-between"><Label className="text-xs">Meta description</Label><Counter value={desc} max={160} testId="seo-desc-counter" /></div>
          <Textarea value={form.meta_description} onChange={set('meta_description')} rows={2} placeholder={form.excerpt || 'Descrizione mostrata nei risultati di ricerca'} data-testid="seo-meta-description" />
        </div>
        <div className="space-y-1">
          <Label className="text-xs">Slug URL</Label>
          <div className="flex gap-1">
            <Input value={form.slug} onChange={e => { onSlugTouched(); setForm(f => ({ ...f, slug: slugify(e.target.value) || e.target.value.toLowerCase() })); }}
              placeholder={slugify(form.title)} className="font-mono text-xs" data-testid="seo-slug" />
            <button type="button" title="Rigenera dal titolo" onClick={() => setForm(f => ({ ...f, slug: slugify(f.title) }))}
              className="px-2 rounded-md border border-input hover:bg-muted transition-colors" data-testid="seo-slug-regenerate"><RefreshCw className="w-3.5 h-3.5" /></button>
          </div>
          {form.id && form.is_published && form.slug && form._origSlug && form.slug !== form._origSlug && (
            <p className="text-[10px] text-amber-600" data-testid="seo-slug-warning">Il vecchio indirizzo /news/{form._origSlug} farà un redirect 301 al nuovo.</p>
          )}
        </div>
        <div className="space-y-1">
          <Label className="text-xs">Tipo di contenuto (dati strutturati)</Label>
          <Select value={form.schema_type || 'auto'} onValueChange={v => setForm(f => ({ ...f, schema_type: v }))}>
            <SelectTrigger data-testid="seo-schema-type"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="auto">Automatico (Guide = Articolo, altre = Notizia)</SelectItem>
              <SelectItem value="NewsArticle">Notizia (NewsArticle)</SelectItem>
              <SelectItem value="Article">Articolo / guida (Article)</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="sm:col-span-2 space-y-1">
          <Label className="text-xs">URL canonico</Label>
          <Input value={form.canonical_url} onChange={set('canonical_url')} placeholder={`${domain}/news/${slug}`} className="font-mono text-xs" data-testid="seo-canonical" />
        </div>
      </div>
      <KeywordChecks kw={kw} checks={checks} />
      <div className="space-y-1">
        <Label className="text-xs">Anteprima indicativa su Google</Label>
        <GooglePreview url={url.replace(/^https?:\/\//, '').replace(/\//g, ' › ')} title={title || 'Titolo della notizia'} desc={desc || 'La descrizione apparirà qui.'} />
      </div>
    </div>
  );
}
