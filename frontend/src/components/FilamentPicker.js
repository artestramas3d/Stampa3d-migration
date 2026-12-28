import { useState } from 'react';
import { Popover, PopoverContent, PopoverTrigger } from './ui/popover';
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from './ui/command';
import { ChevronsUpDown, Check } from 'lucide-react';
import { FilamentColorDot } from './FilamentColorDot';
import { filamentName } from '../lib/filamentVariants';

const label = (f) => `${filamentName(f)} ${f.color}${f.brand ? ` - ${f.brand}` : ''}`;

export function FilamentPicker({ filaments, value, onChange, testId }) {
  const [open, setOpen] = useState(false);
  const current = filaments.find(f => f.id === value);
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button type="button" data-testid={testId} title={current ? label(current) : ''}
          className="flex-1 min-w-0 h-7 px-2 text-xs rounded-md border border-input bg-background flex items-center gap-1 hover:bg-muted/50 transition-colors">
          {current?.code && <span className="font-mono text-[10px] px-1 rounded bg-muted text-muted-foreground shrink-0">{current.code}</span>}
          <span className="truncate flex-1 text-left">{current ? label(current) : 'Scegli filamento'}</span>
          <ChevronsUpDown className="w-3 h-3 opacity-50 shrink-0" />
        </button>
      </PopoverTrigger>
      <PopoverContent className="p-0 w-[340px]" align="start">
        <Command>
          <CommandInput placeholder="Cerca per codice, materiale, colore..." data-testid={`${testId}-search`} />
          <CommandList>
            <CommandEmpty>Nessun filamento trovato</CommandEmpty>
            {filaments.map(f => (
              <CommandItem key={f.id} value={`${f.code || ''} ${label(f)} ${f.id}`} onSelect={() => { onChange(f.id); setOpen(false); }}
                data-testid={`${testId}-option-${f.id}`}>
                <FilamentColorDot color={f.color_hex} color2={f.color_hex2} finish={f.finish} size="w-3 h-3" className="shrink-0" />
                {f.code && <span className="font-mono text-[10px] px-1 rounded bg-muted text-muted-foreground shrink-0">{f.code}</span>}
                <span className="truncate flex-1">{label(f)}</span>
                {f.id === value && <Check className="w-3 h-3" />}
              </CommandItem>
            ))}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}
