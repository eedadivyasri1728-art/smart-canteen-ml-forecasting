import { useEffect, useRef } from 'react';
import { AlertCircle, Check, X } from 'lucide-react';

export const longDate = (value) => new Date(`${value}T00:00`).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' });

// A modal window. The native dialog element keeps focus inside and closes on Escape.
export function ConfirmDialog({ title, children, confirmLabel, cancelLabel = 'Go back', danger, busy, onConfirm, onClose }) {
  const ref = useRef(null);
  useEffect(() => { if (!ref.current.open) ref.current.showModal(); }, []);
  return <dialog ref={ref} className="dialog" aria-labelledby="dialog-title" onCancel={event => { event.preventDefault(); if (!busy) onClose(); }}>
    <h2 id="dialog-title">{title}</h2>
    <div className="dialog-body">{children}</div>
    <div className="dialog-actions">
      {cancelLabel && <button type="button" className="button button-outline" disabled={busy} autoFocus onClick={onClose}>{cancelLabel}</button>}
      <button type="button" className={`button ${danger ? 'button-danger' : 'button-dark'}`} disabled={busy} onClick={onConfirm}>{busy ? 'Just a moment…' : confirmLabel}</button>
    </div>
  </dialog>;
}

// Success messages clear themselves; errors stay until dismissed.
export function Toast({ text, error, onClose }) {
  useEffect(() => {
    if (error) return undefined;
    const timer = setTimeout(onClose, 4500);
    return () => clearTimeout(timer);
  }, [text, error, onClose]);
  return <div className={`toast ${error ? 'toast-error' : ''}`} role={error ? 'alert' : 'status'}>
    {error ? <AlertCircle size={18} /> : <Check size={18} />}<span>{text}</span>
    <button type="button" aria-label="Dismiss notification" onClick={onClose}><X size={16} /></button>
  </div>;
}
