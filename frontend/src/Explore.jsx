import React, { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { trailsApi, hikesApi } from "./api";

const emptyTrail = {
  name: "", location: "", difficulty: "easy", distance_km: "",
  duration_minutes: "", description: "", latitude: "", longitude: "",
};
const difficultyOptions = ["easy", "moderate", "medium", "hard"];

function useBrowse(fetchPage) {
  const [params, setParams] = useSearchParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  const query = params.toString();
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    fetchPage(Object.fromEntries(new URLSearchParams(query)))
      .then(result => { if (active) setData(result); })
      .catch(err => { if (active) { setError(err.message); setData(null); } })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [query, revision, fetchPage]);
  function change(key, value) {
    setParams(previous => {
      const next = new URLSearchParams(previous);
      if (value) next.set(key, value); else next.delete(key);
      if (key !== "page") next.delete("page");
      return next;
    });
  }
  return { params, change, reset: () => setParams({}), data, error, loading,
    reload: () => setRevision(n => n + 1) };
}

function SearchControls({ browse, children, sortOptions }) {
  const { params, change, reset } = browse;
  const [draft, setDraft] = useState(params.get("search") || "");
  useEffect(() => setDraft(params.get("search") || ""), [params]);
  return (
    <section className="card filters">
      <form className="inline-form" onSubmit={e => { e.preventDefault(); change("search", draft.trim()); }}>
        <input aria-label="Search" placeholder="Search by name or location" value={draft}
          onChange={e => setDraft(e.target.value)} />
        <button>Search</button>
      </form>
      <div className="filter-grid">
        {children}
        <label>Sort by<select value={params.get("ordering") || ""} onChange={e => change("ordering", e.target.value)}>
          <option value="">Default</option>
          {sortOptions.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        <label>Per page<select value={params.get("page_size") || "6"} onChange={e => change("page_size", e.target.value)}>
          {[2, 6, 12, 24].map(n => <option key={n} value={n}>{n}</option>)}
        </select></label>
      </div>
      <button className="secondary" onClick={reset}>Reset filters</button>
    </section>
  );
}

function Pagination({ browse }) {
  if (!browse.data) return null;
  const { data, params, change } = browse;
  const page = Number(params.get("page") || 1);
  const totalPages = Math.max(1, Math.ceil(data.count / Number(params.get("page_size") || 6)));
  return <div className="pagination">
    <button className="secondary" disabled={!data.previous || browse.loading} onClick={() => change("page", String(page - 1))}>Previous</button>
    <span>Page {page} of {totalPages} · {data.count} results</span>
    <button className="secondary" disabled={!data.next || browse.loading} onClick={() => change("page", String(page + 1))}>Next</button>
  </div>;
}

export function TrailsPage({ user }) {
  const browse = useBrowse(trailsApi.list);
  const [form, setForm] = useState(null);
  const [editing, setEditing] = useState(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  function edit(trail) {
    setEditing(trail?.id || null);
    setForm(trail ? { ...trail, latitude: trail.latitude ?? "", longitude: trail.longitude ?? "" } : { ...emptyTrail });
    setNotice(""); setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  async function save(e) {
    e.preventDefault(); setBusy(true); setError("");
    const payload = { ...form, distance_km: Number(form.distance_km),
      duration_minutes: Number(form.duration_minutes),
      latitude: form.latitude === "" ? null : Number(form.latitude),
      longitude: form.longitude === "" ? null : Number(form.longitude) };
    delete payload.id;
    try { await trailsApi.save(editing, payload); setForm(null); setNotice(editing ? "Trail updated." : "Trail created."); browse.change("page", "1"); browse.reload(); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  async function remove(id) {
    if (!window.confirm("Delete this trail? Trails linked to hikes or safety plans cannot be deleted.")) return;
    setBusy(true); setError("");
    try { await trailsApi.remove(id); setNotice("Trail deleted."); browse.change("page", "1"); browse.reload(); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return <div className="page">
    <div className="page-heading"><div><h1>Explore trails</h1><p>Find your next adventure.</p></div>
      {user ? <button onClick={() => edit(null)}>+ Add trail</button> : <Link to="/login">Log in to contribute</Link>}</div>
    {notice && <p className="success">{notice}</p>}{error && <p className="error" role="alert">{error}</p>}
    {form && user && <section className="card"><h2>{editing ? "Edit trail" : "Add a trail"}</h2><form onSubmit={save}>
      {[
        ["name", "Trail name"], ["location", "Location"], ["distance_km", "Distance (km)", "number"],
        ["duration_minutes", "Duration (minutes)", "number"], ["latitude", "Latitude (optional)", "number"],
        ["longitude", "Longitude (optional)", "number"]
      ].map(([field, label, type]) => <label key={field}>{label}<input type={type || "text"} value={form[field]}
        step={field === "duration_minutes" ? "1" : "any"} required={!["latitude", "longitude"].includes(field)}
        onChange={e => setForm({ ...form, [field]: e.target.value })}/></label>)}
      <label>Difficulty<select value={form.difficulty} onChange={e => setForm({ ...form, difficulty: e.target.value })}>
        {difficultyOptions.map(d => <option key={d}>{d}</option>)}
      </select></label>
      <label>Description<textarea required value={form.description} onChange={e => setForm({ ...form, description: e.target.value })}/></label>
      <div className="actions"><button disabled={busy}>Save trail</button><button type="button" className="secondary" onClick={() => setForm(null)}>Cancel</button></div>
    </form></section>}
    <SearchControls browse={browse} sortOptions={[["name", "Name A–Z"], ["-name", "Name Z–A"], ["distance_km", "Shortest distance"],
      ["-distance_km", "Longest distance"], ["duration_minutes", "Shortest duration"], ["-duration_minutes", "Longest duration"]]}>
      <label>Difficulty<select value={browse.params.get("difficulty") || ""} onChange={e => browse.change("difficulty", e.target.value)}>
        <option value="">All levels</option>{difficultyOptions.map(d => <option key={d}>{d}</option>)}</select></label>
      <label>Maximum distance<select value={browse.params.get("max_distance") || ""} onChange={e => browse.change("max_distance", e.target.value)}>
        <option value="">Any distance</option>{[5, 10, 15, 20, 30].map(n => <option key={n} value={n}>{n} km</option>)}</select></label>
    </SearchControls>
    {browse.loading ? <p>Loading trails...</p> : browse.error ? <p className="error" role="alert">{browse.error}</p> :
      browse.data?.results.length ? <div className="trail-grid">{browse.data.results.map(t => <article className="card trail-card" key={t.id}>
        <span className="tag">{t.difficulty}</span><h2>{t.name}</h2><p>{t.location}</p>
        <strong>{t.distance_km} km · {t.duration_minutes} min</strong><p>{t.description}</p>
        <div className="actions">
          {t.latitude != null && t.longitude != null && <Link to={`/map?trail=${t.id}`}>View on map</Link>}
          {user && <><Link to={`/safety?trail=${t.id}`}>Plan hike</Link><button className="secondary" disabled={busy} onClick={() => edit(t)}>Edit</button>
            <button className="danger" disabled={busy} onClick={() => remove(t.id)}>Delete</button></>}
        </div>
      </article>)}</div> : <p>No matching trails. Try changing your filters.</p>}
    <Pagination browse={browse}/>
  </div>;
}

export function MapPage() {
  const container = useRef(null);
  const [trails, setTrails] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [params] = useSearchParams();
  const focused = params.get("trail");
  useEffect(() => {
    let active = true;
    trailsApi.all().then(data => { if (active) setTrails(data); })
      .catch(err => { if (active) setError(err.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    const map = L.map(container.current, { zoomAnimation: false, fadeAnimation: false, markerZoomAnimation: false }).setView([43.16, 77.06], 11, { animate: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);
    const points = [];
    let selected;
    trails.forEach(t => {
      if (t.latitude == null || t.longitude == null) return;
      const coords = [t.latitude, t.longitude];
      const marker = L.circleMarker(coords, { radius: 9, color: "#ffffff", weight: 2, fillColor: "#B75C7C", fillOpacity: 1 }).addTo(map);
      const popup = document.createElement("div");
      popup.style.whiteSpace = "pre-line";
      popup.textContent = `${t.name}\nDifficulty: ${t.difficulty}\nDistance: ${t.distance_km} km\nDuration: ${t.duration_minutes} minutes\n${t.description}`;
      marker.bindPopup(popup);
      points.push(coords);
      if (String(t.id) === focused) selected = { marker, coords };
    });
    if (selected) { map.setView(selected.coords, 14, { animate: false }); selected.marker.openPopup(); }
    else if (points.length) map.fitBounds(points, { padding: [30, 30], maxZoom: 13, animate: false });
    return () => { map.stop(); map.remove(); };
  }, [trails, focused]);
  return <div className="page"><h1>Explore the map</h1>
    <p>Tap a pink marker to see the trail details.</p>
    <div className="trail-map" ref={container} aria-label="Interactive trail map"/>
    {error ? <p className="error">{error}</p> : <p>{loading ? "Loading trails..." : `${trails.filter(t => t.latitude != null && t.longitude != null).length} hiking trails shown`}</p>}
    <p className="muted">Trail markers are informational, not navigation instructions. Always check current conditions and use a dedicated offline map for hiking.</p>
    <Link to="/trails">Browse all trails</Link>
  </div>;
}

export function CommunityPage({ user }) {
  const browse = useBrowse(hikesApi.list);
  const [registrations, setRegistrations] = useState([]);
  const [joinId, setJoinId] = useState(null);
  const [nickname, setNickname] = useState("");
  const [show, setShow] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [people, setPeople] = useState({});
  useEffect(() => {
    let active = true;
    if (user) hikesApi.registrations().then(data => { if (active) setRegistrations(data); })
      .catch(err => { if (active) setError(err.message); });
    else setRegistrations([]);
    return () => { active = false; };
  }, [user]);
  async function join(e) {
    e.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      await hikesApi.join(joinId, { nickname, email: user.email, show_in_list: show });
      setRegistrations(await hikesApi.registrations()); setJoinId(null); browse.reload(); setNotice("You joined the hike.");
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function leave(id) {
    setBusy(true); setError("");
    try { await hikesApi.leave(id); setRegistrations(await hikesApi.registrations()); browse.reload(); setNotice("Registration cancelled."); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function participants(id) {
    try { const list = await hikesApi.participants(id); setPeople(old => ({ ...old, [id]: list })); }
    catch (err) { setError(err.message); }
  }
  return <div className="page"><div className="page-heading"><div><h1>Community hikes</h1><p>Find a group to hike with.</p></div>
    <Link className="button-link" to={user ? "/my-hikes" : "/login"}>Organize a hike</Link></div>
    {notice && <p className="success">{notice}</p>}{error && <p className="error" role="alert">{error}</p>}
    <SearchControls browse={browse} sortOptions={[["date", "Soonest"], ["-date", "Latest"], ["title", "Title A–Z"]]}>
      <label>Hike date<select value={browse.params.get("upcoming") || ""} onChange={e => browse.change("upcoming", e.target.value)}>
        <option value="">All hikes</option><option value="true">Upcoming</option></select></label>
    </SearchControls>
    {browse.loading ? <p>Loading hikes...</p> : browse.error ? <p className="error">{browse.error}</p> :
      browse.data?.results.length ? browse.data.results.map(h => {
        const registration = registrations.find(r => r.hike === h.id);
        return <article className="card" key={h.id}><h2>{h.title}</h2>
          <p>{h.trail_name} · {h.date} at {h.meeting_time.slice(0,5)}</p><p>Organizer: {h.organizer_name} · {h.spots_left} spots available</p><p>{h.description}</p>
          <div className="actions">
            {user ? registration ? <button className="secondary" disabled={busy} onClick={() => leave(registration.id)}>Leave hike</button> :
              <button disabled={busy || h.spots_left <= 0} onClick={() => {setJoinId(h.id); setNickname(user.username); setShow(false);}}>Join hike</button>
              : <Link to="/login">Log in to join</Link>}
            <button className="secondary" onClick={() => participants(h.id)}>View participants</button>
            {user && <Link to={`/safety?trail=${h.trail}`}>Create safety plan</Link>}
          </div>
          {people[h.id] && <p>{people[h.id].length ? people[h.id].map(p => p.nickname).join(", ") : "No public participants."}</p>}
          {joinId === h.id && <form className="join-form" onSubmit={join}>
            <label>Nickname<input required maxLength={40} value={nickname} onChange={e => setNickname(e.target.value)}/></label>
            {!user.email && <p className="error">Add your email in your profile first.</p>}
            <label className="check-label"><input type="checkbox" checked={show} onChange={e => setShow(e.target.checked)}/> Show my nickname publicly</label>
            <div className="actions"><button disabled={busy || !user.email}>Confirm join</button><button type="button" className="secondary" onClick={() => setJoinId(null)}>Cancel</button></div>
          </form>}
        </article>;
      }) : <p>No matching hikes.</p>}
    <Pagination browse={browse}/>
  </div>;
}
