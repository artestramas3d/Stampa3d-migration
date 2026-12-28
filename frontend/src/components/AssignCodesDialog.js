import { useState, useEffect } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from './ui/dialog';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Wand2 } from 'lucide-react';
import { toast } from 'sonner';
import { bulkSetFilamentCodes } from '../lib/api';
import { FilamentColorDot } from './FilamentColorDot';
import { filamentName } from '../lib/filamentVariants';

export function AssignCodesDialog({ open, onOpenChange, filaments, onSaved }) {
  const [codes, setCodes] = useState({});
  const [prefix, setPrefix] = useState('FIL');
  const [saving, setSaving] = useState(false);
  const rows = [...filaments].sort((a, b) => (a.code ? 1 : 0) - (b.code ? 1 : 0) || filamentName(a).localeCompare(filamentName(b)));

  useEffect(() => { if (open) setCodes(Object.fromEntries(filaments.map(f => [f.id, f.code || '']))); }, [open, filaments]);

  const generate = () => {
    const p = prefix.trim().toUpperCase();
    const used = new Set(Object.values(codes).filter(Boolean));
    let n = 1;
    const next = { ...codes };
    rows.forEach(f => {
      if (next[f.id]) return;
      while (used.has(`${p}${String(n).padStart(3, '0')}`)) n++;
      next[f.id] = `${p}${String(n).padStart(3, '0')}`;
      used.add(next[f.id]);
    });
    setCodes(next);
  };

  const save = async () => {
    const items = filaments.filter(f => (codes[f.id] || '').trim().toUpperCase() !== (f.code || '')).map(f => ({ id: f.id, code: codes[f.id] || '' }));
    if (!items.length) return onOpenChange(false);
    setSaving(true);
    try {
      await bulkSetFilamentCodes(items);
      toast.success(`${items.length} codici salvati`);
      onOpenChange(false); onSaved();
    } catch (err) {
      const d = err.response?.data?.detail;
      toast.error(typeof d === 'string' ? d : 'Errore nel salvataggio');
    } finally { setSaving(false); }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[90vh] flex flex-col" data-testid="assign-codes-dialog">
        <DialogHeader><DialogTitle className="font-heading">Assegna codici articolo</DialogTitle></DialogHeader>
        <p className="text-xs text-muted-foreground">Scrivi il codice accanto a ogni filamento (es. BL10501). Usa Tab o Invio per passare al successivo. Lascia vuoto per nessun codice.</p>
        <div className="flex items-center gap-2">
          <Input value={prefix} onChange={e => setPrefix(e.target.value)} className="w-28 h-8 font-mono uppercase" data-testid="codes-prefix" />
          <Button type="button" size="sm" variant="outline" onClick={generate} data-testid="codes-generate"><Wand2 className="w-4 h-4 mr-1" />Genera i mancanti</Button>
        </div>
        <div className="flex-1 overflow-y-auto border border-border/40 rounded-md divide-y divide-border/40">
          {rows.map((f, i) => (
            <div key={f.id} className="flex items-center gap-3 px-3 py-1.5">
              <FilamentColorDot color={f.color_hex} color2={f.color_hex2} finish={f.finish} size="w-5 h-5" />
              <span className="flex-1 min-w-0 truncate text-sm">{filamentName(f)} {f.color} <span className="text-muted-foreground">{f.brand}</span></span>
              <Input value={codes[f.id] || ''} onChange={e => setCodes({ ...codes, [f.id]: e.target.value.toUpperCase() })}
                onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); document.querySelector(`[data-testid="code-row-${i + 1}"]`)?.focus(); } }}
                className="w-36 h-8 font-mono" placeholder="—" data-testid={`code-row-${i}`} />
            </div>
          ))}
        </div>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>Annulla</Button>
          <Button onClick={save} disabled={saving} data-testid="codes-save">{saving ? 'Salvo...' : 'Salva codici'}</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
