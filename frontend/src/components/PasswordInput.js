import { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';

export const PASSWORD_MIN = 15;
export const PASSWORD_MAX = 128;
const WEAK = ['password', 'qwerty', '123456', 'admin', 'artestramas', 'filament', 'letmein', 'welcome'];
const COMMON = ['123456789012345', '1234567890123456', 'qwertyuiopasdfg', 'qwertyuiopasdfghjkl', 'iloveyouiloveyou', 'abcdefghijklmnop', 'correcthorsebatterystaple', 'trustno1trustno1', 'qwerty123456789', '1q2w3e4r5t6y7u8i', 'zaq12wsxcde34rfv', 'changemechangeme'];

export function passwordStrength(pw) {
  const clean = (pw || '').toLowerCase().replace(/\s+/g, '');
  if (!pw) return { score: 0, label: '', ok: false };
  const diffs = new Set([...clean].slice(1).map((ch, i) => ch.charCodeAt(0) - clean.charCodeAt(i)));
  const isSeq = diffs.size === 1 && [1, -1, 0].includes([...diffs][0]);
  const tooWeak = new Set(clean).size <= 3 || isSeq || COMMON.includes(clean) || WEAK.some(w => clean.includes(w) && clean.length - w.length < 8);
  if (pw.length < PASSWORD_MIN || tooWeak) return { score: 1, label: pw.length < PASSWORD_MIN ? `Troppo corta (${pw.length}/${PASSWORD_MIN})` : 'Troppo prevedibile', ok: false };
  const words = pw.trim().split(/\s+/).length;
  const variety = [/[a-z]/, /[A-Z]/, /\d/, /[^\w\s]/].filter(r => r.test(pw)).length;
  const score = pw.length >= 24 || (words >= 4 && pw.length >= 20) ? 4 : pw.length >= 19 || variety >= 3 ? 3 : 2;
  return { score, label: ['', '', 'Accettabile', 'Buona', 'Ottima'][score], ok: pw.length <= PASSWORD_MAX };
}

const BAR = ['bg-muted', 'bg-red-500', 'bg-amber-500', 'bg-lime-500', 'bg-emerald-500'];

export function PasswordInput({ value, onChange, showStrength = false, autoComplete = 'current-password', testId, className = '', ...props }) {
  const [visible, setVisible] = useState(false);
  const s = passwordStrength(value);
  return (
    <div className="space-y-1.5">
      <div className="relative">
        <input type={visible ? 'text' : 'password'} value={value} onChange={onChange} autoComplete={autoComplete} maxLength={PASSWORD_MAX}
          className={`flex h-9 w-full rounded-md border border-input bg-transparent pl-3 pr-10 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring ${className}`}
          data-testid={testId} {...props} />
        <button type="button" onClick={() => setVisible(v => !v)} aria-label={visible ? 'Nascondi password' : 'Mostra password'}
          className="absolute right-2 top-1/2 -translate-y-1/2 p-1 text-muted-foreground hover:text-foreground transition-colors" data-testid={`${testId}-toggle`}>
          {visible ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
        </button>
      </div>
      {showStrength && (
        <div data-testid={`${testId}-strength`}>
          <div className="flex gap-1">{[1, 2, 3, 4].map(i => <div key={i} className={`h-1 flex-1 rounded-full transition-colors ${s.score >= i ? BAR[s.score] : 'bg-muted'}`} />)}</div>
          <p className="mt-1 text-[11px] text-muted-foreground">
            {s.label ? <span className={s.ok ? 'text-emerald-500' : 'text-red-500'}>{s.label} · </span> : null}
            Almeno {PASSWORD_MIN} caratteri. Va bene una frase con spazi, es. "gatto rosso stampa vasi al mattino".
          </p>
        </div>
      )}
    </div>
  );
}
