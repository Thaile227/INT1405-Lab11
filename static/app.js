'use strict';

const $ = id => document.getElementById(id);
const credentials = {'lab-demo':'orders-demo', 'lab-viewer':'orders-viewer'};
let token = '';
let busy = false;
let collection = '/api/v1/orders';
let createLink = null;
let currentId = null;

function body() {
  return {item: $('item').value, quantity: Number($('quantity').value)};
}

async function send(method, href, payload, authorised = true) {
  const headers = {};
  if (authorised && token) headers.Authorization = 'Bearer ' + token;
  if (payload !== undefined) headers['Content-Type'] = 'application/json';
  const reply = await fetch(href, {method, headers, body: payload === undefined ? undefined : JSON.stringify(payload)});
  return {code: reply.status, ok: reply.ok, data: reply.status === 204 ? null : await reply.json()};
}

function render(reply) {
  $('http-status').textContent = 'HTTP ' + reply.code;
  $('response').textContent = reply.data === null ? '' : JSON.stringify(reply.data, null, 2);
  $('links').replaceChildren();
  const names = {self:'GET lại', update:'PUT cập nhật', delete:'DELETE', pay:'Pay', cancel:'Cancel', ship:'Ship'};
  for (const [type, link] of Object.entries(reply.data?._links ?? {})) {
    if (!names[type] || reply.data.id === undefined) continue;
    const button = document.createElement('button');
    button.textContent = names[type];
    button.onclick = () => perform(async () => {
      const result = await send(link.method, link.href, type === 'update' ? body() : undefined);
      if (result.ok && type === 'delete') currentId = null;
      await refreshList();
      render(result);
    });
    $('links').append(button);
  }
}

async function refreshList() {
  const reply = await send('GET', collection);
  $('orders').replaceChildren();
  createLink = reply.data?._links?.create ?? null;
  for (const order of reply.data?.orders ?? []) {
    const button = document.createElement('button');
    button.textContent = '#' + order.id + ' · ' + order.item + ' · ' + order.state;
    button.setAttribute('aria-pressed', String(currentId === order.id));
    button.onclick = () => perform(async () => {
      const result = await send(order._links.self.method, order._links.self.href);
      currentId = order.id;
      if (result.ok) {
        $('item').value = result.data.item;
        $('quantity').value = result.data.quantity;
      }
      for (const row of $('orders').children) row.setAttribute('aria-pressed', String(row === button));
      render(result);
    });
    $('orders').append(button);
  }
  return reply;
}

async function refreshTrace() {
  const {events} = await (await fetch('/demo/trace')).json();
  $('http-trace').replaceChildren(...events.reverse().map(event => {
    const li = document.createElement('li');
    li.textContent = event.method + ' ' + event.path + ' → ' + event.status;
    if (event.status >= 400) li.className = 'http-failure';
    return li;
  }));
}

async function perform(operation) {
  if (busy) return;
  busy = true;
  try {
    await operation();
    await refreshTrace();
  } catch (err) {
    $('status').textContent = err.message;
  } finally {
    busy = false;
  }
}

$('login').onclick = () => perform(async () => {
  const username = $('account').value;
  const reply = await send('POST', '/demo/token', {username, password: credentials[username]}, false);
  if (!reply.ok) return render(reply);
  token = reply.data.access_token;
  currentId = null;
  $('status').textContent = 'Đã lấy JWT · ' + $('account').selectedOptions[0].textContent;
  render(await refreshList());
});

$('logout').onclick = () => perform(async () => {
  token = '';
  createLink = null;
  currentId = null;
  $('orders').replaceChildren();
  $('links').replaceChildren();
  $('response').textContent = '';
  $('http-status').textContent = '—';
  $('status').textContent = 'Đã bỏ JWT.';
});

$('fetch-orders').onclick = () => perform(async () => render(await refreshList()));
$('create-order').onclick = () => perform(async () => {
  const reply = await send(createLink?.method ?? 'POST', createLink?.href ?? collection, body());
  if (reply.ok) currentId = reply.data.id;
  await refreshList();
  render(reply);
});
for (const tab of document.querySelectorAll('.mobile-tabs button')) {
  tab.onclick = () => {
    document.body.dataset.view = tab.dataset.view;
    for (const button of document.querySelectorAll('.mobile-tabs button')) {
      button.classList.toggle('active', button === tab);
    }
  };
}
