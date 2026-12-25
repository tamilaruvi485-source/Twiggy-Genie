import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { api, stream, session } from './api'
import { dishArt, dishSlug } from './dishArt'
import './style.css'

// Colour theme: orange is the default. Open the site with ?theme=purple to preview the purple one.
const THEMES = ['orange', 'purple']
const wanted = new URLSearchParams(location.search).get('theme')
document.documentElement.dataset.theme = THEMES.includes(wanted) ? wanted : 'orange'

function useLoad(path, deps = []) {
  const [data, set] = useState(null), [error, setError] = useState('')
  const load = () => api(path).then(d => { set(d); setError('') }).catch(e => setError(e.message))
  useEffect(() => { load() }, [path, ...deps])
  return [data, load, error]
}
const Note = ({ text }) => text ? <p className="note" role="status">{text}</p> : null
const act = (fn, note) => async () => { try { await fn() } catch (e) { note(e.message) } }

let photoList
const loadPhotos = () => photoList ||= fetch('/dishes/index.json').then(r => r.ok ? r.json() : []).catch(() => [])

// Shows a real photo if /public/dishes/<slug>.jpg is listed in index.json, otherwise an illustrated plate.
function DishImage({ name, size = 64 }) {
  const [photos, setPhotos] = useState([]), [bad, setBad] = useState(false)
  useEffect(() => { let on = true; loadPhotos().then(p => on && setPhotos(Array.isArray(p) ? p : [])); return () => { on = false } }, [])
  const slug = dishSlug(name), art = dishArt(name), box = { width: size, height: size }
  if (photos.includes(slug) && !bad)
    return <img className="dish-img" style={box} src={`/dishes/${slug}.jpg`} alt={name} loading="lazy" onError={() => setBad(true)} />
  return <span className="dish-img art" role="img" aria-label={name} style={{ ...box, '--h': art.hue, fontSize: size * 0.5 }}>{art.emoji}</span>
}

const Avatar = ({ name, size = 36 }) => <span className="avatar" style={{ width: size, height: size, fontSize: size * 0.45 }} aria-hidden="true">{(name || '?')[0].toUpperCase()}</span>

function Password({ value, onChange }) {
  const [show, setShow] = useState(false)
  return <label>Password (8+ characters)<span className="pw">
    <input type={show ? 'text' : 'password'} required minLength="8" value={value} onChange={onChange} autoComplete={show ? 'off' : 'current-password'} />
    <button type="button" className="eye" onClick={() => setShow(!show)} aria-label={show ? 'Hide password' : 'Show password'}>{show ? '🐵' : '🙈'}</button></span></label>
}

function Auth({ signup }) {
  const [f, set] = useState({ email: '', password: '' }), [msg, note] = useState('')
  const submit = async e => {
    e.preventDefault()
    try {
      const r = await api(`/api/auth/${signup ? 'register' : 'login'}`, 'POST', f)
      session.set(r.token)
      if (signup) location.hash = 'profile'
      else { const m = await api('/api/me').catch(() => null); location.hash = m?.role === 'admin' ? 'admin' : 'dashboard' }
    } catch (e) { note(e.message) }
  }
  return <form onSubmit={submit} className="card">
    <h2>{signup ? '🍽️ Create account' : '👋 Welcome back'}</h2>
    <label>Email<input type="email" required value={f.email} onChange={e => set({ ...f, email: e.target.value })} /></label>
    <Password value={f.password} onChange={e => set({ ...f, password: e.target.value })} />
    <button>{signup ? 'Sign up' : 'Log in'}</button><Note text={msg} />
  </form>
}

const EMOJI = { 'South Indian': '🥞', Chinese: '🥡', 'Street Food': '🌮', Healthy: '🥗', 'North Indian': '🍛', Seafood: '🦐', Biryani: '🍚', Desserts: '🍰' }
const ALLERGENS = ['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut']
function Profile({ me }) {
  const [data, , error] = useLoad('/api/profile'), [f, set] = useState(null), [msg, note] = useState('')
  useEffect(() => { data && set(data) }, [data])
  if (!f) return <p>{error || 'Loading…'}</p>
  const field = (k, type = 'text') => <label>{k}<input type={type} value={f[k]} onChange={e => set({ ...f, [k]: e.target.value })} /></label>
  const save = async e => {
    e.preventDefault()
    try { await api('/api/profile', 'PUT', { ...f, budget: Number(f.budget) }); note('Saved') } catch (e) { note(e.message) }
  }
  return <form onSubmit={save} className="card">
    <div className="profile-head"><Avatar name={me?.name || f.email} size={64} />
      <div><h2>{me?.name || 'Profile'}</h2><p className="hint">{f.email}</p>
        <span className={'role ' + (me?.role || 'user')}>{me?.role === 'admin' ? 'Admin' : 'Customer'}</span></div></div>
    <p className="hint">{f.diet} · {f.city || 'city not set'} · budget ₹{f.budget} · {f.allergens.length ? 'avoids ' + f.allergens.join(', ') : 'no allergens listed'}</p>
    {field('city')}{field('address')}{field('budget', 'number')}
    <label>Diet<select value={f.diet} onChange={e => set({ ...f, diet: e.target.value })}>
      {['veg', 'jain', 'eggetarian', 'nonveg'].map(d => <option key={d}>{d}</option>)}</select></label>
    <fieldset><legend>Allergens</legend>{ALLERGENS.map(a => <label className="check" key={a}>
      <input type="checkbox" checked={f.allergens.includes(a)} onChange={e => set({ ...f, allergens: e.target.checked ? [...f.allergens, a] : f.allergens.filter(x => x !== a) })} />{a}</label>)}</fieldset>
    <button>Save</button><Note text={msg} />
  </form>
}

function Cart({ version = 0, onChange }) {
  const [cart, load, error] = useLoad('/api/cart', [version])
  const [preview, set] = useState(null), [msg, note] = useState(''), [over, setOver] = useState(false), [busy, setBusy] = useState(false)
  useEffect(() => { set(null); setOver(false) }, [version])
  const change = (id, quantity) => act(async () => { await api('/api/cart/items', 'POST', { dish_id: id, quantity }); set(null); load(); onChange?.() }, note)
  const review = body => async () => {
    try { set(await api('/api/orders/preview', 'POST', body)); setOver(false); note('') }
    catch (e) { note(e.message); setOver(e.message.includes('exceeds budget')) }
  }
  const place = async () => {
    setBusy(true)
    try {
      const r = await api('/api/orders', 'POST', { confirmation_id: preview.confirmation_id })
      if (r.status === 'CONFIRMATION_REQUIRED') { set({ ...preview, confirmation_id: r.confirmation_id, again: true }); note('Above ₹2,000: confirm once more.') }
      else { set(null); note(`Order #${r.order_id}: ${r.status}`); load(); onChange?.() }
    } catch (e) { set(null); note(e.message) }
    setBusy(false)
  }
  return <aside className="card">
    <h2>Cart</h2><Note text={error} />
    {cart?.items.length === 0 && <p>Your cart is empty.</p>}
    {cart?.items.map(i => <div className="row" key={i.dish_id}><span className="with-img"><DishImage name={i.name} size={48} /><span>{i.name} · ₹{i.price}</span></span>
      <span><button onClick={change(i.dish_id, i.quantity - 1)} aria-label="Less">−</button> {i.quantity} <button onClick={change(i.dish_id, i.quantity + 1)} aria-label="More">+</button></span></div>)}
    {cart?.items.length > 0 && <><p><b>Total ₹{cart.total}</b></p><button onClick={review({})}>Preview order</button></>}
    {over && <button onClick={review({ max_total: cart.total })}>Allow ₹{cart.total} and preview</button>}
    {preview && <div className="preview"><p>Pay ₹{preview.total} · about {preview.eta_min} min</p>
      <button disabled={busy} onClick={place}>{preview.again ? 'Confirm again' : 'Confirm order'}</button></div>}
    <Note text={msg} />
  </aside>
}

function Chat() {
  const [log, set] = useState([]), [text, setText] = useState(''), [busy, setBusy] = useState(false)
  const [tools, setTools] = useState([]), [msg, note] = useState(''), [waiting, setWaiting] = useState(false), [version, setVersion] = useState(0)
  useEffect(() => { api('/api/chat').then(set).catch(e => note(e.message)) }, [])
  const send = async message => {
    if (busy || !message.trim()) return
    setBusy(true); setWaiting(false); setText(''); setTools([]); note('')
    set(l => [...l, { role: 'user', content: message }, { role: 'assistant', content: '' }])
    const reply = add => set(l => [...l.slice(0, -1), { role: 'assistant', content: l[l.length - 1].content + add }])
    try {
      await stream(message, e => {
        if (e.type === 'tool') setTools(t => [...t, e.tool])
        if (e.type === 'text') reply(e.text)
        if (e.type === 'done') setWaiting(e.awaiting_confirmation)
      })
    } catch (e) { note(e.message) }
    setBusy(false); setVersion(v => v + 1)
  }
  return <div className="split"><section className="card">
    <h2>🧞 Genie</h2>
    {log.length === 0 && <div><p className="hint">Ask in English, Tanglish or Hinglish. Try:</p>
      <div className="chips">{['spicy veg food under 300', 'biryani venum', 'dosa kaattu 200 ku kela', 'show my cart'].map(t =>
        <button key={t} type="button" className="chip" disabled={busy} onClick={() => send(t)}>{t}</button>)}</div></div>}
    {log.map((m, i) => <p key={i} className={'msg ' + m.role}>{m.content || '…'}</p>)}
    {tools.length > 0 && <p className="trace">Tools: {tools.join(' → ')}</p>}
    {waiting && <button disabled={busy} onClick={() => send('yes')}>Yes, confirm</button>}
    <form className="row" onSubmit={e => { e.preventDefault(); send(text) }}>
      <input value={text} maxLength="1000" onChange={e => setText(e.target.value)} placeholder="Message Genie" aria-label="Message" />
      <button disabled={busy}>{busy ? '…' : 'Send'}</button></form>
    <button className="link" disabled={busy} onClick={act(async () => { await api('/api/chat', 'DELETE'); set([]); setTools([]); setWaiting(false) }, note)}>New chat</button>
    <Note text={msg} />
  </section><Cart version={version} /></div>
}

function Restaurants() {
  const [f, setF] = useState({ query: '', cuisine: '', max_price: '', min_rating: '', max_eta: '', diet: '' }), [path, setPath] = useState('/api/restaurants'), [list, , error] = useLoad(path)
  const search = e => { e.preventDefault(); setPath('/api/restaurants?' + new URLSearchParams(Object.entries(f).filter(([, v]) => v))) }
  return <section><form className="card" onSubmit={search}>
    {Object.keys(f).map(k => <label key={k}>{k.replace('_', ' ')}{k === 'diet'
      ? <select value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })}><option value="">my profile</option>{['veg', 'jain', 'eggetarian', 'nonveg'].map(d => <option key={d}>{d}</option>)}</select>
      : <input type={k.includes('_') ? 'number' : 'text'} min="0" step="any" value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} />}</label>)}
    <button>Search</button></form>
    <Note text={error} />{!list && !error && <p>Loading…</p>}{list?.length === 0 && <p>No matches. Check your city in Profile.</p>}
    {list?.map(r => <a className="card" key={r.restaurant_id} href={'#menu/' + r.restaurant_id}><span className="place"><span className="emoji">{EMOJI[r.cuisine] || '🍽️'}</span><span><b>{r.name}</b><br />{r.cuisine} · {r.city} · ★{r.rating} · {r.eta_min} min</span></span>
      <span className="thumbs">{(r.sample_dishes || []).map(d => <span className="thumb" key={d.dish_id}><DishImage name={d.name} size={52} /><small>{d.name} · ₹{d.price}</small></span>)}</span></a>)}</section>
}

function Menu({ id }) {
  const [m, , error] = useLoad(`/api/restaurants/${id}/menu`), [msg, note] = useState(''), [version, setVersion] = useState(0)
  if (!m) return <p>{error || 'Loading…'}</p>
  return <div className="split"><section><h2>{m.name}</h2><p>{m.is_open ? 'Open' : 'Closed: not taking orders'}</p>
    {m.dishes.map(d => <div className="card dish" key={d.dish_id}><DishImage name={d.name} size={88} /><div className="dish-body"><span className={'dot ' + d.veg_type} title={d.veg_type} /> <b>{d.name}</b> · ₹{d.price}
      <p>{d.veg_type}{d.jain_friendly && ' · Jain'} · spice {d.spice_level} · allergens: {d.allergens.join(', ') || 'none listed'} · {d.eta_min} min</p>
      <button disabled={!m.is_open} onClick={act(async () => {
        const cart = await api('/api/cart'), have = cart.items.find(i => i.dish_id === d.dish_id)?.quantity || 0
        await api('/api/cart/items', 'POST', { dish_id: d.dish_id, quantity: have + 1 }); setVersion(v => v + 1); note(`Added ${d.name}`)
      }, note)}>Add</button></div></div>)}</section>
    <div><Note text={msg} /><Cart version={version} /></div></div>
}

function Orders() {
  const [list, load, error] = useLoad('/api/orders'), [msg, note] = useState('')
  useEffect(() => { const t = setInterval(load, 5000); return () => clearInterval(t) }, [])
  return <section><h2>Orders</h2><Note text={error || msg} />{list?.length === 0 && <p>No orders yet.</p>}
    {list?.map(o => <div className="card" key={o.order_id}><b>Order #{o.order_id}</b> · {o.status.replaceAll('_', ' ')}
      <p>{new Date(o.created_at * 1000).toLocaleString()}</p>
      {o.items.map(i => <div className="item" key={i.dish_id}><DishImage name={i.name} size={44} /><span>{i.quantity} × {i.name} · ₹{i.price}</span></div>)}<p>Total ₹{o.total}</p>
      {o.can_cancel && <button onClick={act(async () => { await api(`/api/orders/${o.order_id}/cancel`, 'POST'); load() }, note)}>Cancel order</button>}</div>)}</section>
}

function Dashboard({ me }) {
  const [orders] = useLoad('/api/orders'), [cart] = useLoad('/api/cart')
  if (!me) return <p>Loading…</p>
  if (me.role === 'admin') return <section className="card"><h2>Hi, {me.name} 👋</h2><p>You are signed in as an admin. Your dashboard is the admin dashboard.</p><a className="cta" href="#admin">Open admin dashboard →</a></section>
  const mine = orders || [], paid = mine.filter(o => o.status !== 'CANCELLED')
  const last = [...mine].sort((a, b) => b.created_at - a.created_at)[0]
  const tile = (label, value, live) => <div className="tile" key={label}><b>{value}{live && <em className="pulse" />}</b><span>{label}</span></div>
  const live = mine.filter(o => !['DELIVERED', 'CANCELLED'].includes(o.status)).length
  return <section><h2>Hi, {me.name} 👋</h2><p className="hint">{me.diet} · {me.city || 'set your city in Profile'} · budget ₹{me.budget}</p>
    <div className="tiles">{tile('Orders placed', paid.length)}{tile('Total spent ₹', Math.round(paid.reduce((a, o) => a + o.total, 0) * 100) / 100)}
      {tile('Active orders', live, live > 0)}{tile('Items in cart', cart ? cart.items.reduce((a, i) => a + i.quantity, 0) : 0)}</div>
    <div className="actions"><a className="cta" href="#chat">🧞 Ask Genie</a><a className="chip" href="#restaurants">Browse restaurants</a><a className="chip" href="#orders">All orders</a></div>
    <div className="card"><h3>Latest order</h3>{!last ? <p className="hint">No orders yet. Ask Genie for something tasty.</p> : <>
      <p><b>Order #{last.order_id}</b> · <span className={'pill ' + last.status}>{last.status.replaceAll('_', ' ')}</span></p>
      {last.items.map(i => <div className="item" key={i.dish_id}><DishImage name={i.name} size={44} /><span>{i.quantity} × {i.name} · ₹{i.price}</span></div>)}
      <p>Total ₹{last.total}</p></>}</div></section>
}

const PALETTE = ['var(--brand)', 'var(--accent)', '#f59e0b', '#10b981', '#3b82f6', '#8b5cf6']

function LineChart({ data, series }) {
  const W = 600, H = 220, P = { l: 34, r: 28, t: 12, b: 28 }
  const max = Math.max(1, ...data.flatMap(d => series.map(s => d[s.key])))
  const x = i => P.l + (i * (W - P.l - P.r)) / Math.max(1, data.length - 1)
  const y = v => H - P.b - (v / max) * (H - P.t - P.b)
  return <div><svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="Last 7 days">
    {[0, 0.5, 1].map((t, i) => <g key={i}><line x1={P.l} x2={W - P.r} y1={y(max * t)} y2={y(max * t)} className="grid" />
      <text x={P.l - 6} y={y(max * t) + 4} textAnchor="end" className="tick">{Math.round(max * t)}</text></g>)}
    {series.map(s => <g key={s.key}>
      <polyline fill="none" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" style={{ stroke: s.color }} points={data.map((d, i) => `${x(i)},${y(d[s.key])}`).join(' ')} />
      {data.map((d, i) => <circle key={i} cx={x(i)} cy={y(d[s.key])} r="4" style={{ fill: s.color }}><title>{`${d.date}: ${d[s.key]} ${s.label}`}</title></circle>)}</g>)}
    {data.map((d, i) => <text key={d.date} x={x(i)} y={H - 8} textAnchor="middle" className="tick">{d.date.slice(0, 6)}</text>)}
  </svg>
  <div className="legend">{series.map(s => <span key={s.key}><i style={{ background: s.color }} />{s.label}</span>)}</div></div>
}

function Donut({ data }) {
  const total = data.reduce((a, d) => a + d.value, 0), R = 52, C = 2 * Math.PI * R
  let off = 0
  return <div className="donutwrap"><svg viewBox="0 0 140 140" className="donut" role="img" aria-label="Orders by status">
    <circle cx="70" cy="70" r={R} fill="none" strokeWidth="22" className="ring" />
    {total > 0 && data.map((d, i) => {
      const len = (d.value / total) * C
      const el = <circle key={d.name} cx="70" cy="70" r={R} fill="none" strokeWidth="22" strokeDasharray={`${len} ${C - len}`}
        strokeDashoffset={-off} transform="rotate(-90 70 70)" style={{ stroke: PALETTE[i % PALETTE.length] }}><title>{`${d.name}: ${d.value}`}</title></circle>
      off += len; return el
    })}
    <text x="70" y="68" textAnchor="middle" className="donut-n">{total}</text><text x="70" y="86" textAnchor="middle" className="tick">orders</text></svg>
    <div className="legend col">{total === 0 ? <span>No orders yet</span> : data.map((d, i) => <span key={d.name}><i style={{ background: PALETTE[i % PALETTE.length] }} />{d.name.replaceAll('_', ' ')} · {d.value}</span>)}</div></div>
}

function HBars({ data }) {
  const max = Math.max(1, ...data.map(d => d.value))
  if (!data.length) return <p className="hint">No data yet</p>
  return <div>{data.map(d => <div className="hbar" key={d.name}><span className="lab">{d.name}</span>
    <div className="track"><i style={{ width: `${(d.value / max) * 100}%` }} /></div><b>{d.value}</b></div>)}</div>
}

function Hours({ data }) {
  const max = Math.max(1, ...data)
  return <svg viewBox="0 0 480 140" className="chart hours" role="img" aria-label="Orders by hour">
    {data.map((v, i) => <rect key={i} x={i * 20 + 4} width="14" rx="4" y={110 - (v / max) * 100} height={Math.max(2, (v / max) * 100)} className="hourbar"><title>{`${i}:00 · ${v} orders`}</title></rect>)}
    {[0, 6, 12, 18, 23].map(h => <text key={h} x={h * 20 + 11} y="130" textAnchor="middle" className="tick">{h}h</text>)}</svg>
}

function Admin() {
  const [s, load, error] = useLoad('/api/admin/stats')
  useEffect(() => { const t = setInterval(load, 15000); return () => clearInterval(t) }, [])
  if (!s) return <p>{error || 'Loading…'}</p>
  const o = s.orders
  const tile = (label, value, live) => <div className="tile" key={label}><b>{value}{live && <em className="pulse" />}</b><span>{label}</span></div>
  const status = Object.entries(o.by_status).map(([name, value]) => ({ name, value }))
  const peak = s.by_hour.indexOf(Math.max(...s.by_hour))
  return <section><h2>📊 Admin dashboard</h2><p className="hint">Refreshes every 15 seconds. Days and hours are in IST.</p>
    <div className="tiles">{tile('Total users', s.total_users)}{tile('Active today', s.today.active_users)}{tile('Logins today', s.today.logins)}
      {tile('Sign-ups today', s.today.signups)}{tile('Active (7 days)', s.active_users_7d)}{tile('Orders today', s.today.orders)}
      {tile('Live orders', o.live, o.live > 0)}{tile('Orders total', o.total)}{tile('Revenue ₹', o.revenue)}
      {tile('Avg order ₹', o.avg_value)}{tile('Cancel rate %', o.cancel_rate)}{tile('Repeat customers', o.repeat_customers)}</div>
    <div className="card"><h3>Last 7 days</h3><LineChart data={s.daily} series={[
      { key: 'logins', label: 'Logins', color: 'var(--brand)' }, { key: 'signups', label: 'Sign-ups', color: '#10b981' }, { key: 'orders', label: 'Orders', color: 'var(--accent)' }]} /></div>
    <div className="admin-grid">
      <div className="card"><h3>Orders by status</h3><Donut data={status} /></div>
      <div className="card"><h3>Top dishes</h3><HBars data={s.top_dishes} /></div>
      <div className="card"><h3>Top restaurants</h3><HBars data={s.top_restaurants} /></div>
      <div className="card"><h3>Orders by city</h3><HBars data={s.by_city} /></div>
      <div className="card"><h3>Orders by cuisine</h3><HBars data={s.by_cuisine} /></div>
      <div className="card"><h3>Users by diet</h3><HBars data={s.users_by_diet} /></div>
    </div>
    <div className="card"><h3>Peak hours</h3><Hours data={s.by_hour} />
      <p className="hint">{o.total ? `Busiest hour: ${peak}:00 to ${peak + 1}:00` : 'No orders yet'}</p></div>
    <div className="card"><h3>Recent orders</h3>{s.recent_orders.length === 0 ? <p className="hint">No orders yet.</p> :
      <div className="scroll"><table><thead><tr><th>#</th><th>Items</th><th>Total</th><th>Status</th><th>Time</th></tr></thead>
        <tbody>{s.recent_orders.map(r => <tr key={r.order_id}><td>{r.order_id}</td><td>{r.items}</td><td>₹{r.total}</td>
          <td><span className={'pill ' + r.status}>{r.status.replaceAll('_', ' ')}</span></td><td>{r.time}</td></tr>)}</tbody></table></div>}</div></section>
}

function App() {
  const [hash, set] = useState(location.hash)
  useEffect(() => { const f = () => set(location.hash); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, [])
  const [page, id] = hash.slice(1).split('/'), token = session.get(), [me, setMe] = useState(null), admin = me?.role === 'admin'
  useEffect(() => { if (token) api('/api/me').then(setMe).catch(() => setMe(null)); else setMe(null) }, [token])
  const pages = { dashboard: <Dashboard me={me} />, chat: <Chat />, restaurants: <Restaurants />, menu: <Menu key={id} id={id} />, cart: <Cart />, orders: <Orders />, profile: <Profile me={me} />, admin: admin ? <Admin /> : <p>Admins only.</p> }
  const logout = async () => { try { await api('/api/auth/logout', 'POST') } finally { session.clear(); location.hash = '' } }
  return <><nav><a href="#" className="brand">🍽️ Twiggy Genie</a>{token
    ? <>{[admin ? 'admin' : 'dashboard', 'chat', 'restaurants', 'cart', 'orders', 'profile'].map(p => <a key={p} href={'#' + p} className={page === p ? 'on' : ''}>{p}</a>)}
      <a href="#profile" className="me" title="My profile"><Avatar name={me?.name} size={30} /><span className="who">{me?.name || ''}</span></a>
      <button className="link" onClick={logout}>Log out</button></>
    : <><a href="#login">Log in</a><a href="#signup">Sign up</a></>}</nav>
    <main>{page === 'signup' ? <Auth signup key="s" /> : page === 'login' ? <Auth key="l" />
      : page && token ? pages[page] || <p>Page not found</p> : page ? <Auth />
      : <section className="hero"><span className="big">🍛🥘🍚</span><h1>Tell Genie what you’re craving</h1>
        <p>Order food in your own words, in English, Tanglish or Hinglish. Your diet, allergies and budget are always respected, and nothing is ordered until you confirm.</p>
        <a className="cta" href={token ? (admin ? '#admin' : '#dashboard') : '#signup'}>Start ordering →</a>
        <div className="chips"><span className="chip">🥗 Diet safe</span><span className="chip">🥜 Allergen checked</span><span className="chip">✅ You confirm</span><span className="chip">🔌 Works over MCP</span></div></section>}</main>
    <footer>Developed by Tamilaruvi.S</footer></>
}
createRoot(document.getElementById('root')).render(<App />)
