import { useState } from 'react';
import { Textarea } from './ui/textarea';
import { RichTextEditor } from './RichTextEditor';
import { Code2, Eye, PenLine } from 'lucide-react';

export const NEWS_PROSE = 'news-content prose prose-sm sm:prose-base max-w-none prose-headings:font-heading prose-a:text-orange-500 [&_*:not([style*=color])]:!text-gray-800 [&_h1]:!text-gray-900 [&_h2]:!text-gray-900 [&_h3]:!text-gray-900 [&_strong]:!text-gray-900 [&_a]:!text-orange-500 [&_blockquote]:!text-gray-600 [&_blockquote]:border-orange-300 [&_ul]:!list-disc [&_ol]:!list-decimal [&_ul]:pl-6 [&_ol]:pl-6';

const RICH_ONLY = /<(table|h1|h4|h5|h6|div|span|iframe|video|figure|u)\b|style=/i;
const MODES = [
  { id: 'visual', label: 'Visuale', icon: PenLine },
  { id: 'html', label: 'Codice HTML', icon: Code2 },
  { id: 'preview', label: 'Anteprima', icon: Eye },
];

export function NewsContentEditor({ value, onChange }) {
  const [mode, setMode] = useState(RICH_ONLY.test(value || '') ? 'html' : 'visual');
  const risky = mode === 'html' && RICH_ONLY.test(value || '');

  return (
    <div className="space-y-2" data-testid="news-content-editor">
      <div className="flex gap-1 p-1 rounded-md bg-muted/40 w-fit">
        {MODES.map(m => (
          <button key={m.id} type="button" onClick={() => setMode(m.id)} data-testid={`news-mode-${m.id}`}
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded text-xs font-medium transition-colors ${mode === m.id ? 'bg-background shadow-sm text-foreground' : 'text-muted-foreground hover:text-foreground'}`}>
            <m.icon className="w-3.5 h-3.5" />{m.label}
          </button>
        ))}
      </div>
      {mode === 'visual' && <RichTextEditor value={value} onChange={onChange} />}
      {mode === 'html' && (
        <>
          <Textarea value={value} onChange={e => onChange(e.target.value)} rows={16} spellCheck={false}
            placeholder="Incolla qui il codice HTML preparato con l'IA (es. <h2>Titolo</h2><p>Testo...</p>)"
            className="font-mono text-xs leading-relaxed" data-testid="news-html-input" />
          <p className="text-[11px] text-muted-foreground">
            Chiedi all'IA di rispondere "in codice HTML" e incolla qui il risultato. Script e codice pericoloso vengono rimossi in automatico al salvataggio.
            {risky && ' Questo contenuto usa tabelle/stili: resta in modalità HTML o Anteprima, la modalità Visuale li semplificherebbe.'}
          </p>
        </>
      )}
      {mode === 'preview' && (
        <div className="border border-border rounded-md bg-white p-5 max-h-[480px] overflow-y-auto" data-testid="news-preview">
          <div className={NEWS_PROSE} dangerouslySetInnerHTML={{ __html: value || '<p>Nessun contenuto</p>' }} />
        </div>
      )}
    </div>
  );
}
