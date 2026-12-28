import { Link2 } from 'lucide-react';
import { toast } from 'sonner';

const ICONS = {
  whatsapp: 'M17.47 14.38c-.3-.15-1.76-.87-2.03-.97-.27-.1-.47-.15-.67.15-.2.3-.77.97-.94 1.17-.17.2-.35.22-.65.07-.3-.15-1.26-.46-2.4-1.48-.89-.79-1.49-1.77-1.66-2.07-.17-.3-.02-.46.13-.61.13-.13.3-.35.45-.52.15-.17.2-.3.3-.5.1-.2.05-.37-.02-.52-.08-.15-.67-1.62-.92-2.22-.24-.58-.49-.5-.67-.51h-.57c-.2 0-.52.07-.8.37-.27.3-1.04 1.02-1.04 2.48s1.07 2.88 1.21 3.08c.15.2 2.1 3.2 5.08 4.49.71.31 1.26.49 1.69.63.71.23 1.36.2 1.87.12.57-.08 1.76-.72 2-1.41.25-.7.25-1.29.17-1.41-.07-.13-.27-.2-.57-.35M12.05 21.5h-.01a9.4 9.4 0 0 1-4.8-1.32l-.34-.2-3.57.94.95-3.48-.22-.36a9.44 9.44 0 1 1 8 4.42m8.03-17.47A11.3 11.3 0 0 0 12.05.7C5.8.7.7 5.8.7 12.05c0 2 .52 3.95 1.52 5.67L.6 23.3l5.72-1.5a11.3 11.3 0 0 0 5.72 1.46h.01c6.26 0 11.35-5.1 11.35-11.35 0-3.03-1.18-5.88-3.32-8.02',
  facebook: 'M24 12.07C24 5.4 18.63 0 12 0S0 5.4 0 12.07C0 18.1 4.39 23.1 10.13 24v-8.44H7.08v-3.49h3.05V9.41c0-3.02 1.79-4.69 4.53-4.69 1.31 0 2.68.24 2.68.24v2.97h-1.51c-1.49 0-1.96.93-1.96 1.89v2.26h3.33l-.53 3.49h-2.8V24C19.61 23.1 24 18.1 24 12.07',
  telegram: 'M11.94 0a12 12 0 1 0 .06 0zm4.96 7.22c.1 0 .32.02.46.14.12.1.15.23.17.33.02.1.04.3.02.47-.18 1.9-.96 6.5-1.36 8.63-.17.9-.5 1.2-.82 1.23-.7.06-1.22-.46-1.9-.9-1.05-.7-1.65-1.13-2.67-1.8-1.18-.78-.42-1.2.26-1.9.18-.18 3.24-2.97 3.3-3.22 0-.03.01-.15-.06-.21-.07-.06-.17-.04-.25-.02-.1.02-1.79 1.14-5.06 3.35-.48.33-.91.49-1.3.48-.43-.01-1.25-.24-1.86-.44-.75-.24-1.35-.37-1.3-.79.03-.22.33-.44.9-.67 3.5-1.52 5.83-2.53 7-3.02 3.33-1.39 4.02-1.63 4.47-1.64',
};

const NETWORKS = [
  { id: 'whatsapp', label: 'WhatsApp', color: 'bg-[#25D366] hover:bg-[#1ebe5b]', href: (u, t) => `https://wa.me/?text=${encodeURIComponent(`${t} ${u}`)}` },
  { id: 'facebook', label: 'Facebook', color: 'bg-[#1877F2] hover:bg-[#0f66d8]', href: (u) => `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(u)}` },
  { id: 'telegram', label: 'Telegram', color: 'bg-[#229ED9] hover:bg-[#1a8cc2]', href: (u, t) => `https://t.me/share/url?url=${encodeURIComponent(u)}&text=${encodeURIComponent(t)}` },
];

export function ShareButtons({ url, title }) {
  const copy = async () => { await navigator.clipboard.writeText(url); toast.success('Link copiato'); };
  return (
    <div className="mt-8 pt-6 border-t border-gray-100" data-testid="news-share-buttons">
      <p className="text-sm font-semibold text-gray-800 mb-3">Ti è piaciuta? Condividila</p>
      <div className="flex flex-wrap gap-2">
        {NETWORKS.map(n => (
          <a key={n.id} href={n.href(url, title)} target="_blank" rel="noopener noreferrer" data-testid={`share-${n.id}`}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-full text-white text-sm font-semibold shadow-sm hover:-translate-y-0.5 transition-[transform,background-color] ${n.color}`}>
            <svg viewBox="0 0 24 24" className="w-4 h-4 fill-current" aria-hidden="true"><path d={ICONS[n.id]} /></svg>{n.label}
          </a>
        ))}
        <button type="button" onClick={copy} data-testid="share-copy"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-full text-sm font-semibold border border-gray-200 text-gray-700 hover:bg-gray-50 transition-colors">
          <Link2 className="w-4 h-4" />Copia link
        </button>
      </div>
    </div>
  );
}
