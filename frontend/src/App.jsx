import React, {
  createContext,
  useContext,
  useEffect,
  useState,
} from "react";

import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useNavigate,
} from "react-router-dom";

import {
  api,
  clearTokens,
  hasToken,
  saveTokens,
  listAll,
} from "./api";


import { TrailsPage, MapPage, CommunityPage } from "./Explore";
import { SafetyPage, BuddyPage } from "./Safety";

const AuthContext = createContext(null);

function useAuth() {
  return useContext(AuthContext);
}


function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    async function restoreSession() {
      if (!hasToken()) {
        if (active) setLoading(false);
        return;
      }

      try {
        const account = await api("/api/auth/me/");
        if (active) setUser(account);
      } catch {
        clearTokens();
      } finally {
        if (active) setLoading(false);
      }
    }

    restoreSession();

    const expire = () => setUser(null);
    window.addEventListener("auth-expired", expire);

    return () => {
      active = false;
      window.removeEventListener("auth-expired", expire);
    };
  }, []);

  async function login(username, password) {
    const tokens = await api("/api/auth/login/", {
      method: "POST",
      body: { username, password },
      auth: false,
    });

    saveTokens(tokens);

    const account = await api("/api/auth/me/");
    setUser(account);
  }

  async function logout() {
    const refresh = sessionStorage.getItem("refresh");

    if (refresh && hasToken()) {
      try {
        await api("/api/auth/logout/", {
          method: "POST",
          body: { refresh },
        });
      } catch {
        // Always clear local tokens.
      }
    }

    clearTokens();
    setUser(null);
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        loading,
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}


function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();

  if (loading) {
    return <p className="message">Checking session...</p>;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return children;
}


function Navigation() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function signOut() {
    await logout();
    navigate("/login");
  }

  return (
    <header className="navigation">
      <Link className="logo" to="/">hertrail ♡</Link>

      <nav>
        <Link to="/">Home</Link>
        <Link to="/trails">Trails</Link>
        <Link to="/map">Map</Link>
        <Link to="/community">Community</Link>

        {user ? (
          <>
            <Link to="/profile">Profile</Link>
            <Link to="/my-hikes">My Hikes</Link>
            <Link to="/safety">Safety</Link>
            <button onClick={signOut}>Logout</button>
          </>
        ) : (
          <>
            <Link to="/login">Login</Link>
            <Link to="/signup">Sign up</Link>
          </>
        )}
      </nav>
    </header>
  );
}


function HomePage() {
  const { user } = useAuth();

  return (
    <section className="hero">
      <p className="eyebrow">HERTRAIL COMMUNITY</p>
      <h1>Your mountain adventures, together.</h1>

      <p>
        Explore trails, organize hikes, and manage
        your own hiking plans.
      </p>

      <Link
        className="button-link"
        to={user ? "/my-hikes" : "/signup"}
      >
        {user ? "Go to My Hikes" : "Join HerTrail"}
      </Link>
      <Link className="button-link secondary-link" to="/map">Explore trails</Link>
    </section>
  );
}


function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) {
    return <Navigate to="/profile" replace />;
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");

    try {
      await login(username, password);
      navigate("/profile");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <h1>Welcome back ♡</h1>

      <form onSubmit={submit}>
        <label>Username</label>
        <input
          value={username}
          onChange={e => setUsername(e.target.value)}
          required
        />

        <label>Password</label>
        <input
          type="password"
          value={password}
          onChange={e => setPassword(e.target.value)}
          required
        />

        {error && <p className="error">{error}</p>}

        <button disabled={busy}>
          {busy ? "Logging in..." : "Login"}
        </button>
      </form>

      <p>
        No account? <Link to="/signup">Sign up</Link>
      </p>
    </section>
  );
}


function SignupPage() {
  const navigate = useNavigate();

  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
  });

  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");

    try {
      await api("/api/auth/signup/", {
        method: "POST",
        body: form,
        auth: false,
      });

      navigate("/login");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <h1>Create your account ♡</h1>

      <form onSubmit={submit}>
        <label>Username</label>
        <input
          value={form.username}
          onChange={e => setForm({
            ...form,
            username: e.target.value,
          })}
          required
        />

        <label>Email</label>
        <input
          type="email"
          value={form.email}
          onChange={e => setForm({
            ...form,
            email: e.target.value,
          })}
          required
        />

        <label>Password</label>
        <input
          type="password"
          value={form.password}
          onChange={e => setForm({
            ...form,
            password: e.target.value,
          })}
          minLength={8}
          required
        />

        {error && <p className="error">{error}</p>}

        <button disabled={busy}>
          {busy ? "Creating..." : "Sign up"}
        </button>
      </form>
    </section>
  );
}


function ProfilePage() {
  const { user, setUser, logout } = useAuth();
  const navigate = useNavigate();

  const [username, setUsername] = useState(user.username);
  const [email, setEmail] = useState(user.email || "");

  const [passwords, setPasswords] = useState({
    old_password: "",
    new_password: "",
  });

  const [trails, setTrails] = useState([]);
  const [favorites, setFavorites] = useState([]);
  const [selectedTrail, setSelectedTrail] = useState("");

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function loadFavorites() {
    const [allTrails, saved] = await Promise.all([
      listAll("trails"),
      api("/api/auth/favorites/"),
    ]);

    setTrails(allTrails);
    setFavorites(saved);
  }

  useEffect(() => {
    let active = true;

    Promise.all([
      listAll("trails"),
      api("/api/auth/favorites/"),
    ])
      .then(([allTrails, saved]) => {
        if (active) {
          setTrails(allTrails);
          setFavorites(saved);
        }
      })
      .catch(err => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  async function saveProfile(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");

    try {
      const updated = await api("/api/auth/me/", {
        method: "PATCH",
        body: { username, email },
      });

      setUser(updated);
      setMessage("Profile updated successfully!");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function changePassword(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");

    try {
      await api("/api/auth/change-password/", {
        method: "POST",
        body: passwords,
      });

      await logout();
      navigate("/login");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function addFavorite() {
    if (!selectedTrail) return;

    setBusy(true);
    setError("");

    try {
      await api("/api/auth/favorites/", {
        method: "POST",
        body: { trail_id: Number(selectedTrail) },
      });

      await loadFavorites();
      setSelectedTrail("");
      setMessage("Trail added to favorites!");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function removeFavorite(id) {
    setBusy(true);
    setError("");

    try {
      await api(`/api/auth/favorites/${id}/`, {
        method: "DELETE",
      });

      await loadFavorites();
      setMessage("Favorite removed.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <h1>My Profile ♡</h1>
      <p>Welcome, {user.username}!</p>

      {error && <p className="error">{error}</p>}
      {message && <p className="success">{message}</p>}

      <section className="card">
        <h2>Account information</h2>
        <p>User ID: {user.id}</p>

        <form onSubmit={saveProfile}>
          <label>Username</label>
          <input
            value={username}
            onChange={e => setUsername(e.target.value)}
            required
          />

          <label>Email</label>
          <input
            type="email"
            value={email}
            onChange={e => setEmail(e.target.value)}
          />

          <button disabled={busy}>
            Save profile
          </button>
        </form>
      </section>

      <section className="card">
        <h2>Change password</h2>

        <form onSubmit={changePassword}>
          <label>Current password</label>
          <input
            type="password"
            value={passwords.old_password}
            onChange={e => setPasswords({
              ...passwords,
              old_password: e.target.value,
            })}
            required
          />

          <label>New password</label>
          <input
            type="password"
            value={passwords.new_password}
            onChange={e => setPasswords({
              ...passwords,
              new_password: e.target.value,
            })}
            required
          />

          <button disabled={busy}>
            Change password
          </button>
        </form>
      </section>

      <section className="card">
        <h2>Favorite trails ♡</h2>

        {loading ? (
          <p>Loading favorites...</p>
        ) : (
          <>
            <div className="inline-form">
              <select
                value={selectedTrail}
                onChange={e => setSelectedTrail(e.target.value)}
              >
                <option value="">Choose a trail</option>

                {trails
                  .filter(trail => !favorites.some(
                    favorite => favorite.id === trail.id
                  ))
                  .map(trail => (
                    <option key={trail.id} value={trail.id}>
                      {trail.name}
                    </option>
                  ))}
              </select>

              <button
                onClick={addFavorite}
                disabled={!selectedTrail || busy}
              >
                Add
              </button>
            </div>

            {favorites.length === 0 && (
              <p>No favorites yet.</p>
            )}

            {favorites.map(trail => (
              <div className="list-row" key={trail.id}>
                <span>{trail.name}</span>
                <button
                  className="secondary"
                  onClick={() => removeFavorite(trail.id)}
                  disabled={busy}
                >
                  Remove
                </button>
              </div>
            ))}
          </>
        )}
      </section>
    </div>
  );
}


const blankHike = {
  trail: "",
  title: "",
  date: "",
  meeting_time: "09:00",
  max_spots: 6,
  description: "",
};


function MyHikesPage() {
  const { user } = useAuth();

  const [hikes, setHikes] = useState([]);
  const [trails, setTrails] = useState([]);
  const [form, setForm] = useState({ ...blankHike });
  const [editingId, setEditingId] = useState(null);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function loadData() {
    const [allHikes, allTrails] = await Promise.all([
      listAll("hikes", { mine: true }),
      listAll("trails"),
    ]);

    setHikes(allHikes);
    setTrails(allTrails);
  }

  useEffect(() => {
    let active = true;

    Promise.all([
      listAll("hikes", { mine: true }),
      listAll("trails"),
    ])
      .then(([allHikes, allTrails]) => {
        if (active) {
          setHikes(allHikes);
          setTrails(allTrails);
        }
      })
      .catch(err => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const myHikes = hikes.filter(
    hike => hike.created_by === user.id
  );

  async function saveHike(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");

    const payload = {
      ...form,
      trail: Number(form.trail),
      max_spots: Number(form.max_spots),
      organizer_name: user.username,
    };

    try {
      if (editingId) {
        await api(`/api/v2/hikes/${editingId}/`, {
          method: "PATCH",
          body: payload,
        });

        setMessage("Hike updated!");
      } else {
        await api("/api/v2/hikes/", {
          method: "POST",
          body: payload,
        });

        setMessage("Hike created!");
      }

      setForm({ ...blankHike });
      setEditingId(null);
      await loadData();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function editHike(hike) {
    setEditingId(hike.id);

    setForm({
      trail: String(hike.trail),
      title: hike.title,
      date: hike.date,
      meeting_time: hike.meeting_time.slice(0, 5),
      max_spots: hike.max_spots,
      description: hike.description || "",
    });

    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function deleteHike(id) {
    if (!window.confirm("Delete this group hike?")) {
      return;
    }

    setBusy(true);
    setError("");

    try {
      await api(`/api/v2/hikes/${id}/`, {
        method: "DELETE",
      });

      if (editingId === id) {
        setEditingId(null);
        setForm({ ...blankHike });
      }

      await loadData();
      setMessage("Hike deleted.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <h1>My Hikes ♡</h1>
      <p>Create and manage your own group hikes.</p>

      {error && <p className="error">{error}</p>}
      {message && <p className="success">{message}</p>}

      <section className="card">
        <h2>
          {editingId ? "Edit group hike" : "Create group hike"}
        </h2>

        <form onSubmit={saveHike}>
          <label>Trail</label>

          <select
            value={form.trail}
            onChange={e => setForm({
              ...form,
              trail: e.target.value,
            })}
            required
          >
            <option value="">Choose a trail</option>
            {trails.map(trail => (
              <option key={trail.id} value={trail.id}>
                {trail.name}
              </option>
            ))}
          </select>

          <label>Title</label>
          <input
            value={form.title}
            onChange={e => setForm({
              ...form,
              title: e.target.value,
            })}
            required
          />

          <label>Date</label>
          <input
            type="date"
            value={form.date}
            onChange={e => setForm({
              ...form,
              date: e.target.value,
            })}
            required
          />

          <label>Meeting time</label>
          <input
            type="time"
            value={form.meeting_time}
            onChange={e => setForm({
              ...form,
              meeting_time: e.target.value,
            })}
            required
          />

          <label>Maximum spots</label>
          <input
            type="number"
            min="2"
            max="12"
            value={form.max_spots}
            onChange={e => setForm({
              ...form,
              max_spots: e.target.value,
            })}
            required
          />

          <label>Description</label>
          <textarea
            value={form.description}
            onChange={e => setForm({
              ...form,
              description: e.target.value,
            })}
          />

          <div className="actions">
            <button disabled={busy}>
              {busy
                ? "Saving..."
                : editingId
                  ? "Save changes"
                  : "Create hike"}
            </button>

            {editingId && (
              <button
                type="button"
                className="secondary"
                onClick={() => {
                  setEditingId(null);
                  setForm({ ...blankHike });
                }}
              >
                Cancel editing
              </button>
            )}
          </div>
        </form>
      </section>

      <section className="card">
        <h2>Your group hikes</h2>

        {loading ? (
          <p>Loading hikes...</p>
        ) : myHikes.length === 0 ? (
          <p>You haven't created any hikes yet.</p>
        ) : (
          myHikes.map(hike => (
            <div className="hike-card" key={hike.id}>
              <h3>{hike.title}</h3>

              <p>
                {hike.trail_name} · {hike.date}
              </p>

              <p>
                {hike.spots_left} spots available
              </p>

              <div className="actions">
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() => editHike(hike)}
                >
                  Edit
                </button>

                <button
                  className="danger"
                  disabled={busy}
                  onClick={() => deleteHike(hike.id)}
                >
                  Delete
                </button>
              </div>
            </div>
          ))
        )}
      </section>
    </div>
  );
}


function AppRoutes() {
  const { user } = useAuth();
  return (
    <>
      <Navigation />

      <main>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/trails" element={<TrailsPage user={user} />} />
          <Route path="/map" element={<MapPage />} />
          <Route path="/community" element={<CommunityPage user={user} />} />
          <Route path="/safety" element={<ProtectedRoute><SafetyPage user={user} /></ProtectedRoute>} />
          <Route path="/buddy/:token" element={<BuddyPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />

          <Route
            path="/profile"
            element={
              <ProtectedRoute>
                <ProfilePage />
              </ProtectedRoute>
            }
          />

          <Route
            path="/my-hikes"
            element={
              <ProtectedRoute>
                <MyHikesPage />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  );
}


export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}