import { useEffect, useState } from 'react';
import { getFilaments, getPrinters } from '../lib/api';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from './ui/dialog';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { FilamentColorDot } from './FilamentColorDot';
import { filamentName } from '../lib/filamentVariants';
import { CheckCircle, Clock, Printer, Layers, Package, Euro } from 'lucide-react';

const TYPE = { '3d': 'Stampa 3D', cricut: 'Plotter / Cricut', manuale: 'Manuale' };
const eur = (v) => `€${(v || 0).toFixed(2)}`;
const hm = (h) => { const m = Math.round((h || 0) * 60); return `${Math.floor(m / 60)}h ${m % 60}m`; };

function Row({ label, value, testId, strong }) {
  return (
    <div className="flex items-center justify-between py-1 text-sm">
      <span className="text-muted-foreground">{label}</span>
      <span className={`font-mono ${strong ? 'font-bold' : ''}`} data-testid={testId}>{value}</span>
    </div>
  );
}

function Section({ icon: Icon, title, children }) {
  return (
    <div className="rounded-lg border border-border/60 p-3">
      <p className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-widest text-muted-foreground mb-2"><Icon className="w-3.5 h-3.5" />{title}</p>
      {children}
    </div>
  );
}

export function SaleDetailsDialog({ sale, onClose, accessoriesList, onReprint }) {
  const [refs, setRefs] = useState({ filaments: [], printers: [] });
  useEffect(() => {
    if (!sale || refs.printers.length) return;
    Promise.all([getFilaments(), getPrinters()]).then(([filaments, printers]) => setRefs({ filaments, printers })).catch(() => {});
  }, [sale, refs.printers.length]);
  if (!sale) return null;

  const batch = sale.batch_total || 1;
  const is3d = !['cricut', 'manuale'].includes(sale.source_module);
  const printer = refs.printers.find(p => p.id === sale.printer_id);
  const margin = sale.sale_price ? (sale.net_profit / sale.sale_price) * 100 : 0;
  const knownCosts = (sale.filament_cost || 0) + (sale.electricity_cost || 0) + (sale.depreciation_cost || 0) + (sale.accessories_cost || 0) + (sale.shipping_cost || 0);
  const otherCosts = Math.max(0, (sale.total_cost || 0) - knownCosts);

  return (
    <Dialog open={!!sale} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto" data-testid="sale-details-dialog">
        <DialogHeader>
          <DialogTitle className="font-heading flex flex-wrap items-center gap-2" data-testid="sale-details-name">
            {sale.product_name}
            {sale.paid
              ? <Badge variant="outline" className="text-emerald-500 border-emerald-500/50 text-[10px]"><CheckCircle className="w-2.5 h-2.5 mr-1" />Pagato</Badge>
              : <Badge variant="outline" className="text-yellow-500 border-yellow-500/50 text-[10px]"><Clock className="w-2.5 h-2.5 mr-1" />In attesa</Badge>}
          </DialogTitle>
          <DialogDescription>
            {sale.date} · {TYPE[sale.source_module] || 'Stampa 3D'}{sale.client_name ? ` · ${sale.client_name}` : ''}{batch > 1 ? ` · pezzo ${sale.batch_index}/${batch} di un lotto` : ''}
          </DialogDescription>
        </DialogHeader>

        <div className={`grid grid-cols-1 gap-3 ${is3d ? 'sm:grid-cols-2' : ''}`}>
          {is3d && (
          <Section icon={Printer} title="Stampa">
            <Row label="Stampante" value={printer?.printer_name || printer?.name || (sale.printer_id ? (refs.printers.length ? 'Stampante eliminata' : '…') : 'Nessuna')} testId="sale-details-printer" />
            <Row label="Tempo stampa (lotto)" value={hm(sale.print_time_hours)} testId="sale-details-time" />
            {batch > 1 && <Row label="Tempo per pezzo" value={hm(sale.print_time_hours / batch)} />}
            <Row label="Design" value={hm(sale.design_hours)} />
            {sale.labor_hours > 0 && <Row label="Manodopera" value={hm(sale.labor_hours)} />}
            <Row label="Quantità lotto" value={`${batch} pz`} testId="sale-details-batch" />
          </Section>
          )}

          <Section icon={Euro} title="Costi e ricavo (per pezzo)">
            <Row label="Filamento" value={eur(sale.filament_cost)} />
            <Row label="Elettricità" value={eur(sale.electricity_cost)} />
            <Row label="Ammortamento" value={eur(sale.depreciation_cost)} />
            {sale.accessories_cost > 0 && <Row label="Accessori" value={eur(sale.accessories_cost)} />}
            {sale.shipping_cost > 0 && <Row label="Spedizione" value={eur(sale.shipping_cost)} />}
            {otherCosts > 0.005 && <Row label={is3d ? 'Altro (design, attrezzature, extra)' : sale.source_module === 'cricut' ? 'Costo preventivo plotter' : 'Costo inserito'} value={eur(otherCosts)} />}
            <div className="border-t my-1" />
            <Row label="Costo totale" value={eur(sale.total_cost)} testId="sale-details-cost" strong />
            <Row label="Prezzo vendita" value={eur(sale.sale_price)} testId="sale-details-price" strong />
            <Row label={`Utile (${margin.toFixed(1)}%)`} value={<span className={sale.net_profit >= 0 ? 'text-emerald-500' : 'text-red-500'}>{eur(sale.net_profit)}</span>} testId="sale-details-profit" strong />
          </Section>
        </div>

        {is3d && (
        <Section icon={Layers} title="Filamenti usati">
          {(sale.filaments || []).length ? (
            <ul className="space-y-1.5" data-testid="sale-details-filaments">
              {sale.filaments.map((f, i) => {
                const fil = refs.filaments.find(x => x.id === f.filament_id);
                return (
                  <li key={i} className="flex items-center gap-2 text-sm" data-testid={`sale-details-filament-${i}`}>
                    {fil ? <FilamentColorDot color={fil.color_hex} color2={fil.color_hex2} finish={fil.finish} size="w-4 h-4" /> : <span className="w-4 h-4 rounded-full bg-muted" />}
                    <span className="flex-1">{fil ? `${filamentName(fil)} ${fil.color}${fil.brand ? ` - ${fil.brand}` : ''}` : 'Filamento eliminato'}</span>
                    <span className="font-mono">{Math.round(f.grams_used)} g</span>
                    {batch > 1 && <span className="font-mono text-xs text-muted-foreground">({Math.round(f.grams_used / batch)} g/pz)</span>}
                  </li>
                );
              })}
            </ul>
          ) : <p className="text-sm text-muted-foreground">{sale.material_type || 'Nessun filamento'}</p>}
        </Section>
        )}

        {(sale.accessories || []).length > 0 && (
          <Section icon={Package} title="Accessori">
            <ul className="space-y-1" data-testid="sale-details-accessories">
              {sale.accessories.map((a, i) => {
                const acc = accessoriesList.find(x => x.id === a.accessory_id);
                return <li key={i} className="flex justify-between text-sm"><span>{acc?.name || 'Accessorio eliminato'}</span><span className="font-mono">x{a.quantity}</span></li>;
              })}
            </ul>
          </Section>
        )}

        {is3d && (
          <Button onClick={() => { onClose(); onReprint(sale); }} data-testid="sale-details-reprint-btn">
            <Printer className="w-4 h-4 mr-2" /> Ristampa
          </Button>
        )}
      </DialogContent>
    </Dialog>
  );
}
