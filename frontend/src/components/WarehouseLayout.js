import { Link, useLocation, Outlet } from 'react-router-dom';
import { Warehouse, Cylinder, Package, Layers } from 'lucide-react';

const TABS = [
  { path: '/warehouse/filaments', label: 'Filamenti', icon: Cylinder },
  { path: '/warehouse/accessories', label: 'Accessori', icon: Package },
  { path: '/warehouse/materials', label: 'Materiali taglio', icon: Layers },
];

export default function WarehouseLayout() {
  const location = useLocation();
  return (
    <div className="space-y-4" data-testid="warehouse-layout">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center text-white shadow-md">
          <Warehouse className="w-5 h-5" />
        </div>
        <div>
          <h1 className="text-2xl font-heading font-bold">Magazzino</h1>
          <p className="text-xs text-muted-foreground">Filamenti, accessori e materiali per plotter da taglio</p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2 border-b border-border/50 pb-2" data-testid="warehouse-tabs">
        {TABS.map(t => {
          const active = location.pathname.startsWith(t.path);
          return (
            <Link key={t.path} to={t.path} data-testid={`warehouse-tab-${t.path.split('/').pop()}`}
              className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-medium transition-colors ${active ? 'bg-primary text-primary-foreground shadow-sm' : 'text-muted-foreground hover:bg-muted'}`}>
              <t.icon className="w-4 h-4" />{t.label}
            </Link>
          );
        })}
      </div>
      <Outlet />
    </div>
  );
}
