import { useCallback, useEffect, useState } from 'react';
import { api } from './api.js';
import { ConfirmDialog, Toast, longDate } from './Feedback.jsx';

const CATEGORIES = ['breakfast', 'lunch', 'snack', 'beverage', 'dessert'];
const BLANK_MEAL = { name: '', category: 'lunch', price: '', description: '', is_veg: true, is_active: true };

// Loads data for a tab and reports the outcome of every change made on it.
function useAdminData(loader) {
  const [data, setData] = useState(null);
  const [message, setMessage] = useState(null);
  const [pending, setPending] = useState(null);
  const [working, setWorking] = useState(false);
  const clear = useCallback(() => setMessage(null), []);
  const reload = useCallback(() => loader().then(setData).catch(error => setMessage({ error: true, text: error.message })), [loader]);
  useEffect(() => { setData(null); reload(); }, [reload]);
  const run = async (action, success) => {
    try { await action(); setMessage({ text: success }); await reload(); return true; }
    catch (error) { setMessage({ error: true, text: error.message }); return false; }
  };
  // Asks first, then runs the change.
  const ask = (question) => setPending(question);
  const accept = async () => { setWorking(true); await run(pending.action, pending.success); setWorking(false); setPending(null); };
  const banner = <>
    {pending && <ConfirmDialog title={pending.title} confirmLabel={pending.confirmLabel} danger={pending.danger} busy={working} onConfirm={accept} onClose={() => setPending(null)}><p>{pending.text}</p></ConfirmDialog>}
    {message && <Toast text={message.text} error={message.error} onClose={clear} />}
  </>;
  return { data, setData, run, ask, banner };
}

function DatePicker({ label, value, onChange }) {
  return <label className="date-picker">{label}<input type="date" value={value} onChange={event => event.target.value && onChange(event.target.value)} /></label>;
}

function Meals() {
  const { data, run, ask, banner } = useAdminData(api.adminMeals);
  const [form, setForm] = useState(BLANK_MEAL);
  const field = (key) => ({ value: form[key], onChange: event => setForm({ ...form, [key]: event.target.value }) });
  const submit = async (event) => { event.preventDefault(); if (await run(() => api.saveMeal(form), form.id ? 'Meal updated.' : 'Meal added.')) setForm(BLANK_MEAL); };
  return <>{banner}<form className="panel stack-form admin-form" onSubmit={submit}>
    <label>Dish name<input required minLength="2" maxLength="100" {...field('name')} /></label>
    <label>Category<select {...field('category')}>{CATEGORIES.map(item => <option key={item}>{item}</option>)}</select></label>
    <label>Price (£)<input type="number" min="0" step="0.25" required {...field('price')} /></label>
    <label>Description<input maxLength="255" {...field('description')} /></label>
    <label className="check-label"><input type="checkbox" checked={form.is_veg} onChange={event => setForm({ ...form, is_veg: event.target.checked })} />Vegetarian</label>
    <div className="admin-actions"><button className="button button-dark">{form.id ? 'Save changes' : 'Add meal'}</button>{form.id && <button type="button" className="button button-quiet" onClick={() => setForm(BLANK_MEAL)}>Cancel edit</button>}</div>
  </form><div className="panel">{data?.map(meal => <div className="admin-row" key={meal.id}>
    <span className="admin-row-main"><b>{meal.name}</b><small>{meal.category} · £{Number(meal.price).toFixed(2)}{meal.is_active ? '' : ' · inactive'}</small></span>
    <button className="button button-small button-quiet" onClick={() => setForm(meal)}>Edit</button>
    <button className="button button-small button-quiet" onClick={() => ask({ title: `${meal.is_active ? 'Retire' : 'Restore'} ${meal.name}?`, text: meal.is_active ? 'It will be marked inactive. You can restore it later.' : 'It will be active again.', confirmLabel: meal.is_active ? 'Retire dish' : 'Restore dish', danger: meal.is_active, action: () => api.saveMeal({ ...meal, is_active: !meal.is_active }), success: meal.is_active ? `${meal.name} retired.` : `${meal.name} restored.` })}>{meal.is_active ? 'Retire' : 'Restore'}</button>
  </div>)}</div></>;
}

function MenuPlanner({ today }) {
  const [date, setDate] = useState(today);
  const loader = useCallback(() => api.adminMenu(date).then(result => result.items), [date]);
  const { data, setData, ask, banner } = useAdminData(loader);
  const change = (id, portions) => setData(data.map(item => item.meal_id === id ? { ...item, portions } : item));
  const submit = (event) => { event.preventDefault(); const items = data.map(({ meal_id, portions }) => ({ meal_id, portions: Number(portions) || 0 })); ask({ title: 'Save this menu?', text: `${items.filter(item => item.portions > 0).length} dishes will be on the menu for ${longDate(date)}. Students see the change straight away.`, confirmLabel: 'Save menu', action: () => api.saveMenu({ date, items }), success: `Menu for ${longDate(date)} saved.` }); };
  return <><DatePicker label="MENU FOR" value={date} onChange={setDate} />{banner}<form className="panel" onSubmit={submit}>
    <p className="muted">Set portions for each dish. Use 0 to leave a dish off the menu.</p>
    {data?.map(item => <div className="admin-row" key={item.meal_id}>
      <span className="admin-row-main"><b>{item.name}</b><small>Suggested {item.suggested} · {item.sold} already booked</small></span>
      <input className="admin-number" type="number" min="0" aria-label={`Portions of ${item.name}`} value={item.portions} onChange={event => change(item.meal_id, event.target.value)} />
    </div>)}
    <div className="admin-actions"><button type="button" className="button button-quiet" disabled={!data} onClick={() => setData(data.map(item => ({ ...item, portions: Math.max(item.suggested, item.sold) })))}>Fill with suggestions</button><button className="button button-dark" disabled={!data || date < today}>Save menu</button></div>
  </form></>;
}

function Slots() {
  const { data, setData, run, ask, banner } = useAdminData(api.adminSlots);
  const [form, setForm] = useState({ start: '', end: '', capacity: 30 });
  const field = (key) => ({ value: form[key], onChange: event => setForm({ ...form, [key]: event.target.value }) });
  return <>{banner}<form className="panel stack-form admin-form" onSubmit={event => { event.preventDefault(); run(() => api.addSlot(form), 'Pickup window added.'); }}>
    <label>Starts<input type="time" required {...field('start')} /></label><label>Ends<input type="time" required {...field('end')} /></label>
    <label>Capacity<input type="number" min="1" required {...field('capacity')} /></label>
    <div className="admin-actions"><button className="button button-dark">Add pickup window</button></div>
  </form><div className="panel">{data?.map(slot => <div className="admin-row" key={slot.id}>
    <span className="admin-row-main"><b>{slot.start} — {slot.end}</b><small>{slot.is_active ? 'Open for booking' : 'Closed'}</small></span>
    <input className="admin-number" type="number" min="1" aria-label={`Capacity ${slot.start}`} value={slot.capacity} onChange={event => setData(data.map(item => item.id === slot.id ? { ...item, capacity: event.target.value } : item))} />
    <button className="button button-small button-quiet" onClick={() => run(() => api.saveSlot(slot), 'Capacity saved.')}>Save</button>
    <button className="button button-small button-quiet" onClick={() => ask({ title: `${slot.is_active ? 'Close' : 'Reopen'} ${slot.start} – ${slot.end}?`, text: slot.is_active ? 'Students will not be able to book this pickup window.' : 'Students will be able to book this pickup window again.', confirmLabel: slot.is_active ? 'Close window' : 'Reopen window', danger: slot.is_active, action: () => api.saveSlot({ ...slot, is_active: !slot.is_active }), success: slot.is_active ? 'Window closed.' : 'Window reopened.' })}>{slot.is_active ? 'Close' : 'Reopen'}</button>
  </div>)}</div></>;
}

function Pickups({ today }) {
  const [date, setDate] = useState(today);
  const [search, setSearch] = useState('');
  const loader = useCallback(() => api.adminReservations(date), [date]);
  const { data, ask, banner } = useAdminData(loader);
  const term = search.trim().toLowerCase();
  const rows = data?.filter(row => !term || row.pickup_code.toLowerCase().includes(term) || row.student.toLowerCase().includes(term));
  return <><div className="admin-actions"><DatePicker label="PICKUP DATE" value={date} onChange={setDate} /><input className="admin-search" placeholder="Pickup code or name" aria-label="Search pickups" value={search} onChange={event => setSearch(event.target.value)} /></div>{banner}<div className="panel">
    {rows?.length === 0 && <p className="muted">No orders found.</p>}
    {rows?.map(row => <div className="admin-row" key={row.id}>
      <span className="admin-row-main"><b>{row.pickup_code} · {row.student}</b><small>{row.slot.start}–{row.slot.end} · {row.items.map(item => `${item.quantity} × ${item.name}`).join(', ')}</small></span>
      <span className={`status-pill status-${row.status}`}>{row.status}</span>
      {row.status === 'confirmed' && date <= today && <button className="button button-small button-dark" onClick={() => ask({ title: 'Mark as collected?', text: `Order ${row.pickup_code} for ${row.student}. This can’t be undone.`, confirmLabel: 'Mark collected', action: () => api.collect(row.id), success: `${row.pickup_code} marked collected.` })}>Mark collected</button>}
    </div>)}
  </div></>;
}

export const ADMIN_TABS = [['overview', 'Overview'], ['menu', 'Daily menu'], ['meals', 'Meals'], ['slots', 'Pickup windows'], ['pickups', 'Pickups']];

export function AdminSection({ tab, today }) {
  if (tab === 'menu') return <MenuPlanner today={today} />;
  if (tab === 'meals') return <Meals />;
  if (tab === 'slots') return <Slots />;
  return <Pickups today={today} />;
}
