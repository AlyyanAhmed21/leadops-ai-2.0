import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Activity, ArrowDownUp, Bot, Building2, Check, ChevronDown, CircleAlert,
  Clock3, Filter, Flame, LayoutDashboard, LoaderCircle, Plus, RefreshCw,
  Search, Sparkles, Target, Users, X
} from 'lucide-react';

const API = '/api/v1';
const QUALIFY_URL = '/n8n/webhook/leadops-qualify';

function getErrorMessage(error) {
  return error?.message || 'Something went wrong. Please try again.';
}

async function request(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(options.headers || {})
    }
  });
  const text = await response.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!response.ok) {
    const detail = data?.detail || data?.message || (typeof data === 'string' ? data : response.statusText);
    throw new Error(`${response.status}: ${typeof detail === 'string' ? detail : JSON.stringify(detail)}`);
  }
  return data;
}

function scoreOf(lead) {
  return typeof lead.score === 'number' ? lead.score : 0;
}

function TierPill({ tier }) {
  const value = (tier || 'unscored').toLowerCase();
  return <span className={`tier-pill tier-${value}`}>{value}</span>;
}

function StatusPill({ status }) {
  const value = (status || 'new').replaceAll('_', ' ');
  return <span className="status-pill">{value}</span>;
}

function StatCard({ icon: Icon, label, value, detail, tone = 'blue' }) {
  return (
    <article className="stat-card">
      <div className={`stat-icon ${tone}`}><Icon size={19} /></div>
      <div className="stat-copy">
        <div className="stat-label">{label}</div>
        <div className="stat-value">{value}</div>
        <div className="stat-detail">{detail}</div>
      </div>
    </article>
  );
}

function CreateLeadModal({ onClose, onCreated }) {
  const [form, setForm] = useState({
    first_name: '', last_name: '', email: '', company: '', job_title: '', phone: '', website: '', qualification_notes: '', source: 'dashboard'
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const change = (event) => setForm({ ...form, [event.target.name]: event.target.value });

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      const payload = { ...form };
      for (const key of Object.keys(payload)) {
        if (!payload[key].trim()) payload[key] = null;
      }
      payload.first_name = form.first_name.trim();
      payload.last_name = form.last_name.trim();
      payload.email = form.email.trim();
      payload.source = form.source?.trim() || 'dashboard';
      const created = await request(`${API}/leads`, { method: 'POST', body: JSON.stringify(payload) });
      onCreated(created);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section className="modal" role="dialog" aria-modal="true" aria-labelledby="create-title">
        <div className="modal-head">
          <div><div className="eyebrow">LEAD MANAGEMENT</div><h2 id="create-title">Add a lead</h2></div>
          <button className="icon-button" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </div>
        <form onSubmit={submit}>
          <div className="form-grid">
            <label>First name *<input name="first_name" required value={form.first_name} onChange={change} placeholder="Sarah" /></label>
            <label>Last name *<input name="last_name" required value={form.last_name} onChange={change} placeholder="Mitchell" /></label>
            <label className="span-two">Email *<input name="email" type="email" required value={form.email} onChange={change} placeholder="sarah@company.com" /></label>
            <label>Company<input name="company" value={form.company} onChange={change} placeholder="Company name" /></label>
            <label>Job title<input name="job_title" value={form.job_title} onChange={change} placeholder="Operations Director" /></label>
            <label>Phone<input name="phone" value={form.phone} onChange={change} placeholder="+1 555 0100" /></label>
            <label>Website<input name="website" value={form.website} onChange={change} placeholder="https://company.com" /></label>
            <label className="span-two">Qualification notes<textarea name="qualification_notes" value={form.qualification_notes} onChange={change} rows={4} placeholder="Budget, decision-making role, business need, buying timeline, or discovery-call notes." /></label>
          </div>
          {error && <div className="inline-error"><CircleAlert size={16} />{error}</div>}
          <div className="modal-actions">
            <button type="button" className="button secondary" onClick={onClose}>Cancel</button>
            <button type="submit" className="button primary" disabled={saving}>
              {saving ? <LoaderCircle className="spin" size={16} /> : <Plus size={16} />} Create lead
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}

export default function App() {
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [search, setSearch] = useState('');
  const [tierFilter, setTierFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sort, setSort] = useState('newest');
  const [creating, setCreating] = useState(false);
  const [qualifying, setQualifying] = useState({});
  const [notice, setNotice] = useState(null);

  const loadLeads = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const data = await request(`${API}/leads?limit=100`);
      setLeads(Array.isArray(data) ? data : data?.items || []);
    } catch (error) {
      setLoadError(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadLeads(); }, [loadLeads]);

  const stats = useMemo(() => ({
    total: leads.length,
    qualified: leads.filter((lead) => ['qualified', 'contacted', 'replied', 'meeting_booked', 'converted'].includes(lead.status)).length,
    hot: leads.filter((lead) => lead.tier === 'hot').length,
    cold: leads.filter((lead) => lead.tier === 'cold').length
  }), [leads]);

  const visibleLeads = useMemo(() => {
    const term = search.trim().toLowerCase();
    const filtered = leads.filter((lead) => {
      const haystack = [lead.first_name, lead.last_name, lead.email, lead.company, lead.job_title].filter(Boolean).join(' ').toLowerCase();
      return (!term || haystack.includes(term))
        && (tierFilter === 'all' || (lead.tier || 'unscored') === tierFilter)
        && (statusFilter === 'all' || lead.status === statusFilter);
    });
    return filtered.sort((a, b) => {
      if (sort === 'score') return scoreOf(b) - scoreOf(a);
      return new Date(b.created_at || 0).getTime() - new Date(a.created_at || 0).getTime();
    });
  }, [leads, search, tierFilter, statusFilter, sort]);

  async function qualifyLead(lead) {
    setQualifying((prev) => ({ ...prev, [lead.id]: true }));
    setNotice(null);
    try {
      const response = await request(QUALIFY_URL, {
        method: 'POST',
        body: JSON.stringify({ lead_id: lead.id, request_id: `dashboard-${lead.id}-${Date.now()}` })
      });
      setNotice({ type: 'success', text: response?.message || `Qualification completed for ${lead.first_name} ${lead.last_name}.` });
      await loadLeads();
    } catch (error) {
      setNotice({ type: 'error', text: `Qualification failed: ${getErrorMessage(error)}. If n8n is in test mode, click “Listen for test event” and try again.` });
    } finally {
      setQualifying((prev) => ({ ...prev, [lead.id]: false }));
    }
  }

  async function editQualificationNotes(lead) {
    const notes = window.prompt(
      `Edit qualification notes for ${lead.first_name} ${lead.last_name}:`,
      lead.qualification_notes || ''
    );
    if (notes === null) return;
    try {
      const updated = await request(`${API}/leads/${lead.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ qualification_notes: notes.trim() || null })
      });
      setLeads((prev) => prev.map((item) => item.id === updated.id ? updated : item));
      setNotice({ type: 'success', text: `Qualification notes saved for ${lead.first_name} ${lead.last_name}.` });
    } catch (error) {
      setNotice({ type: 'error', text: `Could not save qualification notes: ${getErrorMessage(error)}` });
    }
  }

  function onCreated(lead) {
    setCreating(false);
    setLeads((prev) => [lead, ...prev.filter((item) => item.id !== lead.id)]);
    setNotice({ type: 'success', text: `Lead ${lead.first_name} ${lead.last_name} created.` });
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Target size={21} /></div>
          <div><div className="brand-name">LeadOps<span>AI</span></div><div className="brand-sub">REVENUE WORKSPACE</div></div>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav">
          <a className="nav-item active" href="#dashboard"><LayoutDashboard size={18} />Dashboard</a>
          <a className="nav-item" href="#leads"><Users size={18} />Leads <span className="nav-count">{leads.length}</span></a>
          <a className="nav-item" href="#activity"><Activity size={18} />Activity</a>
        </nav>
        <div className="sidebar-bottom">
          <div className="system-status"><span className="status-dot" /><div><strong>Local services</strong><small>FastAPI · n8n · Gemini</small></div></div>
          <div className="sidebar-version">LEADOPS AI <span>v0.1.0</span></div>
        </div>
      </aside>

      <main className="main-area" id="dashboard">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> <strong>Dashboard</strong></div>
          <div className="topbar-right"><span className="environment"><span className="status-dot" />LOCAL ENVIRONMENT</span><div className="avatar">LA</div></div>
        </header>

        <div className="page-content">
          <section className="page-heading">
            <div><div className="eyebrow">OVERVIEW</div><h1>Lead intelligence</h1><p>Manage prospects, run AI qualification, and track lead readiness.</p></div>
            <div className="heading-actions">
              <button className="button secondary" onClick={loadLeads} disabled={loading}><RefreshCw size={16} className={loading ? 'spin' : ''} />Refresh</button>
              <button className="button primary" onClick={() => setCreating(true)}><Plus size={17} /> Add lead</button>
            </div>
          </section>

          {notice && <div className={`notice ${notice.type}`}><div>{notice.type === 'success' ? <Check size={17} /> : <CircleAlert size={17} />}</div><span>{notice.text}</span><button className="icon-button" onClick={() => setNotice(null)} aria-label="Dismiss"><X size={16} /></button></div>}
          {loadError && <div className="notice error"><CircleAlert size={17} /><span><strong>Could not load leads.</strong> {loadError}<br />Make sure FastAPI is running at 127.0.0.1:8000.</span><button className="button secondary small" onClick={loadLeads}>Retry</button></div>}

          <section className="stats-grid">
            <StatCard icon={Users} label="Total leads" value={loading ? '—' : stats.total} detail="All records in workspace" tone="blue" />
            <StatCard icon={Sparkles} label="Processed leads" value={loading ? '—' : stats.qualified} detail="Qualification workflow completed" tone="violet" />
            <StatCard icon={Flame} label="Hot prospects" value={loading ? '—' : stats.hot} detail="Score of 75 or higher" tone="orange" />
            <StatCard icon={Target} label="Cold prospects" value={loading ? '—' : stats.cold} detail="Score below 50" tone="cyan" />
          </section>

          <section className="panel" id="leads">
            <div className="panel-heading">
              <div><h2>Leads</h2><p>Review and qualify your prospects.</p></div>
              <div className="table-tools">
                <label className="search-box"><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search leads..." /></label>
                <label className="select-box"><Filter size={15} /><select value={tierFilter} onChange={(event) => setTierFilter(event.target.value)} aria-label="Filter by tier"><option value="all">All tiers</option><option value="hot">Hot</option><option value="warm">Warm</option><option value="cold">Cold</option><option value="unscored">Unscored</option></select><ChevronDown size={14} /></label>
                <label className="select-box"><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label="Filter by status"><option value="all">All statuses</option><option value="new">New</option><option value="qualified">Qualified</option><option value="contacted">Contacted</option><option value="replied">Replied</option><option value="meeting_booked">Meeting booked</option><option value="converted">Converted</option><option value="disqualified">Disqualified</option><option value="archived">Archived</option></select><ChevronDown size={14} /></label>
                <button className="icon-button sort-button" onClick={() => setSort(sort === 'newest' ? 'score' : 'newest')} title={sort === 'newest' ? 'Sort by score' : 'Sort newest first'}><ArrowDownUp size={16} /></button>
              </div>
            </div>

            <div className="table-wrap">
              <table>
                <thead><tr><th>LEAD</th><th>COMPANY</th><th>STATUS</th><th>AI SCORE</th><th>TIER</th><th>CREATED</th><th className="action-col">ACTION</th></tr></thead>
                <tbody>
                  {loading && <tr><td colSpan="7" className="empty-state"><LoaderCircle className="spin" size={20} /> Loading leads...</td></tr>}
                  {!loading && !loadError && visibleLeads.length === 0 && <tr><td colSpan="7" className="empty-state"><Users size={22} />No leads match your filters.</td></tr>}
                  {!loading && visibleLeads.map((lead) => (
                    <tr key={lead.id}>
                      <td><div className="lead-cell"><div className="lead-avatar">{`${lead.first_name?.[0] || '?'}${lead.last_name?.[0] || ''}`.toUpperCase()}</div><div><strong>{lead.first_name} {lead.last_name}</strong><small>{lead.email}</small></div></div></td>
                      <td><div className="company-cell"><strong>{lead.company || '—'}</strong><small>{lead.job_title || '—'}</small></div></td>
                      <td><StatusPill status={lead.status} /></td>
                      <td><div className="score-cell"><strong>{lead.score ?? '—'}</strong><div className="score-track"><span style={{ width: `${Math.max(0, Math.min(100, scoreOf(lead)))}%` }} /></div></div></td>
                      <td><TierPill tier={lead.tier} /></td>
                      <td className="date-cell">{lead.created_at ? new Date(lead.created_at).toLocaleDateString() : '—'}</td>
                      <td className="action-col"><button className="qualify-button" onClick={() => editQualificationNotes(lead)} title="Edit qualification notes">Notes</button> <button className="qualify-button" onClick={() => qualifyLead(lead)} disabled={!!qualifying[lead.id]}>{qualifying[lead.id] ? <LoaderCircle size={14} className="spin" /> : <Bot size={15} />}{qualifying[lead.id] ? 'Running' : 'Qualify'}</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="table-footer"><span>Showing <strong>{visibleLeads.length}</strong> of <strong>{leads.length}</strong> leads</span><span><span className="status-dot" /> Connected to local API</span></div>
          </section>

          <section className="bottom-grid" id="activity">
            <article className="panel activity-panel">
              <div className="panel-heading"><div><h2>Recent leads</h2><p>Latest records added to your workspace.</p></div><Clock3 size={18} className="muted-icon" /></div>
              {leads.slice().sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0)).slice(0, 4).map((lead) => (
                <div className="activity-row" key={lead.id}><div className="activity-icon"><Building2 size={16} /></div><div className="activity-text"><strong>{lead.first_name} {lead.last_name}</strong><small>{lead.company || lead.email}</small></div><span className="activity-time">{lead.created_at ? new Date(lead.created_at).toLocaleDateString() : ''}</span></div>
              ))}
              {!loading && leads.length === 0 && <div className="activity-empty">New leads will appear here.</div>}
            </article>
            <article className="workflow-card">
              <div className="workflow-glow" />
              <div className="workflow-top"><div className="workflow-icon"><Sparkles size={19} /></div><span className="workflow-label">AI WORKFLOW</span></div>
              <h2>Qualify smarter.</h2><p>Run BANT qualification with Gemini and save structured results to your lead records.</p>
              <div className="workflow-steps"><span><i>01</i> Fetch lead</span><span><i>02</i> Analyze with Gemini</span><span><i>03</i> Save score</span></div>
              <div className="workflow-footer"><span><span className="status-dot" /> Ready to run</span><span>FastAPI + n8n</span></div>
            </article>
          </section>
          <footer className="page-footer">LeadOps AI <span>·</span> Local development workspace</footer>
        </div>
      </main>
      {creating && <CreateLeadModal onClose={() => setCreating(false)} onCreated={onCreated} />}
    </div>
  );
}
