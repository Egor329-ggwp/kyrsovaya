'use strict';
// ---------- утилиты ----------
const $ = (s) => document.querySelector(s);
let token = sessionStorage.getItem('token');
let me = null;
let currentTab = null;

// Создание DOM-элементов. Строки добавляются как текстовые узлы -> защита от XSS.
function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  for (const kid of kids.flat()) { if (kid != null) e.append(kid); }
  return e;
}
const money = (v, cur = '') => Number(v).toLocaleString('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + (cur ? ' ' + cur : '');
const dt = (s) => new Date(s).toLocaleString('ru-RU');
const badge = (s) => el('span', { class: 'badge ' + s }, ({ active: 'активен', closed: 'закрыт', pending: 'на рассмотрении', approved: 'одобрена', rejected: 'отклонена', cancelled: 'отозвана', approve: 'рекомендуется одобрить', reject: 'рекомендуется отклонить' })[s] || s);
const ROLE = { client: 'клиент', employee: 'сотрудник', admin: 'администратор' };
const TYPE = { transfer: 'Перевод', deposit: 'Пополнение', withdrawal: 'Снятие', loan: 'Выдача кредита' };

function notify(text, ok = false) {
  const box = $('#msg');
  box.replaceChildren(text ? el('div', { class: ok ? 'ok' : 'err' }, text) : '');
  if (text) setTimeout(() => box.replaceChildren(), 6000);
}

function errText(data) {
  const d = data && data.detail;
  if (Array.isArray(d)) return d.map((x) => (x.loc ? x.loc.slice(1).join('.') + ': ' : '') + x.msg).join('; ');
  return d || 'Ошибка запроса';
}

async function api(path, method = 'GET', body) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;
  const r = await fetch('/api' + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    if (r.status === 401 && token) { logout(); }
    throw new Error(errText(data));
  }
  return data;
}

// обёртка: показывает ошибку, не роняя интерфейс
const safe = (fn) => async (...a) => { try { await fn(...a); } catch (e) { notify(e.message); } };
const formData = (form) => Object.fromEntries(new FormData(form).entries());

// ---------- авторизация ----------
function setSession(data) {
  token = data.access_token; me = data.user;
  sessionStorage.setItem('token', token);
  showApp();
}
function logout() {
  token = null; me = null; sessionStorage.removeItem('token');
  $('#auth').hidden = false; $('#content').hidden = true; $('#nav').hidden = true; $('#userbox').hidden = true;
}

$('#login-form').addEventListener('submit', safe(async (e) => {
  e.preventDefault();
  setSession(await api('/auth/login', 'POST', formData(e.target)));
}));
$('#register-form').addEventListener('submit', safe(async (e) => {
  e.preventDefault();
  const d = formData(e.target); if (!d.phone) delete d.phone;
  setSession(await api('/auth/register', 'POST', d));
  notify('Регистрация выполнена', true);
}));
$('#logout').addEventListener('click', logout);

// ---------- каркас приложения ----------
function tabsFor(role) {
  const t = [['accounts', 'Счета'], ['transfer', 'Перевод'], ['history', 'История'], ['loans', 'Кредиты']];
  if (role !== 'client') t.push(['queue', 'Заявки'], ['cash', 'Касса'], ['stats', 'Статистика']);
  if (role === 'admin') t.push(['users', 'Пользователи'], ['audit', 'Аудит']);
  return t;
}

function showApp() {
  $('#auth').hidden = true; $('#content').hidden = false; $('#nav').hidden = false; $('#userbox').hidden = false;
  $('#whoami').textContent = `${me.full_name} (${ROLE[me.role]})`;
  const nav = $('#nav');
  nav.replaceChildren(...tabsFor(me.role).map(([id, label]) =>
    el('button', { 'data-tab': id, onclick: () => openTab(id) }, label)));
  openTab('accounts');
}

const views = {};
async function openTab(id) {
  currentTab = id;
  document.querySelectorAll('#nav button').forEach((b) => b.classList.toggle('active', b.dataset.tab === id));
  try { $('#content').replaceChildren(await views[id]()); } catch (e) { notify(e.message); }
}
const refresh = () => openTab(currentTab);

function table(headers, rows, numCols = []) {
  return el('table', {},
    el('thead', {}, el('tr', {}, headers.map((h, i) => el('th', { class: numCols.includes(i) ? 'num' : '' }, h)))),
    el('tbody', {}, rows.length ? rows : el('tr', {}, el('td', { colspan: headers.length, class: 'muted' }, 'Нет данных'))));
}
const input = (name, label, attrs = {}) => el('label', {}, label, el('input', { name, ...attrs }));

// ---------- клиент ----------
views.accounts = async () => {
  const accounts = await api('/accounts');
  const rows = accounts.map((a) => el('tr', {},
    el('td', {}, a.number), el('td', {}, a.currency), el('td', { class: 'num' }, money(a.balance)), el('td', {}, badge(a.status)),
    el('td', {}, a.status === 'active' ? el('button', { class: 'small danger', onclick: safe(async () => {
      if (!confirm('Закрыть счёт ' + a.number + '?')) return;
      await api('/accounts/' + a.id, 'DELETE'); notify('Счёт закрыт', true); refresh();
    }) }, 'Закрыть') : '')));
  const cur = el('select', { name: 'currency' }, ['RUB', 'USD', 'EUR'].map((c) => el('option', { value: c }, c)));
  const form = el('form', { class: 'row', onsubmit: safe(async (e) => {
    e.preventDefault(); await api('/accounts', 'POST', formData(e.target)); notify('Счёт открыт', true); refresh();
  }) }, cur, el('button', {}, 'Открыть счёт'));
  return el('div', {}, el('section', { class: 'card' }, el('h2', {}, 'Мои счета'), table(['Номер', 'Валюта', 'Баланс', 'Статус', ''], rows, [2])),
    el('section', { class: 'card' }, el('h3', {}, 'Открыть новый счёт'), form));
};

views.transfer = async () => {
  const accounts = (await api('/accounts')).filter((a) => a.status === 'active');
  const sel = el('select', { name: 'from_account_id', required: true }, accounts.map((a) => el('option', { value: a.id }, `${a.number} — ${money(a.balance)} ${a.currency}`)));
  const form = el('form', { onsubmit: safe(async (e) => {
    e.preventDefault();
    const d = formData(e.target); d.from_account_id = Number(d.from_account_id);
    if (!d.description) delete d.description;
    await api('/transfers', 'POST', d); notify('Перевод выполнен', true); e.target.reset(); 
  }) },
    el('label', {}, 'Со счёта', sel),
    input('to_account_number', 'Номер счёта получателя (20 цифр)', { required: true, pattern: '\\d{20}', maxlength: 20 }),
    input('amount', 'Сумма', { type: 'number', step: '0.01', min: '0.01', required: true }),
    input('description', 'Назначение платежа', { maxlength: 255 }),
    el('button', {}, 'Перевести'));
  return el('section', { class: 'card' }, el('h2', {}, 'Перевод между счетами'), form);
};

views.history = async () => {
  const txs = await api('/transactions?limit=100');
  const rows = txs.map((t) => el('tr', {}, el('td', {}, dt(t.created_at)), el('td', {}, TYPE[t.type] || t.type),
    el('td', {}, t.from_number || '—'), el('td', {}, t.to_number || '—'), el('td', { class: 'num' }, money(t.amount)), el('td', {}, t.description || '')));
  return el('section', { class: 'card' }, el('h2', {}, 'История операций'), table(['Дата', 'Тип', 'Откуда', 'Куда', 'Сумма', 'Описание'], rows, [4]));
};

views.loans = async () => {
  const [loans, accounts] = await Promise.all([api('/loans'), api('/accounts')]);
  const active = accounts.filter((a) => a.status === 'active');
  const rows = loans.map((l) => el('tr', {}, el('td', {}, '№' + l.id), el('td', { class: 'num' }, money(l.amount)), el('td', {}, l.term_months + ' мес.'),
    el('td', { class: 'num' }, money(l.monthly_payment)), el('td', {}, badge(l.status)), el('td', {}, l.comment || ''),
    el('td', {}, l.status === 'pending' ? el('button', { class: 'small secondary', onclick: safe(async () => { await api('/loans/' + l.id, 'DELETE'); refresh(); }) }, 'Отозвать') : '')));
  const form = el('form', { onsubmit: safe(async (e) => {
    e.preventDefault();
    const d = formData(e.target);
    ['account_id', 'term_months'].forEach((k) => d[k] = Number(d[k]));
    if (!d.purpose) delete d.purpose;
    const res = await api('/loans', 'POST', d); notify('Заявка подана. Ежемесячный платёж: ' + money(res.monthly_payment), true); refresh();
  }) },
    el('label', {}, 'Счёт зачисления', el('select', { name: 'account_id', required: true }, active.map((a) => el('option', { value: a.id }, `${a.number} (${a.currency})`)))),
    input('amount', 'Сумма кредита', { type: 'number', step: '0.01', min: '1000', max: '10000000', required: true }),
    input('term_months', 'Срок (мес., 3–120)', { type: 'number', min: '3', max: '120', required: true }),
    input('monthly_income', 'Ежемесячный доход', { type: 'number', step: '0.01', min: '0.01', required: true }),
    input('purpose', 'Цель кредита', { maxlength: 255 }), el('button', {}, 'Подать заявку'));
  return el('div', {}, el('section', { class: 'card' }, el('h2', {}, 'Мои кредитные заявки'), table(['№', 'Сумма', 'Срок', 'Платёж/мес', 'Статус', 'Комментарий', ''], rows, [1, 3])),
    el('section', { class: 'card' }, el('h3', {}, 'Новая заявка'), form));
};

// ---------- сотрудник ----------
views.queue = async () => {
  const loans = await api('/loans?status=pending');
  const decide = (l, decision) => safe(async () => {
    const comment = prompt('Комментарий к решению (необязательно):') || null;
    await api(`/loans/${l.id}/decision`, 'PATCH', { decision, comment }); notify('Решение сохранено', true); refresh();
  });
  const rows = loans.map((l) => el('tr', {}, el('td', {}, '№' + l.id), el('td', {}, l.applicant), el('td', { class: 'num' }, money(l.amount)),
    el('td', {}, l.term_months + ' мес.'), el('td', { class: 'num' }, money(l.monthly_payment)), el('td', { class: 'num' }, money(l.monthly_income)),
    el('td', {}, badge(l.recommendation)),
    el('td', { class: 'row' }, el('button', { class: 'small', onclick: decide(l, 'approved') }, 'Одобрить'), el('button', { class: 'small danger', onclick: decide(l, 'rejected') }, 'Отклонить'))));
  return el('section', { class: 'card' }, el('h2', {}, 'Очередь кредитных заявок'),
    table(['№', 'Клиент', 'Сумма', 'Срок', 'Платёж', 'Доход', 'Авто-рекомендация', ''], rows, [2, 4, 5]));
};

views.cash = async () => {
  const holder = el('div', {});
  const search = el('form', { class: 'row', onsubmit: safe(async (e) => {
    e.preventDefault();
    const q = encodeURIComponent(formData(e.target).q || '');
    const accs = await api('/admin/accounts?q=' + q);
    const op = (a, kind) => safe(async () => {
      const raw = prompt(`Сумма (${a.currency}):`); if (!raw) return;
      await api(`/admin/accounts/${a.id}/${kind}`, 'POST', { amount: raw.replace(',', '.') });
      notify('Операция выполнена', true); e.target.requestSubmit();
    });
    holder.replaceChildren(table(['Счёт', 'Владелец', 'Баланс', 'Статус', ''], accs.map((a) => el('tr', {},
      el('td', {}, a.number), el('td', {}, `${a.owner_name} (${a.owner_email})`), el('td', { class: 'num' }, money(a.balance, a.currency)), el('td', {}, badge(a.status)),
      el('td', { class: 'row' }, a.status === 'active' ? [el('button', { class: 'small', onclick: op(a, 'deposit') }, 'Внести'), el('button', { class: 'small secondary', onclick: op(a, 'withdraw') }, 'Выдать')] : ''))), [2]));
  }) }, el('input', { name: 'q', placeholder: 'Номер счёта, ФИО или email', maxlength: 100 }), el('button', {}, 'Найти'));
  return el('section', { class: 'card' }, el('h2', {}, 'Кассовые операции'), search, holder);
};

views.stats = async () => {
  const s = await api('/admin/stats');
  const stat = (label, v) => el('div', { class: 'stat' }, el('b', {}, v), label);
  return el('section', { class: 'card' }, el('h2', {}, 'Статистика банка'), el('div', { class: 'grid-stats' },
    stat('Пользователей', s.users_total), stat('Клиентов', s.clients_total), stat('Активных счетов', s.accounts_active),
    stat('Остатки в RUB', money(s.total_balance_rub)), stat('Операций всего', s.transactions_total), stat('Операций за 24 ч', s.transactions_24h),
    stat('Заявок на рассмотрении', s.loans_by_status.pending), stat('Одобрено', s.loans_by_status.approved), stat('Отклонено', s.loans_by_status.rejected)));
};

// ---------- администратор ----------
views.users = async () => {
  const users = await api('/admin/users?limit=200');
  const rows = users.map((u) => {
    const sel = el('select', { disabled: u.id === me.id, onchange: safe(async (e) => { await api('/admin/users/' + u.id, 'PATCH', { role: e.target.value }); notify('Роль изменена', true); }) },
      Object.entries(ROLE).map(([v, l]) => el('option', { value: v, selected: v === u.role }, l)));
    const toggle = u.id === me.id ? '' : el('button', { class: 'small ' + (u.is_active ? 'danger' : ''), onclick: safe(async () => {
      await api('/admin/users/' + u.id, 'PATCH', { is_active: !u.is_active }); refresh(); }) }, u.is_active ? 'Заблокировать' : 'Разблокировать');
    return el('tr', {}, el('td', {}, u.id), el('td', {}, u.full_name), el('td', {}, u.email), el('td', {}, sel), el('td', {}, badge(u.is_active ? 'active' : 'closed')), el('td', {}, toggle));
  });
  return el('section', { class: 'card' }, el('h2', {}, 'Пользователи'), table(['ID', 'ФИО', 'Email', 'Роль', 'Статус', ''], rows));
};

views.audit = async () => {
  const log = await api('/admin/audit?limit=200');
  return el('section', { class: 'card' }, el('h2', {}, 'Журнал аудита'),
    table(['Время', 'Пользователь', 'Действие', 'Детали'], log.map((a) => el('tr', {}, el('td', {}, dt(a.created_at)), el('td', {}, a.user_id ?? '—'), el('td', {}, a.action), el('td', {}, a.details || '')))));
};

// ---------- старт ----------
(async () => {
  if (!token) return;
  try { me = await api('/auth/me'); showApp(); } catch { logout(); }
})();
