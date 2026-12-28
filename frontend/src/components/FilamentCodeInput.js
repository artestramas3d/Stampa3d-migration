import { useId } from 'react';
import { filamentName } from '../lib/filamentVariants';

export const findByCode = (filaments, code) => {
  const c = (code || '').trim().toUpperCase();
  return c ? filaments.find(f => (f.code || '').toUpperCase() === c) : undefined;
};

export function FilamentCodeInput({ value, onChange, filaments, onMatch, className, ...props }) {
  const listId = `codes-${useId().replace(/:/g, '')}`;
  const handle = (v) => {
    onChange(v.toUpperCase());
    const f = findByCode(filaments, v);
    if (f && onMatch) onMatch(f);
  };
  return (
    <>
      <input list={listId} autoComplete="off" value={value} onChange={(e) => handle(e.target.value)} placeholder="Es. BL10501"
        className={`font-mono uppercase ${className || ''}`} {...props} />
      <datalist id={listId}>
        {filaments.filter(f => f.code).map(f => <option key={f.id} value={f.code}>{`${filamentName(f)} ${f.color}${f.brand ? ` - ${f.brand}` : ''}`}</option>)}
      </datalist>
    </>
  );
}
