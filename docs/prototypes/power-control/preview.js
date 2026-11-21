'use strict';

const paths = {
  devices: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8m-4-4v4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  activity: '<path d="M2 12h5l3-7 4 14 3-7h5"/>',
  settings: '<path d="M4 7h16M4 17h16M9 4v6m6 4v6"/>',
  add: '<path d="M12 5v14m-7-7h14"/>',
  arrow: '<path d="m9 6 6 6-6 6"/>',
  back: '<path d="m14 6-6 6 6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.1M4 12h.1M4 18h.1"/>',
  map: '<circle cx="12" cy="5" r="2"/><circle cx="5" cy="18" r="2"/><circle cx="19" cy="18" r="2"/><path d="M12 7v5m0 0H5v4m7-4h7v4"/>',
  power: '<path d="M12 3v9m5-6a8 8 0 1 1-10 0"/>',
  restart: '<path d="M20 7v5h-5m5 0a8 8 0 1 0-2 5"/>',
  sleep: '<path d="M20 14A8.8 8.8 0 0 1 10 4a8.6 8.6 0 1 0 10 10Z"/>',
  wake: '<path d="m13 3-8 11h6l-1 7 9-12h-6z"/>',
  refresh: '<path d="M20 4v6h-6M4 20v-6h6M5 10a7 7 0 0 1 12-4l3 4M4 14l3 4a7 7 0 0 0 12-4"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  terminal: '<path d="m4 6 6 6-6 6m9 0h7"/>',
  lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 1 1 8 0v3"/>',
  bell: '<path d="M6 9a6 6 0 0 1 12 0v4l2 3H4l2-3zM10 20h4"/>',
};

function icon(name) {
  return `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${paths[name]}</svg>`;
}

const devices = {
  server: { name: 'Home server', os: 'Debian', mark: 'debian', group: 'Home lab', kind: 'Controller', status: 'Online', uptime: '4d 6h', seen: 'Just now' },
  laptop: { name: 'Studio laptop', os: 'Arch Linux', mark: 'arch', group: 'Home lab', kind: 'Computer', status: 'Sleeping', uptime: '—', seen: '12 min ago' },
  desktop: { name: 'Gaming PC', os: 'Windows', mark: 'windows11', group: 'Personal', kind: 'Computer', status: 'Offline', uptime: '—', seen: 'Yesterday' },
};

const destinations = [
  ['devices', 'Devices', 'devices'], ['automations', 'Automations', 'clock'],
  ['activity', 'Activity', 'activity'], ['settings', 'Settings', 'settings'],
];

const schedules = [
  { id: 'night', action: 'Shut down', device: 'laptop', name: 'Nightly shutdown', time: '23:00', days: 'Every day', enabled: true },
  { id: 'morning', action: 'Wake', device: 'server', name: 'Morning boot', time: '07:30', days: 'Weekdays', enabled: true },
];

const events = [
  { name: 'Shutdown queued', device: 'server', time: 'Today, 18:30', status: 'Unconfirmed', tone: 'unconfirmed', icon: 'power' },
  { name: 'Wake requested', device: 'laptop', time: 'Today, 08:03', status: 'Confirmed', tone: 'online', icon: 'wake' },
  { name: 'Schedule saved', device: 'server', time: 'Yesterday, 19:10', status: 'Saved', tone: 'online', icon: 'clock' },
  { name: 'Wake requested', device: 'desktop', time: 'Yesterday, 14:28', status: 'Failed', tone: 'failed', icon: 'wake' },
];

const main = document.querySelector('main');
const dialog = document.querySelector('dialog');
const announcement = document.querySelector('#announcement');
let layout = 'list';
let group = '';
let deviceId = 'server';
let eventFilter = '';
let reduced = false;
let restoreFocus = null;

function status(label, tone = label.toLowerCase()) {
  return `<span class="status ${tone}"><span class="dot" aria-hidden="true"></span>${label}</span>`;
}

function osMark(device) {
  return `<span class="os"><img src="assets/${device.mark}.svg" alt=""></span>`;
}

function action(label, id, glyph, variant = '') {
  return `<button type="button" class="btn ${variant}" data-action="${id}">${glyph ? icon(glyph) : ''}${label}</button>`;
}

function iconAction(label, id, glyph) {
  return `<button type="button" class="btn icon ghost" data-action="${id}" aria-label="${label}" title="${label}">${icon(glyph)}</button>`;
}

function mountNavigation(active) {
  const links = destinations.map(([id, label, symbol]) =>
    `<a href="#${id}" class="nav-link"${id === active ? ' aria-current="page"' : ''}>${icon(symbol)}<span>${label}</span></a>`).join('');
  document.querySelector('#sidebar-nav').innerHTML = links;
  document.querySelector('#dock-nav').innerHTML = links;
}

function header(title, description, control = '', css = '') {
  return `<header class="page-head ${css}"><div><h1 tabindex="-1">${title}</h1>${description ? `<p class="muted">${description}</p>` : ''}</div>${control}</header>`;
}

function deviceRow(id) {
  const device = devices[id];
  return `<a class="row" href="#devices/${id}"${id === deviceId ? ' aria-current="location"' : ''}>
    ${osMark(device)}<span class="row-copy"><strong>${device.name}</strong><small>${device.os} · ${device.kind}</small></span>
    ${status(device.status)}${icon('arrow')}
  </a>`;
}

function topology(ids) {
  const managed = ids.filter(id => id !== 'server');
  return `<div class="surface topology">
    <div class="row"><span class="os">${icon('devices')}</span><strong>This app</strong></div>
    <div class="node-connector" aria-hidden="true"></div>
    ${deviceRow('server')}
    ${managed.length ? `<div class="node-branches">${managed.map(deviceRow).join('')}</div>` : ''}
  </div>`;
}

function selectedDetails(device) {
  return `<article class="surface detail" aria-labelledby="device-title">
    <div class="hero"><div class="hero-top">${osMark(device)}${iconAction('Device options', 'device-options', 'settings')}</div>
      <h2 id="device-title" tabindex="-1">${device.name}</h2><p class="muted">${device.os} · ${device.kind}</p>${status(device.status)}
      <div class="hero-actions">${action('Power actions', 'power', 'power', 'primary')}${iconAction('Refresh device status', 'refresh', 'refresh')}</div>
    </div>
    <div class="detail-content">
      <dl class="facts"><div><dt>Uptime</dt><dd>${device.uptime}</dd></div><div><dt>Last seen</dt><dd id="last-seen">${device.seen}</dd></div></dl>
      <section class="detail-section"><div class="section-head"><h3>Schedules</h3><a class="btn ghost" href="#automations">Manage ${icon('arrow')}</a></div>
        ${schedules.filter(schedule => schedule.device === deviceId).map(schedule => `<button class="row" data-action="schedule:${schedule.id}">${icon('clock')}<span class="row-copy"><strong>${schedule.name}</strong><small>${schedule.enabled ? `${schedule.days} · ${schedule.time}` : 'Paused'}</small></span>${icon('arrow')}</button>`).join('') || '<p class="muted">No schedules.</p>'}
      </section>
      <section class="detail-section"><div class="section-head"><h3>Recent activity</h3><a class="btn ghost" href="#activity/${deviceId}">View all ${icon('arrow')}</a></div>
        ${events.filter(event => event.device === deviceId).slice(0, 2).map(eventRow).join('') || '<p class="muted">No activity yet.</p>'}
      </section>
    </div>
  </article>`;
}

function devicesPage(hasDetail) {
  const online = Object.values(devices).filter(device => device.status === 'Online').length;
  const ids = Object.keys(devices).filter(id => !group || devices[id].group === group);
  const list = layout === 'map'
    ? topology(ids)
    : ['Home lab', 'Personal'].map(name => {
      const rows = ids.filter(id => devices[id].group === name).map(deviceRow).join('');
      return rows ? `<section aria-label="${name}"><h2 class="group-label">${name}</h2><div class="surface device-group">${rows}</div></section>` : '';
    }).join('');

  return `${header('Devices', `${Object.keys(devices).length} devices · ${online} online`, action('Add device', 'add', 'add', 'primary'), hasDetail ? 'detail-head' : '')}
    ${hasDetail ? `<a href="#devices" class="btn ghost back-mobile">${icon('back')} Devices</a>` : ''}
    <div class="workspace"${hasDetail ? ' data-detail' : ''}>
      <div class="device-stack">
        <div class="list-tools">
          <div class="segmented" role="group" aria-label="Device view">${['list', 'map'].map(id => `<button class="segment" data-action="view:${id}" aria-pressed="${layout === id}">${icon(id)}${id === 'list' ? 'List' : 'Map'}</button>`).join('')}</div>
          <select class="select" id="groups" aria-label="Device group">
            ${['', 'Home lab', 'Personal'].map(name => `<option value="${name}"${name === group ? ' selected' : ''}>${name || 'All groups'}</option>`).join('')}
          </select>
        </div>
        ${list}
      </div>
      ${selectedDetails(devices[deviceId])}
    </div>`;
}

function eventRow(event) {
  return `<div class="event-row"><span class="event-icon">${icon(event.icon)}</span>
    <div class="event-copy"><strong>${event.name}</strong><small>${devices[event.device].name} · ${event.time}</small></div>
    ${status(event.status, event.tone)}</div>`;
}

function activityPage() {
  const shown = events.filter(event => !eventFilter || event.device === eventFilter);
  return `<div class="pane">${header('Activity', 'Power commands and schedule changes')}
    <div class="list-tools"><select class="select" id="events-filter" aria-label="Filter activity by device">
      <option value="">All devices</option>
      ${Object.entries(devices).map(([id, device]) => `<option value="${id}"${id === eventFilter ? ' selected' : ''}>${device.name}</option>`).join('')}
    </select></div>
    <section class="surface content-card" aria-label="Activity history">${shown.map(eventRow).join('') || '<p class="notice">No events for this device.</p>'}</section></div>`;
}

function automationPage() {
  return `<div class="pane">${header('Automations', 'Recurring wake and shutdown', action('New schedule', 'schedule:new', 'add', 'primary'))}
    <section class="surface content-card" aria-label="Recurring schedules">
      ${schedules.map(schedule => `<button class="row" data-action="schedule:${schedule.id}">${icon('clock')}<span class="row-copy"><strong>${schedule.name}</strong><small>${devices[schedule.device].name} · ${schedule.days} · ${schedule.time}</small></span>${status(schedule.enabled ? 'On' : 'Paused', schedule.enabled ? 'online' : 'neutral')}${icon('arrow')}</button>`).join('')}
    </section></div>`;
}

function switchControl(label, id, checked) {
  return `<button class="switch" type="button" data-action="${id}" role="switch" aria-label="${label}" aria-checked="${checked}"><span class="track" aria-hidden="true"></span></button>`;
}

function settingsPage() {
  return `<div class="pane">${header('Settings', '')}
    <section class="settings-section"><h2>Access</h2><div class="surface content-card">
      <button class="row" data-action="account">${icon('lock')}<span class="row-copy"><strong>Account & access</strong><small>Manage paired devices</small></span>${icon('arrow')}</button>
      <button class="row" data-action="notifications">${icon('bell')}<span class="row-copy"><strong>Notifications</strong><small>Delivery and test alerts</small></span>${icon('arrow')}</button>
    </div></section>
    <section class="settings-section"><h2>Appearance</h2><div class="surface content-card">
      <div class="row"><span class="row-copy"><strong>Light theme</strong></span>${switchControl('Light theme', 'theme', document.documentElement.dataset.theme === 'light')}</div>
      <div class="row"><span class="row-copy"><strong>Reduce motion</strong></span>${switchControl('Reduce motion', 'reduce', reduced)}</div>
    </div></section>
    <section class="settings-section"><h2>Advanced</h2><div class="surface content-card">
      <button class="row" data-action="terminal">${icon('terminal')}<span class="row-copy"><strong>Terminal</strong><small>Existing SSH workspace</small></span>${icon('arrow')}</button>
    </div></section>
  </div>`;
}

function render(focus = false) {
  const [route, id] = location.hash.slice(1).split('/');
  const active = destinations.some(([item]) => item === route) ? route : 'devices';
  const hasDetail = active === 'devices' && Object.hasOwn(devices, id);
  if (hasDetail) deviceId = id;
  if (focus && active === 'activity') eventFilter = Object.hasOwn(devices, id) ? id : '';
  const page = { activity: activityPage, automations: automationPage, settings: settingsPage, devices: () => devicesPage(hasDetail) };
  mountNavigation(active);
  main.innerHTML = `<div class="mobile-preview"><div class="brand"><img src="../../../assets/images/power-control-mark.svg" alt="Power Control" width="20" height="20"></div><span>Design preview</span></div><div data-view>${page[active]()}</div>`;
  if (focus) {
    window.scrollTo(0, 0);
    const title = hasDetail && matchMedia('(max-width:760px)').matches ? main.querySelector('#device-title') : main.querySelector('h1');
    title?.focus({ preventScroll: true });
  }
}

function openPanel(title, content, { trigger, anchored = false, alert = false, dismiss = true } = {}) {
  if (!dialog.open) restoreFocus = trigger ?? document.activeElement;
  dialog.toggleAttribute('data-anchored', anchored);
  dialog.toggleAttribute('data-dismiss', dismiss);
  dialog.innerHTML = `<div class="panel"><div class="panel-head"><h2 id="panel-title">${title}</h2>${dismiss ? iconAction('Close', 'close', 'close') : ''}</div>${content}</div>`;
  if (alert) {
    dialog.setAttribute('role', 'alertdialog');
    dialog.setAttribute('aria-describedby', 'panel-consequence');
  } else {
    dialog.removeAttribute('role');
    dialog.removeAttribute('aria-describedby');
  }
  dialog.style.left = '';
  dialog.style.top = '';
  if (!dialog.open) dialog.showModal();
  if (anchored && matchMedia('(min-width:761px)').matches) {
    const rect = trigger.getBoundingClientRect();
    dialog.style.left = `${Math.max(16, Math.min(rect.left, innerWidth - dialog.offsetWidth - 16))}px`;
    dialog.style.top = `${Math.max(16, Math.min(rect.bottom + 7, innerHeight - dialog.offsetHeight - 16))}px`;
  }
  (dialog.querySelector('[data-action="cancel"], input, .row:not([aria-disabled=true])') ?? dialog.querySelector('button'))?.focus();
}

function powerMenu(trigger) {
  const device = devices[deviceId];
  const canShutdown = device.status === 'Online';
  const canWake = deviceId === 'laptop';
  const items = [
    ['wake', 'Wake', canWake ? 'Send through Home server' : deviceId === 'server' ? 'Home server has no configured wake relay' : 'Wake relay required', canWake && !canShutdown],
    ['restart', 'Restart', 'Unsupported by this controller', false],
    ['sleep', 'Sleep', 'Unsupported by this controller', false],
    ['power', 'Shut down', canShutdown ? 'Ends active sessions' : 'Requires the device to be reachable', canShutdown],
  ];
  openPanel('Power actions', items.map(([symbol, label, reason, enabled]) => `<button class="row" data-action="power:${symbol}"${enabled ? '' : ' aria-disabled="true"'}>${icon(symbol)}<span class="row-copy"><strong${symbol === 'power' && enabled ? ' class="problem"' : ''}>${label}</strong><small>${reason}</small></span></button>`).join(''), { trigger, anchored: true });
}

function confirmPower(operation) {
  const device = devices[deviceId];
  const shutdown = operation === 'power';
  const verb = shutdown ? 'Shut down' : 'Wake';
  const consequence = shutdown ? 'Active sessions will end. Unsaved work could be lost.' : 'Home server will send the wake request. The laptop may take a moment to reconnect.';
  openPanel(`${verb} ${device.name}?`, `<p id="panel-consequence">${consequence}</p><div class="panel-footer">${action('Cancel', 'cancel', '', 'ghost')}${action(verb, `simulate:${operation}`, operation, shutdown ? 'danger' : 'primary')}</div>`, { alert: shutdown, dismiss: false });
}

function editSchedule(id, trigger) {
  const item = schedules.find(schedule => schedule.id === id);
  const name = item?.name ?? 'New schedule';
  openPanel(name, `<form id="schedule-form" data-id="${id}">
    <label>Device<select name="device">${Object.entries(devices).map(([key, device]) => `<option value="${key}"${key === item?.device ? ' selected' : ''}>${device.name}</option>`).join('')}</select></label>
    <label>Action<select name="action"><option>Shut down</option><option${item?.action === 'Wake' ? ' selected' : ''}>Wake</option></select></label>
    <label>Time on device<input name="time" type="time" value="${item?.time ?? '22:00'}" required></label>
    <label>Repeat<select name="days"><option>Every day</option><option${item?.days === 'Weekdays' ? ' selected' : ''}>Weekdays</option></select></label>
    <div class="row"><strong>Enabled</strong>${switchControl('Schedule enabled', 'schedule-enabled', item?.enabled ?? true)}</div>
    <div class="panel-footer">${action('Cancel', 'cancel', '', 'ghost')}<button type="submit" class="btn primary">Save schedule</button></div>
  </form>`, { trigger });
}

const info = {
  terminal: ['Terminal', 'In the app, this opens the existing SSH workspace for a configured device.'],
  account: ['Account & access', 'Sign in, manage controller profiles, and revoke paired clients here.'],
  notifications: ['Notifications', 'Choose Normal, ntfy, or Off, then send a test alert.'],
};

document.addEventListener('click', event => {
  const button = event.target.closest('[data-action]');
  if (!button || button.getAttribute('aria-disabled') === 'true') return;
  const [id, argument] = button.dataset.action.split(':');
  switch (id) {
    case 'close':
    case 'cancel':
      dialog.close();
      break;
    case 'view':
      layout = argument;
      render();
      main.querySelector(`[data-action="view:${layout}"]`).focus();
      break;
    case 'power':
      if (argument) confirmPower(argument);
      else powerMenu(button);
      break;
    case 'simulate': {
      const shutdown = argument === 'power';
      events.unshift({ name: shutdown ? 'Shutdown requested' : 'Wake requested', device: deviceId, time: 'Just now', status: 'Unconfirmed', tone: 'unconfirmed', icon: argument });
      openPanel('Outcome unconfirmed', `<p>Simulated command. Check the device’s status before trying again.</p><div class="panel-footer"><a class="btn primary" href="#activity/${deviceId}">View activity</a></div>`);
      render();
      restoreFocus = main.querySelector('[data-action="power"]');
      announcement.textContent = 'Simulated command outcome unconfirmed.';
      break;
    }
    case 'refresh':
      document.querySelector('#last-seen').textContent = devices[deviceId].seen;
      announcement.textContent = `Sample status refreshed for ${devices[deviceId].name}. ${devices[deviceId].status}.`;
      break;
    case 'theme':
      document.documentElement.dataset.theme = document.documentElement.dataset.theme === 'light' ? '' : 'light';
      button.setAttribute('aria-checked', document.documentElement.dataset.theme === 'light');
      break;
    case 'reduce':
      reduced = !reduced;
      document.documentElement.toggleAttribute('data-reduced', reduced);
      button.setAttribute('aria-checked', reduced);
      break;
    case 'schedule':
      editSchedule(argument, button);
      break;
    case 'schedule-enabled':
      button.setAttribute('aria-checked', button.getAttribute('aria-checked') !== 'true');
      break;
    case 'add':
      openPanel('Add a device', `<p>Choose how this device will connect.</p><button class="row" data-action="enroll:controller">${icon('lock')}<span class="row-copy"><strong>Connect a controller</strong><small>Use its private address and pairing code</small></span>${icon('arrow')}</button><button class="row" data-action="enroll:managed">${icon('devices')}<span class="row-copy"><strong>Add a managed device</strong><small>Choose a device configured on a controller</small></span>${icon('arrow')}</button>`, { trigger: button });
      break;
    case 'enroll': {
      const controller = argument === 'controller';
      openPanel(controller ? 'Connect a controller' : 'Add a managed device', `<p>${controller ? 'Enter the private HTTPS address and a fresh pairing code in the connected app.' : 'Select a paired controller, then choose one of its configured devices.'}</p><div class="panel-footer">${action('Done', 'close')}</div>`);
      break;
    }
    case 'device-options':
      openPanel('Device options', `<button class="row" data-action="terminal">${icon('terminal')}<span class="row-copy"><strong>Open Terminal</strong><small>Advanced</small></span>${icon('arrow')}</button><button class="row" data-action="device-setup">${icon('settings')}<span class="row-copy"><strong>Device settings</strong><small>Name, connectivity, and access</small></span>${icon('arrow')}</button>`, { trigger: button, anchored: true });
      break;
    case 'device-setup':
      openPanel('Device settings', `<p>In the app, edit the device name and connection or review access before removing the device.</p><div class="panel-footer">${action('Done', 'close')}</div>`);
      break;
    default:
      if (Object.hasOwn(info, id)) {
        const [title, description] = info[id];
        openPanel(title, `<p>${description}</p><div class="panel-footer">${action('Done', 'close')}</div>`, { trigger: button });
      }
  }
});

document.addEventListener('change', event => {
  if (event.target.id === 'groups') {
    group = event.target.value;
    if (group && devices[deviceId].group !== group) {
      deviceId = Object.keys(devices).find(id => devices[id].group === group);
    }
    render();
    main.querySelector('#groups').focus();
  }
  if (event.target.id === 'events-filter') {
    eventFilter = event.target.value;
    render();
    main.querySelector('#events-filter').focus();
  }
});

dialog.addEventListener('submit', event => {
  event.preventDefault();
  const form = event.target;
  const fields = new FormData(form);
  const id = form.dataset.id;
  const item = schedules.find(schedule => schedule.id === id);
  const details = {
    device: fields.get('device'), action: fields.get('action'), time: fields.get('time'), days: fields.get('days'),
    enabled: form.querySelector('[role="switch"]').getAttribute('aria-checked') === 'true',
  };
  if (!Object.hasOwn(devices, details.device) || !['Shut down', 'Wake'].includes(details.action)
      || !/^\d{2}:\d{2}$/.test(details.time) || !['Every day', 'Weekdays'].includes(details.days)) return;
  const scheduleId = item?.id ?? `schedule-${schedules.length + 1}`;
  if (item) Object.assign(item, details);
  else schedules.push({ ...details, id: scheduleId, name: details.action === 'Wake' ? 'Wake schedule' : 'Shutdown schedule' });
  events.unshift({ name: 'Schedule saved', device: details.device, status: 'Saved', tone: 'online', time: 'Just now', icon: 'clock' });
  dialog.close();
  render();
  restoreFocus = main.querySelector(`[data-action="schedule:${scheduleId}"]`) ?? main.querySelector('h1');
  announcement.textContent = 'Sample schedule saved.';
});

dialog.addEventListener('click', event => {
  if (event.target === dialog && dialog.hasAttribute('data-dismiss')) dialog.close();
  if (event.target.closest('a[href]')) {
    restoreFocus = null;
    dialog.close();
  }
});
dialog.addEventListener('close', () => {
  if (restoreFocus?.isConnected) restoreFocus.focus();
  restoreFocus = null;
});
window.addEventListener('hashchange', () => {
  if (location.hash === '#content') return;
  if (dialog.open) dialog.close();
  render(true);
});
window.addEventListener('resize', () => {
  if (dialog.open && dialog.hasAttribute('data-anchored')) dialog.close();
});
render();
