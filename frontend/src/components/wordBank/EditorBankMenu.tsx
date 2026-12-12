import { useEffect, useRef } from 'react';
import { COLORS, popoverStyle } from '@/components/tags/tagStyles';

/** One entry of the editor's selection menu. `disabled` holds the reason shown as the tooltip. */
export interface EditorMenuItem {
  readonly key: string;
  readonly label: string;
  readonly shortcut: string;
  readonly onSelect: () => void;
  readonly disabled?: string | null;
}

interface Props {
  x: number;
  y: number;
  items: readonly EditorMenuItem[];
  onClose: () => void;
}

/**
 * The inline editor's context menu on a selection: "Add to word bank" (text selections) and "Rhymes in these
 * lines" (any selection touching lines). Marked data-keep-editor-open so using it does not save and close
 * the editor; outside click or Esc closes it.
 */
export default function EditorBankMenu({ x, y, items, onClose }: Props) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onClose();
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        onClose();
      }
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey, true);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey, true);
    };
  }, [onClose]);

  return (
    <div ref={ref} role="menu" data-keep-editor-open style={{ ...popoverStyle, position: 'fixed', left: x, top: y, padding: '4px 0', minWidth: 220 }}>
      {items.map((item, i) => {
        const disabled = item.disabled != null;
        return (
          <button
            key={item.key}
            type="button"
            role="menuitem"
            autoFocus={i === 0}
            disabled={disabled}
            title={item.disabled ?? undefined}
            // Keep the input's selection while clicking.
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => {
              item.onSelect();
              onClose();
            }}
            style={{
              display: 'flex', width: '100%', justifyContent: 'space-between', gap: 12, background: 'none', border: 'none',
              color: disabled ? COLORS.muted : COLORS.text, padding: '6px 12px', cursor: disabled ? 'default' : 'pointer', fontSize: 12, textAlign: 'left',
            }}
          >
            <span>{item.label}</span>
            <span style={{ color: COLORS.muted }}>{item.shortcut}</span>
          </button>
        );
      })}
    </div>
  );
}
