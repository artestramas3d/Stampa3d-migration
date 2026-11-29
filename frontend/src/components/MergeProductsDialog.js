import { useEffect, useState } from 'react';
import { getProductNames, bulkRenameSales } from '../lib/api';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from './ui/dialog';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Checkbox } from './ui/checkbox';
import { Search, Merge } from 'lucide-react';
import { toast } from 'sonner';
import { ProductNameInput, CategorySelect, CategoryBadge } from './ProductCatalog';

const KEEP = '__keep__';

export function MergeProductsDialog({ open, onOpenChange, categories, onDone }) {
  const [names, setNames] = useState([]);
  const [selected, setSelected] = useState([]);
  const [search, setSearch] = useState('');
  const [newName, setNewName] = useState('');
  const [category, setCategory] = useState(KEEP);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setSelected([]); setSearch(''); setNewName(''); setCategory(KEEP);
    getProductNames().then(setNames).catch(() => toast.error('Errore caricamento prodotti'));
  }, [open]);

  const catById = Object.fromEntries(categories.map(c => [c.id, c]));
  const visible = names.filter(n => n.name.toLowerCase().includes(search.toLowerCase()));
  const toggle = (name) => setSelected(s => (s.includes(name) ? s.filter(x => x !== name) : [...s, name]));
  const count = names.filter(n => selected.includes(n.name)).reduce((s, n) => s + n.count, 0);

  const apply = async () => {
    if (!selected.length) return toast.error('Seleziona almeno un prodotto');
    if (!newName.trim() && category === KEEP) return toast.error('Indica un nuovo nome o una categoria');
    setSaving(true);
    try {
      const res = await bulkRenameSales({ product_names: selected, ...(newName.trim() && { new_name: newName }), ...(category !== KEEP && { category_id: category }) });
      toast.success(`${res.matched} vendite aggiornate`);
      onOpenChange(false); onDone();
    } catch (e) { toast.error(e.response?.data?.detail || 'Errore'); }
    finally { setSaving(false); }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl max-h-[90vh] overflow-y-auto" data-testid="merge-products-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading">Unisci prodotti e assegna categoria</DialogTitle>
          <DialogDescription>Seleziona i nomi da sistemare: puoi rinominarli tutti con un unico nome e/o assegnare una categoria.</DialogDescription>
        </DialogHeader>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Cerca prodotto..." className="pl-9 h-9" data-testid="merge-search" />
        </div>
        <div className="max-h-64 overflow-y-auto rounded-md border divide-y" data-testid="merge-list">
          {visible.map((n, i) => (
            <label key={n.name} className="flex items-center gap-2 px-3 py-2 text-sm cursor-pointer hover:bg-muted/40" data-testid={`merge-item-${i}`}>
              <Checkbox checked={selected.includes(n.name)} onCheckedChange={() => toggle(n.name)} />
              <span className="flex-1 truncate">{n.name}</span>
              <CategoryBadge name={catById[n.category_id]?.name} color={catById[n.category_id]?.color} />
              <span className="text-xs text-muted-foreground font-mono">{n.count}</span>
            </label>
          ))}
          {!visible.length && <p className="p-3 text-sm text-muted-foreground">Nessun prodotto</p>}
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="space-y-1">
            <Label className="text-xs">Nuovo nome (opzionale)</Label>
            <ProductNameInput value={newName} onChange={setNewName} names={names} placeholder="Lascia vuoto per non rinominare" data-testid="merge-new-name"
              className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring" />
          </div>
          <div className="space-y-1">
            <Label className="text-xs">Categoria</Label>
            <CategorySelect value={category === KEEP ? 'none' : category} onChange={(v) => setCategory(v)} categories={categories} className="h-9 text-sm" testId="merge-category" emptyLabel={category === KEEP ? 'Non cambiare' : 'Nessuna categoria'} />
            {category !== KEEP && <button type="button" className="text-[11px] text-primary hover:underline" onClick={() => setCategory(KEEP)}>Non cambiare categoria</button>}
          </div>
        </div>
        <Button onClick={apply} disabled={saving || !selected.length} data-testid="merge-apply-btn">
          <Merge className="w-4 h-4 mr-2" />{saving ? 'Salvataggio...' : `Applica a ${count} vendite`}
        </Button>
      </DialogContent>
    </Dialog>
  );
}
