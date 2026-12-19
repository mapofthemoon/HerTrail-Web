import React, { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { safetyApi, trailsApi } from "./api";

const formatDate = value => value ? new Date(value).toLocaleString() : "Not yet";
function localInput(value) {
  if (!value) return "";
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}
function blank(trail, user) {
  return { trail: trail || "", nickname: user.username, expected_return: "",
    trusted_contact_email: "", location_sharing: false };
}
function storageKey(userId, planId) { return `hertrail-location-${userId}-${planId}`; }

/** Last point only, stored in this tab while offline; never claims a server upload succeeded. */
function LocationTracker({ userId, plan, onUpdate, onStop }) {
  const [state, setState] = useState("Waiting for permission and a location fix...");
  const onUpdateRef = useRef(onUpdate);
  onUpdateRef.current = onUpdate;
  useEffect(() => {
    const key = storageKey(userId, plan.id);
    let active = true;
    let sending = false;
    let latest = null;
    let lastAttempt = 0;
    try { latest = JSON.parse(sessionStorage.getItem(key) || "null"); } catch { /* no queued location */ }
    async function flush(force = false) {
      if (!active || !latest || sending) return;
      if (!navigator.onLine) { setState("Offline: last point saved in this tab, not yet uploaded."); return; }
      if (!force && Date.now() - lastAttempt < 30_000) return;
      sending = true; lastAttempt = Date.now();
      const point = latest;
      try {
        const updated = await safetyApi.location(plan.id, point);
        if (!active) return;
        if (latest === point) { latest = null; sessionStorage.removeItem(key); }
        onUpdateRef.current(updated);
        setState(`Last location uploaded: ${formatDate(updated.last_location_at)}`);
      } catch (err) {
        if (active) setState(`Location not uploaded yet: ${err.message}. Retrying when possible.`);
      } finally { sending = false; }
    }
    function onPosition(position) {
      if (!active) return;
      latest = { latitude: position.coords.latitude, longitude: position.coords.longitude,
        accuracy_m: position.coords.accuracy, recorded_at: new Date(position.timestamp).toISOString() };
      try { sessionStorage.setItem(key, JSON.stringify(latest)); }
      catch { setState("Local storage unavailable; point retained only while this page is open."); }
      flush();
    }
    const online = () => flush(true);
    const offline = () => setState("Offline — only the last uploaded point is visible to the server.");
    window.addEventListener("online", online);
    window.addEventListener("offline", offline);
    const interval = setInterval(() => flush(), 30_000);
    const watch = navigator.geolocation?.watchPosition(onPosition,
      err => { if (active) setState(`Location unavailable: ${err.message}`); },
      { enableHighAccuracy: true, maximumAge: 15_000, timeout: 30_000 });
    if (watch == null) setState("This browser does not support geolocation.");
    flush(true);
    return () => {
      active = false;
      if (watch != null) navigator.geolocation.clearWatch(watch);
      clearInterval(interval);
      window.removeEventListener("online", online);
      window.removeEventListener("offline", offline);
    };
  }, [userId, plan.id]);
  return <div className="tracking-box"><p role="status">{state}</p>
    <button className="secondary" onClick={onStop}>Pause tracking on this device</button>
  </div>;
}

export function SafetyPage({ user }) {
  const [params] = useSearchParams();
  const [plans, setPlans] = useState([]);
  const [trails, setTrails] = useState([]);
  const [form, setForm] = useState(() => blank(params.get("trail"), user));
  const [editing, setEditing] = useState(null);
  const [tracking, setTracking] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  async function refresh() { setPlans(await safetyApi.list()); }
  useEffect(() => {
    let active = true;
    Promise.all([safetyApi.list(), trailsApi.all()])
      .then(([p, t]) => { if (active) { setPlans(p); setTrails(t); } })
      .catch(err => { if (active) setError(err.message); })
      .finally(() => { if (active) setLoading(false); });
    const timer = setInterval(() => {
      if (navigator.onLine) safetyApi.list().then(p => { if (active) setPlans(p); }).catch(() => {});
    }, 60_000);
    return () => { active = false; clearInterval(timer); };
  }, []);
  function updatePlan(updated) { setPlans(old => old.map(p => p.id === updated.id ? updated : p)); }
  function clearQueue(id) { sessionStorage.removeItem(storageKey(user.id, id)); }
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const data = { ...form, trail: Number(form.trail), expected_return: new Date(form.expected_return).toISOString() };
      const plan = await safetyApi.save(editing, data);
      if (!plan.location_sharing) { if (tracking === plan.id) setTracking(null); clearQueue(plan.id); }
      await refresh(); setForm(blank("", user)); setEditing(null);
      setNotice(editing ? "Safety plan updated." : plan.confirmation_sent_at
        ? (plan.notification_mode === "simulated" ? "Safety plan created. Confirmation email simulated locally." : "Safety plan created. Confirmation email submitted.") : "Safety plan created. Confirmation email could not be sent.");
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function complete(plan) {
    if (!navigator.onLine) { setError("You are offline. Reconnect to confirm your safe return with the server."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const updated = await safetyApi.checkIn(plan.id);
      if (tracking === plan.id) setTracking(null);
      clearQueue(plan.id); updatePlan(updated);
      setNotice("Safe return confirmed with the server.");
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function remove(plan) {
    if (!window.confirm("Delete this plan? Its alert schedule and share link will stop working.")) return;
    setBusy(true); setError("");
    try { await safetyApi.remove(plan.id); if (tracking === plan.id) setTracking(null); clearQueue(plan.id);
      await refresh(); setNotice("Safety plan deleted."); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function start(plan) {
    setError("");
    if (!navigator.geolocation || !window.isSecureContext) {
      setError("GPS requires a supported browser and HTTPS (or localhost)."); return;
    }
    if (!plan.location_sharing) return;
    setTracking(plan.id);
  }
  async function stopSharing(plan) {
    setBusy(true); setError("");
    try {
      const updated = await safetyApi.save(plan.id, { location_sharing: false });
      if (tracking === plan.id) setTracking(null);
      clearQueue(plan.id); updatePlan(updated); setNotice("Location sharing disabled and stored point deleted.");
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function copyBuddy(plan) {
    setError("");
    try {
      let token = plan.buddy_token;
      if (!token) { token = (await safetyApi.createBuddy(plan.id)).token; await refresh(); }
      const link = `${window.location.origin}/buddy/${token}`;
      if (navigator.clipboard) { await navigator.clipboard.writeText(link); setNotice("Private status link copied. Share it only with your trusted contact."); }
      else window.prompt("Copy the private status link", link);
    } catch (err) { setError(err.message); }
  }
  function edit(plan) {
    setEditing(plan.id);
    setForm({ trail: String(plan.trail), nickname: plan.nickname, expected_return: localInput(plan.expected_return),
      trusted_contact_email: plan.trusted_contact_email, location_sharing: plan.location_sharing });
    window.scrollTo({top: 0, behavior: "smooth"});
  }
  return <div className="page">
    <h1>Hike safety</h1>
    <p>Plan your return, share a status link with someone you trust, and check in when you are back.</p>
    <p className="safety-warning">HerTrail is an aid, not an emergency service. Emails and location updates may be delayed or fail. Tell someone your route independently and use appropriate outdoor safety equipment.</p>
    {error && <p className="error" role="alert">{error}</p>}{notice && <p className="success" role="status">{notice}</p>}
    <section className="card"><h2>{editing ? "Edit safety plan" : "Create a safety plan"}</h2>
      {!user.email && <p className="error">Add an email address in your <Link to="/profile">profile</Link> before creating a plan.</p>}
      <form onSubmit={submit}>
        <label>Trail<select required value={form.trail} onChange={e => setForm({...form, trail: e.target.value})}>
          <option value="">Choose a trail</option>{trails.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select></label>
        <label>Your nickname<input required maxLength={40} value={form.nickname} onChange={e => setForm({...form, nickname: e.target.value})}/></label>
        <label>Expected return (local time)<input type="datetime-local" required value={form.expected_return}
          onChange={e => setForm({...form, expected_return: e.target.value})}/></label>
        <label>Trusted contact email (optional)<input type="email" placeholder="Someone who has agreed to receive alerts"
          value={form.trusted_contact_email} onChange={e => setForm({...form, trusted_contact_email: e.target.value})}/></label>
        <p className="muted">A reminder is sent around the expected return time. If no check-in arrives after a 15-minute grace period, HerTrail tries to email your trusted contact (or your own email if none is supplied).</p>
        <label className="check-label"><input type="checkbox" checked={form.location_sharing}
          onChange={e => setForm({...form, location_sharing: e.target.checked})}/> Allow my last recorded location to be included in an overdue email</label>
        <p className="muted">Tracking starts only when you press Start tracking and grant browser permission. Keep this page open, and remember the browser may suspend GPS updates.</p>
        <div className="actions"><button disabled={busy || !user.email || loading}>{editing ? "Save plan" : "Create plan"}</button>
          {editing && <button type="button" className="secondary" onClick={() => {setEditing(null); setForm(blank("", user));}}>Cancel editing</button>}</div>
      </form>
    </section>
    <h2>My safety plans</h2>
    {loading ? <p>Loading plans...</p> : plans.length === 0 ? <p>No plans yet.</p> : plans.map(p => <article className="card" key={p.id}>
      <div className="page-heading"><h2>{p.trail_name}</h2><span className={`tag status-${p.status}`}>{p.status}</span></div>
      <dl className="plan-details"><dt>Expected return</dt><dd>{formatDate(p.expected_return)}</dd>
        <dt>Grace period until</dt><dd>{formatDate(p.check_in_deadline)}</dd>
        <dt>Trusted contact</dt><dd>{p.trusted_contact_email || "Your own email"}</dd>
        {p.completed_at && <><dt>Checked in</dt><dd>{formatDate(p.completed_at)}</dd></>}
        <dt>Mail mode</dt><dd>{p.notification_mode === "simulated" ? "Local simulation" : p.notification_mode === "disabled" ? "Not configured" : "Live provider"}</dd>
        <dt>Reminder sent</dt><dd>{formatDate(p.return_reminder_at)}</dd>
        <dt>Overdue alert sent</dt><dd>{formatDate(p.overdue_notification_at)}</dd>
      </dl>
      {p.location_sharing && <div className="tracking-box">
        <strong>Last uploaded location</strong>
        <p>{p.last_location_at ? `${p.last_latitude.toFixed(5)}, ${p.last_longitude.toFixed(5)} · ${formatDate(p.last_location_at)}` : "No point uploaded yet."}</p>
        {p.last_accuracy_m != null && <p className="muted">Reported accuracy: {Math.round(p.last_accuracy_m)} m. This is not a live location.</p>}
        {tracking === p.id && p.status !== "completed"
          ? <LocationTracker userId={user.id} plan={p} onUpdate={updatePlan} onStop={() => setTracking(null)}/>
          : p.status !== "completed" && <button onClick={() => start(p)}>Start tracking</button>}
        {p.status !== "completed" && <button className="secondary" disabled={busy} onClick={() => stopSharing(p)}>Disable sharing & delete point</button>}
      </div>}
      <div className="actions">
        {p.status !== "completed" && <button disabled={busy} onClick={() => complete(p)}>I'm back safely</button>}
        {p.status === "active" && <button className="secondary" disabled={busy} onClick={() => edit(p)}>Edit</button>}
        <button className="secondary" disabled={busy} onClick={() => copyBuddy(p)}>Copy private status link</button>
        <button className="danger" disabled={busy} onClick={() => remove(p)}>Delete</button>
      </div>
    </article>)}
  </div>;
}

export function BuddyPage() {
  const { token } = useParams();
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    const load = () => safetyApi.buddy(token).then(data => {if(active){setPlan(data);setError("");}})
      .catch(() => {if(active)setError("Could not load this private status link. It may have been deleted.");});
    load(); const timer = setInterval(load, 60_000);
    return () => { active = false; clearInterval(timer); };
  }, [token]);
  return <div className="page"><h1>Buddy Watch</h1><p className="muted">Private status link. It is not a live tracking feed.</p>
    {error ? <p className="error">{error}</p> : !plan ? <p>Loading status...</p> : <section className="card">
      <span className={`tag status-${plan.status}`}>{plan.status}</span><h2>{plan.nickname}'s hike</h2>
      <p>{plan.trail_name}</p><p>Expected return: {formatDate(plan.expected_return)}</p>
      <p>Grace period until: {formatDate(plan.check_in_deadline)}</p>
      {plan.completed_at && <p className="success">Checked in at {formatDate(plan.completed_at)}.</p>}
      {plan.status === "overdue" && <p className="safety-warning">The hiker has not checked in. Try contacting them. This is not proof of an emergency.</p>}
    </section>}
  </div>;
}
