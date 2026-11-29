import { useEffect, useState } from 'react';
import { getProductCategories, createProductCategory, updateProductCategory, deleteProductCategory } from '../lib/api';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Tags, Plus, Trash2, Check, Pencil, X } from 'lucide-react';
import { toast } from 'sonner';

const PALETTE = ['#F97316', '#3B82F6', '#10B981', '#EAB308', '#EC4899', '#8B5CF6', '#14B8A6', '#EF4444'];

function CategoryRow({ cat, onSaved, onDeleted }) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(cat.name);
  const [color, setColor] = useState(cat.color);
  const save = async () => {
    try { await updateProductCategory(cat.id, { name, color }); onSaved({ ...cat, name: name.trim(), color }); setEditing(false); }
    catch (e) { toast.error(e.response?.data?.detail || 'Errore'); }
  };
  const remove = async () => {
    if (!window.confirm(`Eliminare la categoria "${cat.name}"?${cat.sales_count ? ` Le ${cat.sales_count} vendite collegate resteranno senza categoria.` : ''}`)) return;
    try { await deleteProductCategory(cat.id); onDeleted(cat.id); } catch { toast.error('Errore eliminazione'); }
  };
  return (
    <div className="flex items-center gap-2 rounded-md border border-border/50 bg-muted/20 px-3 py-2" data-testid={`category-row-${cat.id}`}>
      <input type="color" value={color} disabled={!editing} onChange={(e) => setColor(e.target.value)} className="h-6 w-7 rounded border-0 bg-transparent p-0 disabled:cursor-default" />
      {editing
        ? <Input value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && save()} className="h-7 text-sm flex-1" data-testid={`category-name-input-${cat.id}`} />
        : <span className="flex-1 text-sm font-medium">{cat.name}</span>}
      <span className="text-xs text-muted-foreground font-mono">{cat.sales_count || 0} vendite</span>
      {editing
        ? <Button size="icon" variant="ghost" className="h-7 w-7" onClick={save} data-testid={`category-save-${cat.id}`}><Check className="w-3.5 h-3.5 text-emerald-500" /></Button>
        : <Button size="icon" variant="ghost" className="h-7 w-7" onClick={() => setEditing(true)} data-testid={`category-edit-${cat.id}`}><Pencil className="w-3.5 h-3.5" /></Button>}
      {editing && <Button size="icon" variant="ghost" className="h-7 w-7" onClick={() => { setName(cat.name); setColor(cat.color); setEditing(false); }} data-testid={`category-cancel-${cat.id}`}><X className="w-3.5 h-3.5" /></Button>}
      <Button size="icon" variant="ghost" className="h-7 w-7" onClick={remove} data-testid={`category-delete-${cat.id}`}><Trash2 className="w-3.5 h-3.5 text-destructive" /></Button>
    </div>
  );
}

export function ProductCategoriesCard() {
  const [cats, setCats] = useState([]);
  const [name, setName] = useState('');
  useEffect(() => { getProductCategories().then(setCats).catch(() => {}); }, []);

  const add = async () => {
    if (!name.trim()) return;
    try {
      const c = await createProductCategory({ name, color: PALETTE[cats.length % PALETTE.length] });
      setCats(cs => [...cs, c].sort((a, b) => a.name.localeCompare(b.name)));
      setName('');
      toast.success(`Categoria "${c.name}" creata`);
    } catch (e) { toast.error(e.response?.data?.detail || 'Errore'); }
  };

  return (
    <Card className="border-border/40" data-testid="product-categories-section">
      <CardHeader>
        <CardTitle className="font-heading flex items-center gap-2"><Tags className="w-5 h-5 text-primary" />Categorie Prodotti</CardTitle>
        <p className="text-sm text-muted-foreground">Raggruppa i prodotti venduti (es. Portachiavi, Vasi, Gadget) per vederli insieme nelle Statistiche.</p>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex gap-2">
          <Input value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && add()} placeholder="Nuova categoria..." data-testid="new-category-input" />
          <Button onClick={add} data-testid="add-category-btn"><Plus className="w-4 h-4 mr-1" />Aggiungi</Button>
        </div>
        {cats.length === 0
          ? <p className="text-sm text-muted-foreground italic" data-testid="no-categories">Nessuna categoria ancora.</p>
          : <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {cats.map(c => <CategoryRow key={c.id} cat={c} onSaved={(u) => setCats(cs => cs.map(x => (x.id === u.id ? u : x)))} onDeleted={(id) => setCats(cs => cs.filter(x => x.id !== id))} />)}
            </div>}
      </CardContent>
    </Card>
  );
}
