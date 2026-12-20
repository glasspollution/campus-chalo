const stops = {PNBE_A: 'Patna Junction · Gate A', PAT_A: 'Patna Airport'};
const labels = {manual: 'Manual', train: 'Train', flight: 'Flight'};
const rides = {manual: 'map-pin', train: 'train-front', flight: 'plane'};
const defaults = {manual: 0, train: 15, flight: 35};
const ist = new Intl.DateTimeFormat('en-IN', {timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short'});
const local = sec => new Date(sec * 1000 + 19800000).toISOString().slice(0, 16);
const attr = value => value ? ' checked' : '';

function cta(ctx, label) {
  return `<button class="cj-cta" type="submit"><span>${label}</span><span>${ctx.icon('arrow-right', 22)}</span></button>`;
}

export function radar(root, ctx, plan) {
  const saving = !plan;
  root.innerHTML = `<section class="cj-wrap cj-search" aria-live="polite">
    <div class="cj-radar" aria-hidden="true">
      <div class="cj-ring"></div><div class="cj-ring"></div><div class="cj-ring"></div>
      <div class="cj-sweep"></div>
      <span class="cj-signal cj-signal-bus">${ctx.icon('bus-front', 22)}</span>
      <span class="cj-signal cj-signal-friend">${ctx.icon('user-round', 19)}</span>
      <span class="cj-signal cj-signal-me">${ctx.icon('map-pin', 24)}</span>
    </div><div class="cj-sheet">
      <h1>${saving ? 'Finding your ride' : 'Looking for classmates'}</h1>
      <p>${saving ? 'Checking your arrival against the campus timetable.' : 'We’ll show a proposal when classmates can meet within your pickup window.'}</p>
      ${saving ? '' : `<div class="cj-radar-actions">
        <button type="button" class="cj-link" data-schedule>Bus timetable</button>
        <button type="button" class="cj-link" data-edit>Edit arrival</button>
        <button type="button" class="cj-link" data-pause>Pause matching</button>
      </div>`}
    </div></section>`;
  root.querySelector('[data-schedule]')?.addEventListener('click', () => ctx.go('schedule'));
  root.querySelector('[data-edit]')?.addEventListener('click', () => ctx.go('edit'));
  root.querySelector('[data-pause]')?.addEventListener('click', async event => {
    const button = event.currentTarget;
    button.disabled = true;
    try {
      await ctx.api(`/trips/${plan.id}/choice`, 'POST', {version: plan.version, action: 'pause'});
      ctx.go('home');
    } catch (failure) {
      ctx.toast(failure.message);
      if (failure.status === 409) ctx.go('home');
      button.disabled = false;
    }
  });
}

export function startJourney(root, ctx, plan = null) {
  if (!plan?.id) plan = null;
  const e = ctx.escape;
  const replay = ctx.mode === 'replay';
  const now = ctx.now ?? Math.floor(Date.now() / 1000);
  const day = local(now).slice(0, 10);
  const profile = replay && ['student1', 'student2'].includes(ctx.user) && !ctx.alias;
  let step = profile ? -1 : 0;
  let error = '';
  let busy = false;
  let candidates = [];
  let candidate = null;
  let keptRun = !!plan && plan.mode !== 'manual';
  let alias = '';
  const mode = plan?.mode ?? 'manual';
  const draft = {
    mode, stop: plan?.stop ?? 'PNBE_A', service: plan?.run?.service ?? '',
    date: plan?.run?.date ?? day, arrival: local(plan?.eta ?? (replay ? now + 2400 : now)),
    here: false, buffer: plan?.buffer ?? defaults[mode], wait: plan?.wait ?? 45,
    cab: plan?.cab ?? false, large: plan?.large ?? false, preferSize: plan?.preferSize ?? '',
    places: {...plan?.places},
  };
  const points = {...stops, ...ctx.schedule?.meetingPoints};
  const selectValue = (a, b) => a === b ? ' selected' : '';
  const dateLabel = epoch => `${ist.format(epoch * 1000)} IST`;

  function render() {
    const lookup = draft.mode !== 'manual';
    const eligible = replay || plan?.cab || ctx.verified !== false;
    const stage = ['Arrival', 'Pickup', 'Backup'][step] ?? 'Profile';
    const art = step === -1 || step === 2 ? 'carpool' : step === 1 || draft.mode === 'manual' ? 'bus' : draft.mode === 'train' ? 'train' : '';
    const symbol = art === 'carpool' ? 'car-front' : art === 'bus' ? 'bus-front' : art === 'train' ? 'train-front' : 'plane';
    const stepInfo = [
      [plan ? 'Edit your arrival' : 'How are you arriving?', 'Add your Patna arrival to find a ride to campus.'],
      ['Your pickup window', 'Give yourself enough time to get to the pickup point.'],
      ['Plan a backup', 'If the bus doesn’t fit, you can look for classmates to share a cab.'],
    ];
    const [title, subtitle] = stepInfo[step] ?? ['Create your profile', 'Pick a fictional first name for this replay account. It’s shared only after every rider accepts a group.'];
    let fields;
    if (step === -1) {
      fields = `<label>Display name<input name="alias" autocomplete="off" maxlength="32" value="${e(alias)}" placeholder="e.g. Aadi" required></label>`;
    } else if (step === 0) {
      fields = `<div class="cj-tabs" aria-label="Arrival type">${Object.entries(labels).map(([key, name]) => `<button type="button" data-mode="${key}" aria-pressed="${key === draft.mode}">${ctx.icon(rides[key], 20)}${name}</button>`).join('')}</div>
        ${lookup ? `<label>${labels[draft.mode]} number<input name="service" value="${e(draft.service)}" placeholder="${draft.mode === 'train' ? 'e.g. 12309' : 'e.g. 6E2074'}" required></label>
          <label>Origin service date <input type="date" name="date" value="${e(draft.date)}" required><small>Use the date your ${draft.mode} leaves its origin.</small></label>
          ${replay ? `<button type="button" class="cj-link" data-demo>Use replay ${draft.mode}</button>` : ''}
          ${keptRun ? `<div class="cj-notice">Current service · ${dateLabel(plan.eta)}</div>` : ''}` :
        `<label>Patna arrival · IST<input type="datetime-local" name="arrival" value="${e(draft.arrival)}" ${draft.here ? 'disabled' : 'required'}></label>
        <label class="cj-check"><input name="here" type="checkbox"${attr(draft.here)}>I’m already at the pickup</label>`}
        <label>Pickup point<select name="stop">${Object.entries(stops).filter(([id]) => !lookup || id === (draft.mode === 'flight' ? 'PAT_A' : 'PNBE_A')).map(([id, name]) => `<option value="${id}"${selectValue(id, draft.stop)}>${name}</option>`).join('')}</select></label>
        ${candidates.length ? `<fieldset><legend>Confirm your service</legend>${candidates.map((run, i) => `<label class="cj-check cj-candidate"><input type="radio" name="candidate" value="${i}" required${attr(candidate === run)}><span><strong>${e(run.service)}</strong> · ${e(run.date)}<small>${dateLabel(run.eta)} · ${e(run.status)} · ${e(run.source)}</small>${run.needsConfirmation?'<small>Time unverified. Check your ticket and enter the local time manually before matching.</small>':''}</span></label>`).join('')}</fieldset>` : ''}`;
    } else if (step === 1) {
      fields = `<div class="cj-notice">${ctx.icon('map-pin', 19)}${stops[draft.stop]}</div>
        <label>Minutes to reach pickup<input type="number" name="buffer" min="0" max="240" inputmode="numeric" value="${draft.buffer}" required><small>Allow for bags and walking after arrival.</small></label>
        <label>Maximum wait in minutes<input type="number" name="wait" min="0" max="720" inputmode="numeric" value="${draft.wait}" required><small>Starts when you’re ready at the pickup.</small></label>`;
    } else {
      fields = `<label class="cj-check cj-cab"><input type="checkbox" name="cab"${attr(draft.cab)} ${eligible ? '' : 'disabled'}><span><strong>Look for a shared cab</strong><small>${eligible ? 'Every rider must accept before aliases are shared.' : 'Shared cabs require campus verification.'}</small></span></label>`;
      if (draft.cab) fields += `<label class="cj-check"><input type="checkbox" name="large"${attr(draft.large)}>I have a large bag</label>
        <label>Preferred group size<select name="preferSize"><option value="">No preference</option><option value="2"${selectValue(+draft.preferSize, 2)}>2 people</option><option value="3"${selectValue(+draft.preferSize, 3)}>3 people</option></select></label>
        <fieldset><legend>Other places you can meet</legend><small>Leave blank unless you can reach the location. Enter extra travel minutes from your pickup.</small>
          ${Object.entries(points).filter(([id]) => id !== draft.stop).map(([id, name]) => `<label>${e(name)}<input name="place-${e(id)}" type="number" min="1" max="240" inputmode="numeric" placeholder="Extra minutes" value="${draft.places[id] ?? ''}"></label>`).join('')}
        </fieldset>`;
    }

    root.innerHTML = `<section class="cj-wrap cj-intake">
      <header class="cj-hero">
      <div class="cj-headbar"><button type="button" class="cj-back" aria-label="Go back">${ctx.icon('arrow-left', 19)}</button>
      <div class="cj-stage">${stage}</div>
      ${step >= 0 ? `<div class="cj-progress" aria-label="Step ${step + 1} of 3">${[0,1,2].map(i => `<i${i <= step ? ' class="active"' : ''}></i>`).join('')}</div>` : '<span></span>'}</div>
      <div class="cj-art${art ? '' : ' cj-flight'}" aria-hidden="true">
        ${art ? `<img src="/web/art/${art}.svg" alt="">` : `<span>${ctx.icon(symbol, 46)}</span>`}
      </div>
      </header>
      <form class="cj-sheet" aria-busy="${busy}"><h1>${title}</h1><p>${subtitle}</p>
      ${fields}${error ? `<p class="cj-error" role="alert">${e(error)}</p>` : ''}
      ${cta(ctx, busy ? 'Checking…' : step === 2 ? (plan ? 'Update my plan' : 'Find my ride') : step === 0 && lookup && !keptRun && !candidates.length ? 'Find service' : 'Continue')}
      </form></section>`;
    root.querySelector('.cj-cta').disabled = busy;
    const artImage = root.querySelector('.cj-art img');
    artImage?.addEventListener('error', () => {
      artImage.parentElement.classList.add('cj-flight');
      artImage.outerHTML = `<span>${ctx.icon(symbol, 46)}</span>`;
    });
    root.querySelector('.cj-back').addEventListener('click', () => {
      if (busy) return;
      error = '';
      if (step > 0) { step--; render(); }
      else ctx.go(plan ? 'home' : 'welcome');
    });
    const form = root.querySelector('form');
    form.addEventListener('submit', submit);
    form.addEventListener('input', event => {
      const {name, value, checked} = event.target;
      if (name === 'alias') alias = value;
      if (name === 'alias' || name === 'service') event.target.setCustomValidity('');
      if (name === 'candidate') candidate = candidates[+value];
      if (['service', 'date'].includes(name) && draft[name] !== value) {
        const hadResults = keptRun || candidates.length;
        keptRun = false;
        candidates = [];
        candidate = null;
        if (hadResults) {
          form.querySelector('fieldset')?.remove();
          form.querySelector('.cj-notice')?.remove();
          form.querySelector('.cj-cta > span').textContent = 'Find service';
        }
      }
      if (['buffer', 'wait'].includes(name)) draft[name] = value;
      if (['service', 'date', 'arrival', 'preferSize', 'stop'].includes(name)) draft[name] = value;
      if (name.startsWith('place-')) draft.places[name.slice(6)] = value;
      if (['here', 'cab', 'large'].includes(name)) draft[name] = checked;
      if (name === 'here') {
        if (checked) draft.buffer = 0;
        render();
        root.querySelector('[name=here]').focus();
      }
      if (name === 'cab') {
        render();
        root.querySelector('[name=cab]').focus();
      }
      if (name === 'stop' && draft.places[value]) delete draft.places[value];
    });
    form.querySelectorAll('[data-mode]').forEach(button => button.addEventListener('click', () => {
      if (busy || draft.mode === button.dataset.mode) return;
      draft.mode = button.dataset.mode;
      draft.buffer = defaults[draft.mode];
      draft.stop = draft.mode === 'flight' ? 'PAT_A' : 'PNBE_A';
      draft.service = '';
      draft.places = {};
      draft.here = false;
      keptRun = false;
      candidate = null;
      candidates = [];
      error = '';
      render();
    }));
    form.querySelector('[data-demo]')?.addEventListener('click', () => {
      if (busy) return;
      draft.service = draft.mode === 'train' ? 'DEMO-T1' : 'DEMO-F1';
      draft.date = day;
      keptRun = false;
      candidate = null;
      candidates = [];
      error = '';
      render();
    });
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    error = '';
    const field = event.currentTarget.elements[step === -1 ? 'alias' : 'service'];
    if (field && !field.value.trim()) {
      field.setCustomValidity(step === -1 ? 'Enter a display name.' : 'Enter a service number.');
      field.reportValidity();
      return;
    }
    if (step === 1 || (step === 0 && (draft.mode === 'manual' || candidate || keptRun))) {
      step++;
      render();
      root.querySelector('h1').scrollIntoView?.({block: 'nearest'});
      return;
    }
    busy = true;
    render();
    try {
      if (step === -1) {
        await ctx.api('/me/profile', 'POST', {alias: alias.trim()});
        step = 0;
      } else if (step === 0) {
        const found = await ctx.api('/services/resolve', 'POST', {mode: draft.mode, stop: draft.stop, service: draft.service.trim().toUpperCase(), date: draft.date});
        candidates = found.candidates ?? [];
        if (!candidates.length) error = 'No runs found. Check the service date or enter your arrival manually.';
      } else {
        radar(root, ctx);
        const {mode, stop, here, arrival, buffer, wait, cab, large, preferSize, places} = draft;
        const body = {mode, stop, buffer: +buffer, wait: +wait, cab, large: cab && large, preferSize: cab && preferSize ? +preferSize : null,
          places: cab ? Object.fromEntries(Object.entries(places).filter(([id, minutes]) => id !== stop && +minutes > 0).map(([id, minutes]) => [id, +minutes])) : {}};
        if (mode === 'manual') Object.assign(body, here ? {here} : {eta: Date.parse(`${arrival}+05:30`) / 1000});
        else if (candidate) body.candidate = candidate.candidate;
        if (plan) body.version = plan.version;
        const search = root.querySelector('.cj-search');
        await Promise.all([ctx.api(plan ? `/trips/${plan.id}` : '/trips', plan ? 'PATCH' : 'POST', body),
          new Promise(done => setTimeout(done, matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 1500))]);
        if (search?.isConnected) ctx.go('home');
        return;
      }
    } catch (failure) {
      if (failure.status === 409 && step === 2) {
        ctx.toast(failure.message);
        ctx.go('home');
        return;
      }
      error = failure.message || 'Connection interrupted. Try again.';
      if (step === 2 && /resolve and confirm/i.test(error)) {
        step = 0;
        candidates = [];
        candidate = null;
      } else if (step === 0) {
        error += ' You can enter your arrival manually.';
      }
    }
    busy = false;
    render();
  }
  render();
}
