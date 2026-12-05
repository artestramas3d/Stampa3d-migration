import { Link, useLocation, Outlet } from 'react-router-dom';
import { Warehouse, Cylinder, Package } from 'lucide-react';
import { useLang } from '../context/LangContext';

export default function WarehouseLayout() {
  const { t } = useLang();
  const location = useLocation();
  const tabs = [
    { path: '/warehouse/filaments', label: t('filaments'), icon: Cylinder },
    { path: '/warehouse/accessories', label: t('accessories'), icon: Package },
  ];

  return (
    <div className="space-y-4" data-testid="warehouse-page">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-primary flex items-center justify-center text-primary-foreground shadow-sm">
          <Warehouse className="w-5 h-5" />
        </div>
        <h1 className="text-2xl font-heading font-bold">{t('warehouse')}</h1>
      </div>
      <nav aria-label={t('warehouse')} className="flex flex-wrap gap-2 border-b border-border/50 pb-2" data-testid="warehouse-tabs">
        {tabs.map(({ path, label, icon: Icon }) => {
          const active = location.pathname === path;
          return (
            <Link
              key={path}
              to={path}
              aria-current={active ? 'page' : undefined}
              className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-sm font-medium transition-colors ${active ? 'bg-primary text-primary-foreground shadow-sm' : 'text-muted-foreground hover:bg-muted'}`}
              data-testid={`warehouse-tab-${path.split('/').pop()}`}
            >
              <Icon className="w-4 h-4" />{label}
            </Link>
          );
        })}
      </nav>
      <Outlet />
    </div>
  );
}
