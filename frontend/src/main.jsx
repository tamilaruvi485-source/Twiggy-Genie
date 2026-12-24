import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { api, stream, session } from './api'
import './style.css'

function useLoad(path, deps = []) {
  const [data, set] = useState(null), [error, setError] = useState('')
  const load = () => api(path).then(d => { set(d); setError('') }).catch(e => setError(e.message))
  useEffect(() => { load() }, [path, ...deps])
  return [data, load, error]
}
const Note = ({ text }) => text ? <p className="note" role="status">{text}</p> : null
const act = (fn, note) => async () => { try { await fn() } catch (e) { note(e.message) } }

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
      session.set(r.token); location.hash = signup ? 'profile' : 'chat'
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
function Profile() {
  const [data, , error] = useLoad('/api/profile'), [f, set] = useState(null), [msg, note] = useState('')
  useEffect(() => { data && set(data) }, [data])
  if (!f) return <p>{error || 'Loading…'}</p>
  const field = (k, type = 'text') => <label>{k}<input type={type} value={f[k]} onChange={e => set({ ...f, [k]: e.target.value })} /></label>
  const save = async e => {
    e.preventDefault()
    try { await api('/api/profile', 'PUT', { ...f, budget: Number(f.budget) }); note('Saved') } catch (e) { note(e.message) }
  }
  return <form onSubmit={save} className="card">
    <h2>Profile</h2><p>{f.email}</p>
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
    {cart?.items.map(i => <div className="row" key={i.dish_id}><span>{i.name} · ₹{i.price}</span>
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
    {list?.map(r => <a className="card place" key={r.restaurant_id} href={'#menu/' + r.restaurant_id}><span className="emoji">{EMOJI[r.cuisine] || '🍽️'}</span><span><b>{r.name}</b><br />{r.cuisine} · {r.city} · ★{r.rating} · {r.eta_min} min</span></a>)}</section>
}

function Menu({ id }) {
  const [m, , error] = useLoad(`/api/restaurants/${id}/menu`), [msg, note] = useState(''), [version, setVersion] = useState(0)
  if (!m) return <p>{error || 'Loading…'}</p>
  return <div className="split"><section><h2>{m.name}</h2><p>{m.is_open ? 'Open' : 'Closed: not taking orders'}</p>
    {m.dishes.map(d => <div className="card" key={d.dish_id}><span className={'dot ' + d.veg_type} title={d.veg_type} /> <b>{d.name}</b> · ₹{d.price}
      <p>{d.veg_type}{d.jain_friendly && ' · Jain'} · spice {d.spice_level} · allergens: {d.allergens.join(', ') || 'none listed'} · {d.eta_min} min</p>
      <button disabled={!m.is_open} onClick={act(async () => {
        const cart = await api('/api/cart'), have = cart.items.find(i => i.dish_id === d.dish_id)?.quantity || 0
        await api('/api/cart/items', 'POST', { dish_id: d.dish_id, quantity: have + 1 }); setVersion(v => v + 1); note(`Added ${d.name}`)
      }, note)}>Add</button></div>)}</section>
    <div><Note text={msg} /><Cart version={version} /></div></div>
}

function Orders() {
  const [list, load, error] = useLoad('/api/orders'), [msg, note] = useState('')
  useEffect(() => { const t = setInterval(load, 5000); return () => clearInterval(t) }, [])
  return <section><h2>Orders</h2><Note text={error || msg} />{list?.length === 0 && <p>No orders yet.</p>}
    {list?.map(o => <div className="card" key={o.order_id}><b>Order #{o.order_id}</b> · {o.status.replaceAll('_', ' ')}
      <p>{new Date(o.created_at * 1000).toLocaleString()}</p>
      {o.items.map(i => <p key={i.dish_id}>{i.quantity} × {i.name} · ₹{i.price}</p>)}<p>Total ₹{o.total}</p>
      {o.can_cancel && <button onClick={act(async () => { await api(`/api/orders/${o.order_id}/cancel`, 'POST'); load() }, note)}>Cancel order</button>}</div>)}</section>
}

function Admin() {
  const [s, load, error] = useLoad('/api/admin/stats')
  useEffect(() => { const t = setInterval(load, 15000); return () => clearInterval(t) }, [])
  if (!s) return <p>{error || 'Loading…'}</p>
  const max = Math.max(1, ...s.daily.map(d => d.logins + d.signups))
  const tile = (label, value) => <div className="tile" key={label}><b>{value}</b><span>{label}</span></div>
  return <section><h2>📊 Admin dashboard</h2><p className="hint">Updates every 15 seconds. Days are in IST.</p>
    <div className="tiles">{tile('Total users', s.total_users)}{tile('Active today', s.today.active_users)}{tile('Logins today', s.today.logins)}
      {tile('Sign-ups today', s.today.signups)}{tile('Active (7 days)', s.active_users_7d)}{tile('Orders today', s.today.orders)}
      {tile('Orders total', s.orders.total)}{tile('Revenue ₹', s.orders.revenue)}</div>
    <div className="card"><h3>Last 7 days</h3>
      {s.daily.map(d => <div className="bar" key={d.date}><span>{d.date}</span>
        <i style={{ width: `${((d.logins + d.signups) / max) * 100}%` }} /><em>{d.logins} logins · {d.signups} sign-ups · {d.orders} orders</em></div>)}</div>
    <div className="card"><h3>Orders by status</h3>{Object.keys(s.orders.by_status).length === 0 && <p>No orders yet.</p>}
      {Object.entries(s.orders.by_status).map(([k, v]) => <div className="row" key={k}><span>{k.replaceAll('_', ' ')}</span><b>{v}</b></div>)}</div></section>
}

function App() {
  const [hash, set] = useState(location.hash)
  useEffect(() => { const f = () => set(location.hash); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, [])
  const [page, id] = hash.slice(1).split('/'), token = session.get(), [admin, setAdmin] = useState(false)
  useEffect(() => { if (token) api('/api/admin/me').then(r => setAdmin(r.is_admin)).catch(() => setAdmin(false)); else setAdmin(false) }, [token])
  const pages = { chat: <Chat />, restaurants: <Restaurants />, menu: <Menu key={id} id={id} />, cart: <Cart />, orders: <Orders />, profile: <Profile />, admin: admin ? <Admin /> : <p>Admins only.</p> }
  const logout = async () => { try { await api('/api/auth/logout', 'POST') } finally { session.clear(); location.hash = '' } }
  return <><nav><a href="#" className="brand">🍽️ Twiggy Genie</a>{token
    ? <>{['chat', 'restaurants', 'cart', 'orders', 'profile', ...(admin ? ['admin'] : [])].map(p => <a key={p} href={'#' + p} className={page === p ? 'on' : ''}>{p}</a>)}<button className="link" onClick={logout}>Log out</button></>
    : <><a href="#login">Log in</a><a href="#signup">Sign up</a></>}</nav>
    <main>{page === 'signup' ? <Auth signup key="s" /> : page === 'login' ? <Auth key="l" />
      : page && token ? pages[page] || <p>Page not found</p> : page ? <Auth />
      : <section className="hero"><span className="big">🍛🥘🍚</span><h1>Tell Genie what you’re craving</h1>
        <p>Order food in your own words, in English, Tanglish or Hinglish. Your diet, allergies and budget are always respected, and nothing is ordered until you confirm.</p>
        <a className="cta" href={token ? '#chat' : '#signup'}>Start ordering →</a>
        <div className="chips"><span className="chip">🥗 Diet safe</span><span className="chip">🥜 Allergen checked</span><span className="chip">✅ You confirm</span><span className="chip">🔌 Works over MCP</span></div></section>}</main>
    <footer>Developed by Tamilaruvi.S</footer></>
}
createRoot(document.getElementById('root')).render(<App />)
