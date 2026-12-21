(() => {
  const cart = new Map();
  const cartBar = document.getElementById('cart-bar');
  if (!cartBar) return;
  const total = document.getElementById('cart-total');
  const count = cartBar.querySelector('.cart-count');
  let selectedSlot = null;
  let selectedDate = null;
  const render = () => {
    const values = [...cart.values()];
    const quantity = values.reduce((sum, item) => sum + item.quantity, 0);
    total.textContent = `£${values.reduce((sum, item) => sum + item.price * item.quantity, 0).toFixed(0)}`;
    count.textContent = `${quantity} ${quantity === 1 ? 'item' : 'items'}`;
    cartBar.hidden = quantity === 0;
  };
  document.querySelectorAll('.add-button').forEach(button => button.addEventListener('click', () => {
    const id = Number(button.dataset.mealId);
    const entry = cart.get(id) || { meal_id: id, name: button.dataset.name, price: Number(button.dataset.price), quantity: 0 };
    entry.quantity = Math.min(entry.quantity + 1, 5);
    cart.set(id, entry);
    button.textContent = entry.quantity > 1 ? `✓ ${entry.quantity}` : '✓';
    render();
  }));
  document.querySelectorAll('.select-slot').forEach(button => button.addEventListener('click', () => {
    selectedSlot = Number(button.dataset.slotId);
    selectedDate = button.dataset.date;
    document.querySelectorAll('.select-slot').forEach(item => item.textContent = 'Choose →');
    button.textContent = 'Selected ✓';
    document.getElementById('reserve-button').textContent = 'Review your order →';
  }));
  const dialog = document.getElementById('confirm-dialog');
  document.getElementById('reserve-button').addEventListener('click', () => {
    if (!cart.size) return;
    if (!selectedSlot) {
      document.querySelector('.pickup-section').scrollIntoView({ behavior: 'smooth' });
      document.querySelector('.pickup-heading h2').textContent = 'Choose a pickup window first';
      return;
    }
    document.getElementById('dialog-summary').textContent = `${[...cart.values()].map(item => `${item.quantity} × ${item.name}`).join(', ')} · ${total.textContent}. Your pickup code will be ready once you confirm.`;
    dialog.showModal();
  });
  document.getElementById('confirm-reservation').addEventListener('click', async event => {
    event.preventDefault();
    const button = event.currentTarget;
    button.disabled = true;
    button.textContent = 'Saving your order…';
    try {
      const response = await fetch('/api/v1/reservations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': document.querySelector('meta[name="csrf-token"]').content },
        body: JSON.stringify({ date: selectedDate, slot_id: selectedSlot, items: [...cart.values()].map(({ meal_id, quantity }) => ({ meal_id, quantity })) })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error?.message || 'Please refresh and try again.');
      document.getElementById('dialog-summary').innerHTML = `You’re all set! Show this code when you arrive: <strong class="confirmation-code">${result.data.pickup_code}</strong>`;
      button.textContent = 'See my reservations ↗';
      button.disabled = false;
      button.onclick = () => { location.href = '/reservations'; };
    } catch (error) {
      document.getElementById('dialog-summary').textContent = error.message;
      button.disabled = false;
      button.textContent = 'Try again ↗';
    }
  });
})();
