import { useState, useEffect } from 'react';
import { getPurchases, createPurchase, deletePurchase, getFilaments, exportPurchasesCSV, openExport } from '../lib/api';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Card, CardContent } from '../components/ui/card';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '../components/ui/dialog';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../components/ui/table';
import { Textarea } from '../components/ui/textarea';
import { Switch } from '../components/ui/switch';
import { Plus, Download, Trash2, ShoppingCart, Cylinder, ArrowUpDown, TableProperties } from 'lucide-react';
import { BulkPurchaseDialog } from '../components/BulkPurchaseDialog';
import { toast } from 'sonner';
import { FilamentColorDot } from '../components/FilamentColorDot';
import { DecimalInput } from '../components/DecimalInput';
import { filamentName, variantOptions, finishForVariant } from '../lib/filamentVariants';
import { VariantInput } from '../components/VariantInput';
import { FilamentCodeInput, findByCode } from '../components/FilamentCodeInput';

const MATERIAL_TYPES = ['PLA', 'PETG', 'ABS', 'TPU', 'ASA', 'Nylon', 'PLA+', 'PETG-CF', 'Altro'];

const defaultPurchase = {
  code: '',
  date: new Date().toISOString().split('T')[0],
  material_type: 'PLA',
  variant: '',
  finish: 'normale',
  brand: '',
  color: '',
  color_hex: '#000000',
  color_hex2: '',
  quantity_spools: 1,
  price_total: 25,
  grams_total: 1000,
  notes: '',
  filament_id: '',
  create_filament: true
};

export default function PurchasesPage() {
  const [purchases, setPurchases] = useState([]);
  const [filaments, setFilaments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [formData, setFormData] = useState(defaultPurchase);
  const [linkToExisting, setLinkToExisting] = useState(false);
  const [bulkOpen, setBulkOpen] = useState(false);
  const [sortBy, setSortBy] = useState('date_desc');

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [purchasesData, filamentsData] = await Promise.all([
        getPurchases(),
        getFilaments()
      ]);
      setPurchases(purchasesData);
      setFilaments(filamentsData);
    } catch (err) {
      toast.error('Errore nel caricamento');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const data = {
        ...formData,
        filament_id: linkToExisting ? formData.filament_id : null,
        create_filament: formData.create_filament
      };
      await createPurchase(data);
      toast.success(formData.create_filament ? 'Acquisto registrato e filamento aggiornato!' : 'Acquisto registrato');
      setDialogOpen(false);
      setFormData(defaultPurchase);
      setLinkToExisting(false);
      loadData();
    } catch (err) {
      const detail = err.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : 'Errore nel salvataggio');
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Eliminare questo acquisto?')) return;
    try {
      await deletePurchase(id);
      toast.success('Acquisto eliminato');
      loadData();
    } catch (err) {
      toast.error('Errore nell\'eliminazione');
    }
  };

  const handleExport = () => {
    openExport(exportPurchasesCSV());
  };

  // Find existing filament with same material/brand/color
  const matchingFilament = findByCode(filaments, formData.code) || filaments.find(f => 
    f.material_type === formData.material_type &&
    (f.variant || '').toLowerCase() === formData.variant.trim().toLowerCase() &&
    f.brand === formData.brand &&
    f.color === formData.color
  );

  // Calculate totals
  const totalSpent = purchases.reduce((sum, p) => sum + (p.price_total || 0), 0);
  const totalGrams = purchases.reduce((sum, p) => sum + (p.grams_total || 0), 0);
  const avgCostPerGram = totalGrams > 0 ? totalSpent / totalGrams : 0;

  // Sort purchases
  const sortedPurchases = [...purchases].sort((a, b) => {
    switch (sortBy) {
      case 'date_asc': return (a.date || '').localeCompare(b.date || '');
      case 'date_desc': return (b.date || '').localeCompare(a.date || '');
      case 'price_desc': return (b.price_total || 0) - (a.price_total || 0);
      case 'price_asc': return (a.price_total || 0) - (b.price_total || 0);
      case 'grams_desc': return (b.grams_total || 0) - (a.grams_total || 0);
      case 'grams_asc': return (a.grams_total || 0) - (b.grams_total || 0);
      case 'material': return (a.material_type || '').localeCompare(b.material_type || '');
      case 'brand': return (a.brand || '').localeCompare(b.brand || '');
      default: return 0;
    }
  });

  return (
    <div className="space-y-6 animate-fadeIn" data-testid="purchases-page">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-heading font-bold tracking-tight">Acquisti Filamenti</h1>
          <p className="text-muted-foreground mt-1">Registra acquisti e aggiorna automaticamente l'inventario</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Select value={sortBy} onValueChange={setSortBy}>
            <SelectTrigger className="w-40" data-testid="sort-purchases">
              <ArrowUpDown className="w-3.5 h-3.5 mr-1.5" /><SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="date_desc">Data (recente)</SelectItem>
              <SelectItem value="date_asc">Data (vecchio)</SelectItem>
              <SelectItem value="price_desc">Prezzo (alto)</SelectItem>
              <SelectItem value="price_asc">Prezzo (basso)</SelectItem>
              <SelectItem value="grams_desc">Grammi (alto)</SelectItem>
              <SelectItem value="grams_asc">Grammi (basso)</SelectItem>
              <SelectItem value="material">Materiale (A-Z)</SelectItem>
              <SelectItem value="brand">Brand (A-Z)</SelectItem>
            </SelectContent>
          </Select>
          <Button onClick={handleExport} variant="outline" data-testid="export-purchases-btn">
            <Download className="w-4 h-4 mr-2" />
            CSV
          </Button>
          <Button variant="outline" onClick={() => setBulkOpen(true)} data-testid="bulk-purchase-btn">
            <TableProperties className="w-4 h-4 mr-2" /> Acquisto Multiplo
          </Button>
          <BulkPurchaseDialog open={bulkOpen} onOpenChange={setBulkOpen} filaments={filaments} onSaved={loadData} />
          <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
            <DialogTrigger asChild>
              <Button data-testid="add-purchase-btn">
                <Plus className="w-4 h-4 mr-2" />
                Nuovo Acquisto
              </Button>
            </DialogTrigger>
            <DialogContent className="max-w-lg">
              <DialogHeader>
                <DialogTitle className="font-heading">Registra Acquisto</DialogTitle>
              </DialogHeader>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div className="space-y-2">
                  <Label>Data</Label>
                  <Input
                    type="date"
                    value={formData.date}
                    onChange={(e) => setFormData({...formData, date: e.target.value})}
                    className="font-mono"
                  />
                </div>

                <div className="space-y-2">
                  <Label>Codice articolo</Label>
                  <FilamentCodeInput value={formData.code} filaments={filaments} data-testid="purchase-code-input" className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                    onChange={(v) => setFormData(fd => ({ ...fd, code: v }))}
                    onMatch={(f) => setFormData(fd => {
                      const qty = fd.quantity_spools || 1;
                      return { ...fd, code: f.code, material_type: f.material_type, variant: f.variant || '', brand: f.brand || '', color: f.color,
                        color_hex: f.color_hex || '#FFFFFF', color_hex2: f.color_hex2 || '', finish: f.finish || 'normale',
                        grams_total: (f.spool_weight_g || 1000) * qty, price_total: Math.round((f.last_spool_price ?? f.spool_price ?? 0) * qty * 100) / 100 };
                    })} />
                  <p className="text-[11px] text-muted-foreground italic">Scrivi un codice già usato e i dati si compilano da soli: controlla solo il prezzo.</p>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="space-y-2">
                    <Label>Materiale</Label>
                    <Select value={formData.material_type} onValueChange={(v) => setFormData({...formData, material_type: v})}>
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        {MATERIAL_TYPES.map(m => <SelectItem key={m} value={m}>{m}</SelectItem>)}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <Label>Variante</Label>
                    <VariantInput
                      options={variantOptions(formData.material_type, filaments)}
                      value={formData.variant}
                      onChange={(e) => { const v = e.target.value; setFormData(fd => ({ ...fd, variant: v, finish: finishForVariant(v) || 'normale' })); }}
                      className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                      data-testid="purchase-variant-input"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Brand</Label>
                    <Input
                      value={formData.brand}
                      onChange={(e) => setFormData({...formData, brand: e.target.value})}
                      placeholder="Sunlu"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Colore</Label>
                    <Input
                      value={formData.color}
                      onChange={(e) => setFormData({...formData, color: e.target.value})}
                      placeholder="Nero"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-4 gap-3">
                  <div className="space-y-2">
                    <Label>Colore 1</Label>
                    <div className="flex gap-1">
                      <Input
                        type="color"
                        value={formData.color_hex}
                        onChange={(e) => setFormData({...formData, color_hex: e.target.value})}
                        className="w-10 h-9 p-1 cursor-pointer"
                      />
                    </div>
                  </div>
                  <div className="space-y-2">
                    <Label>Colore 2</Label>
                    <div className="flex gap-1 items-center">
                      <Input
                        type="color"
                        value={formData.color_hex2 || '#FFFFFF'}
                        onChange={(e) => setFormData({...formData, color_hex2: e.target.value})}
                        className="w-10 h-9 p-1 cursor-pointer"
                      />
                      {formData.color_hex2 && (
                        <button onClick={() => setFormData({...formData, color_hex2: ''})} className="text-xs text-muted-foreground hover:text-destructive">✕</button>
                      )}
                    </div>
                  </div>
                  <div className="space-y-2">
                    <Label>N° Bobine</Label>
                    <Input
                      type="number"
                      value={formData.quantity_spools}
                      onChange={(e) => setFormData({...formData, quantity_spools: parseInt(e.target.value) || 1})}
                      className="font-mono"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Totale €</Label>
                    <DecimalInput
                      value={formData.price_total}
                      onChange={(num) => setFormData({...formData, price_total: num})}
                      className="font-mono"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-4 gap-3">
                  <div className="space-y-2">
                    <Label>Grammi</Label>
                    <DecimalInput
                      value={formData.grams_total}
                      onChange={(num) => setFormData({...formData, grams_total: num})}
                      className="font-mono"
                    />
                  </div>
                  <div className="col-span-3 flex items-end pb-2">
                    <FilamentColorDot color={formData.color_hex} color2={formData.color_hex2} size="w-6 h-6" />
                    <span className="ml-2 text-xs text-muted-foreground">{formData.color_hex2 ? 'Bicolore' : 'Monocolore'}</span>
                  </div>
                </div>

                {/* Auto-create filament section */}
                <div className="p-3 rounded-sm bg-muted/30 border border-border/40 space-y-3">
                  <div className="flex items-center justify-between">
                    <Label className="flex items-center gap-2">
                      <Cylinder className="w-4 h-4 text-primary" />
                      Aggiorna Inventario Filamenti
                    </Label>
                    <Switch
                      checked={formData.create_filament}
                      onCheckedChange={(v) => setFormData({...formData, create_filament: v})}
                    />
                  </div>
                  
                  {formData.create_filament && (
                    <div className="text-sm text-muted-foreground">
                      {matchingFilament ? (
                        <div className="flex items-center gap-2 text-emerald-500">
                          <FilamentColorDot color={matchingFilament.color_hex} color2={matchingFilament.color_hex2} size="w-3 h-3" />
                          Filamento esistente trovato! Verranno aggiunti {formData.grams_total}g
                        </div>
                      ) : (
                        <div className="flex items-center gap-2">
                          <Plus className="w-3 h-3" />
                          Verrà creato un nuovo filamento con {formData.grams_total}g
                        </div>
                      )}
                      
                      {filaments.length > 0 && (
                        <div className="mt-2 pt-2 border-t border-border/40">
                          <div className="flex items-center gap-2 mb-2">
                            <Switch
                              checked={linkToExisting}
                              onCheckedChange={setLinkToExisting}
                            />
                            <span className="text-xs">Collega a filamento specifico</span>
                          </div>
                          {linkToExisting && (
                            <Select value={formData.filament_id} onValueChange={(v) => setFormData({...formData, filament_id: v})}>
                              <SelectTrigger className="h-8 text-xs">
                                <SelectValue placeholder="Seleziona filamento..." />
                              </SelectTrigger>
                              <SelectContent>
                                {filaments.map(f => (
                                  <SelectItem key={f.id} value={f.id}>
                                    <div className="flex items-center gap-2">
                                      <FilamentColorDot color={f.color_hex} color2={f.color_hex2} size="w-3 h-3" />
                                      {filamentName(f)} {f.color} ({f.brand}) - {Math.round(f.remaining_grams)}g
                                    </div>
                                  </SelectItem>
                                ))}
                              </SelectContent>
                            </Select>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                </div>

                <div className="space-y-2">
                  <Label>Note</Label>
                  <Textarea
                    value={formData.notes}
                    onChange={(e) => setFormData({...formData, notes: e.target.value})}
                    placeholder="Note opzionali..."
                    rows={2}
                  />
                </div>

                <div className="flex justify-end gap-2">
                  <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>Annulla</Button>
                  <Button type="submit">Salva Acquisto</Button>
                </div>
              </form>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="stat-card">
          <CardContent className="p-4">
            <p className="text-xs font-bold uppercase tracking-widest text-muted-foreground">Spesa Totale</p>
            <p className="text-2xl font-heading font-bold font-mono">€{totalSpent.toFixed(2)}</p>
          </CardContent>
        </Card>
        <Card className="stat-card">
          <CardContent className="p-4">
            <p className="text-xs font-bold uppercase tracking-widest text-muted-foreground">Grammi Acquistati</p>
            <p className="text-2xl font-heading font-bold font-mono">{totalGrams.toLocaleString('it-IT')}g</p>
          </CardContent>
        </Card>
        <Card className="stat-card">
          <CardContent className="p-4">
            <p className="text-xs font-bold uppercase tracking-widest text-muted-foreground">Costo Medio/g</p>
            <p className="text-2xl font-heading font-bold font-mono text-primary">€{avgCostPerGram.toFixed(4)}</p>
          </CardContent>
        </Card>
      </div>

      {/* Purchases Table */}
      <Card className="border-border/40 overflow-hidden">
        <CardContent className="p-0">
          {loading ? (
            <div className="p-8 text-center text-muted-foreground">Caricamento...</div>
          ) : purchases.length === 0 ? (
            <div className="p-8 text-center">
              <ShoppingCart className="w-12 h-12 mx-auto text-muted-foreground mb-4" />
              <h3 className="font-heading font-semibold mb-2">Nessun acquisto</h3>
              <p className="text-muted-foreground mb-4">Registra il primo acquisto per creare automaticamente i filamenti</p>
              <Button onClick={() => setDialogOpen(true)}>
                <Plus className="w-4 h-4 mr-2" />
                Nuovo Acquisto
              </Button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <Table className="data-table">
                <TableHeader>
                  <TableRow>
                    <TableHead>Data</TableHead>
                    <TableHead>Materiale</TableHead>
                    <TableHead>Brand</TableHead>
                    <TableHead>Colore</TableHead>
                    <TableHead className="text-right">Bobine</TableHead>
                    <TableHead className="text-right">Totale €</TableHead>
                    <TableHead className="text-right">Grammi</TableHead>
                    <TableHead className="text-right">€/g</TableHead>
                    <TableHead></TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {sortedPurchases.map(purchase => (
                    <TableRow key={purchase.id}>
                      <TableCell className="font-mono text-muted-foreground">{purchase.date}</TableCell>
                      <TableCell className="font-semibold">{filamentName(purchase)}</TableCell>
                      <TableCell>{purchase.brand}</TableCell>
                      <TableCell>{purchase.color}</TableCell>
                      <TableCell className="text-right">{purchase.quantity_spools}</TableCell>
                      <TableCell className="text-right">€{purchase.price_total?.toFixed(2)}</TableCell>
                      <TableCell className="text-right">{purchase.grams_total}g</TableCell>
                      <TableCell className="text-right text-primary">€{purchase.cost_per_gram?.toFixed(4)}</TableCell>
                      <TableCell>
                        <Button
                          size="icon" variant="ghost"
                          className="h-8 w-8 text-destructive"
                          onClick={() => handleDelete(purchase.id)}
                        >
                          <Trash2 className="w-4 h-4" />
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
