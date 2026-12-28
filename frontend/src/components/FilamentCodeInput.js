import { useId } from 'react';
import { filamentName } from '../lib/filamentVariants';

export const findByCode = (filaments, code) => {
  const c = (code || '').trim().toUpperCase();
  return c ? filaments.find(f => (f.code || '').toUpperCase() === c) : undefined;
};

export function FilamentCodeInput({ value, onChange, filaments, onMatch, className, ...props }) {
  const listId = `codes-${useId().replace(/:/g, '')}`;
  const match = (v) => {
    const f = findByCode(filaments, v);
    if (f && onMatch) onMatch(f);
  };
  // Compila solo scegliendo dalla lista o uscendo dal campo, non a ogni tasto (evita BL1 mentre scrivi BL10501)
  const handle = (e) => {
    const v = e.target.value.toUpperCase();
    onChange(v);
    const t = e.nativeEvent?.inputType;
    if (!t || t === 'insertReplacementText') match(v);
  };
  const blur = (e) => {
    const v = e.target.value.trim().toUpperCase();
    if (v !== e.target.value) onChange(v);
    match(v);
  };
  return (
    <>
      <input list={listId} autoComplete="off" value={value} onChange={handle} onBlur={blur} placeholder="Es. BL10501"
        className={`font-mono uppercase ${className || ''}`} {...props} />
      <datalist id={listId}>
        {filaments.filter(f => f.code).map(f => <option key={f.id} value={f.code}>{`${filamentName(f)} ${f.color}${f.brand ? ` - ${f.brand}` : ''}`}</option>)}
      </datalist>
    </>
  );
}
