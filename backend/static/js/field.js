// FNET field app: payments are saved on the phone first (IndexedDB), then sent to the server.
// The server ignores a payment it already has (same client_ref), so sending twice is safe.
(() => {
  const me = document.currentScript.dataset.user;
  const API = '/field/api/collections/';

  // ---------- IndexedDB queue
  const open = () => new Promise((resolve, reject) => {
    const r = indexedDB.open('fnet-field', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('queue', {keyPath: 'client_ref'});
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
  async function run(mode, fn) {
    const db = await open();
    return new Promise((resolve, reject) => {
      const t = db.transaction('queue', mode), req = fn(t.objectStore('queue'));
      t.oncomplete = () => resolve(req.result);
      t.onerror = () => reject(t.error);
    });
  }
  const save = item => run('readwrite', s => s.put(item));
  const remove = ref => run('readwrite', s => s.delete(ref));
  const mine = async () => (await run('readonly', s => s.getAll())).filter(i => i.user === me);

  // works without HTTPS too, unlike crypto.randomUUID
  const uuid4 = () => ([1e7] + -1e3 + -4e3 + -8e3 + -1e11).replace(/[018]/g,
    c => (c ^ crypto.getRandomValues(new Uint8Array(1))[0] & 15 >> c / 4).toString(16));
  const csrf = () => (document.cookie.match(/(?:^|; )csrftoken=([^;]+)/) || [])[1] || '';
  const money = v => 'GH¢' + Number(v).toLocaleString('en-GH', {minimumFractionDigits: 2, maximumFractionDigits: 2});

  // ---------- sending
  // returns {ok, data} or {invalid, error}; throws when offline, logged out or the server is down
  async function send(item) {
    const {name, user, error, ...payload} = item;
    const res = await fetch(API, {method: 'POST', credentials: 'same-origin', redirect: 'manual',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf()}, body: JSON.stringify(payload)});
    if (res.status === 200 || res.status === 201) return {ok: true, data: await res.json()};
    if ([400, 404, 422].includes(res.status)) return {invalid: true, error: (await res.json()).error};
    throw new Error(res.status === 401 || res.status === 403 || res.type === 'opaqueredirect' ? 'login' : 'server');
  }

  let syncing = false;
  async function syncAll() {
    if (syncing) return;
    syncing = true;
    let loginNeeded = false;
    try {
      for (const item of (await mine()).filter(i => !i.error)) {
        try {
          const r = await send(item);
          if (r.ok) await remove(item.client_ref);
          else await save({...item, error: r.error});
        } catch (e) { loginNeeded = e.message === 'login'; break; }
      }
    } finally { syncing = false; }
    await banner(loginNeeded);
  }

  // ---------- what the officer sees
  async function banner(loginNeeded) {
    const el = document.getElementById('sync-banner');
    if (!el) return;
    const items = await mine(), waiting = items.filter(i => !i.error), bad = items.filter(i => i.error);
    document.querySelectorAll('[data-account]').forEach(a => {
      const queued = waiting.some(i => String(i.account_id) === a.dataset.account);
      const tag = a.querySelector('[data-status]');
      if (queued && tag) { tag.textContent = 'On phone'; tag.className = 'badge badge-blue'; }
    });
    el.innerHTML = '';
    if (waiting.length) {
      const total = waiting.reduce((s, i) => s + Number(i.amount), 0);
      el.insertAdjacentHTML('beforeend', `<div class="notice notice-warn mt-4"><span>
        <b>${waiting.length} payment${waiting.length > 1 ? 's' : ''} (${money(total)}) saved on this phone.</b>
        ${loginNeeded ? 'Log in again to send them.' : 'They send by themselves when there is network. Send them before you hand in cash.'}</span></div>`);
    }
    for (const i of bad) {
      const row = document.createElement('div');
      row.className = 'notice notice-bad mt-2 block';
      row.innerHTML = `<b></b> ${money(i.amount)} could not be sent: <span></span>
        <button type="button" class="block mt-2 text-xs font-semibold underline">I have told the office. Remove from phone.</button>`;
      row.querySelector('b').textContent = i.name || 'Payment';
      row.querySelector('span').textContent = i.error;
      row.querySelector('button').onclick = async () => {
        if (confirm('Remove this payment from the phone? Only do this after the office has recorded it.')) {
          await remove(i.client_ref); banner();
        }
      };
      el.appendChild(row);
    }
  }

  // ---------- the payment form
  async function fillShell(form) {
    // offline screen: find the customer in the list saved on the phone
    const id = (location.pathname.match(/\/field\/pay\/(\d+)\//) || [])[1];
    let acc;
    try { acc = (await (await fetch('/field/accounts.json')).json()).accounts.find(a => String(a.id) === id); } catch (_) {}
    if (!acc) { document.getElementById('cust-name').textContent = 'Customer not found on this phone'; form.hidden = true; return; }
    form.dataset.accountId = acc.id;
    form.dataset.name = acc.name;
    document.getElementById('cust-initials').textContent = acc.initials;
    document.getElementById('cust-name').textContent = acc.name;
    document.getElementById('cust-meta').textContent = `${acc.product} · ${acc.account_no} · ${acc.phone}`;
    form.amount.value = Number(acc.daily).toFixed(2);
  }

  async function onPay(ev) {
    ev.preventDefault();
    const form = ev.target, button = form.querySelector('button[type=submit]'), msg = document.getElementById('pay-msg');
    const amount = Number(form.amount.value);
    if (!(amount > 0)) { msg.textContent = 'Enter an amount.'; return; }
    button.disabled = true;
    const item = {client_ref: form.client_ref.value, account_id: Number(form.dataset.accountId),
                  amount: amount.toFixed(2), method: form.method.value,
                  reference: form.reference ? form.reference.value.trim() : '', collected_at: new Date().toISOString(),
                  name: form.dataset.name, user: me};
    await save(item);  // on the phone first: nothing is lost if the network drops now
    try {
      const r = await send(item);
      if (r.ok) { await remove(item.client_ref); location.href = r.data.receipt_url; return; }
      await remove(item.client_ref);  // the server refused it: let the officer correct it
      msg.textContent = r.error;
      form.client_ref.value = uuid4();
      button.disabled = false;
    } catch (_) {
      form.hidden = true;
      document.getElementById('pay-offline').hidden = false;
      document.getElementById('pay-offline-amount').textContent = money(amount);
    }
  }

  const form = document.getElementById('pay-form');
  if (form) {
    if (!form.client_ref.value) form.client_ref.value = uuid4();
    if (form.dataset.shell) fillShell(form);
    form.addEventListener('submit', onPay);
  }

  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
  window.addEventListener('online', syncAll);
  syncAll();
})();
