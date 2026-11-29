import { useEffect, useState, useId } from 'react';
import { getProductNames, getProductCategories } from '../lib/api';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from './ui/select';

export function useProductCatalog(deps = []) {
  const [names, setNames] = useState([]);
  const [categories, setCategories] = useState([]);
  useEffect(() => {
    Promise.all([getProductNames(), getProductCategories()])
      .then(([n, c]) => { setNames(n); setCategories(c); })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return { names, categories };
}

export function ProductNameInput({ value, onChange, names, onPickExisting, className, ...props }) {
  const listId = `products-${useId().replace(/:/g, '')}`;
  const handle = (v) => {
    onChange(v);
    const match = names.find(n => n.name.toLowerCase() === v.trim().toLowerCase());
    if (match && onPickExisting) onPickExisting(match);
  };
  return (
    <>
      <input list={listId} autoComplete="off" value={value} onChange={(e) => handle(e.target.value)} className={className}
        onBlur={() => { const m = names.find(n => n.name.toLowerCase() === (value || '').trim().toLowerCase()); if (m && m.name !== value) onChange(m.name); }} {...props} />
      <datalist id={listId}>
        {names.map(n => <option key={n.name} value={n.name}>{`${n.count} vendite`}</option>)}
      </datalist>
    </>
  );
}

export function CategorySelect({ value, onChange, categories, className = 'h-8 text-xs', testId, emptyLabel = 'Nessuna categoria' }) {
  return (
    <Select value={value || 'none'} onValueChange={(v) => onChange(v === 'none' ? '' : v)}>
      <SelectTrigger className={className} data-testid={testId}><SelectValue /></SelectTrigger>
      <SelectContent>
        <SelectItem value="none">{emptyLabel}</SelectItem>
        {categories.map(c => (
          <SelectItem key={c.id} value={c.id}>
            <span className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full" style={{ background: c.color }} />{c.name}</span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export function CategoryBadge({ name, color, testId }) {
  if (!name) return null;
  return (
    <span className="inline-flex items-center gap-1 rounded-full border px-1.5 py-0 text-[10px] font-medium" style={{ borderColor: `${color}66`, color }} data-testid={testId}>
      <span className="w-1.5 h-1.5 rounded-full" style={{ background: color }} />{name}
    </span>
  );
}
