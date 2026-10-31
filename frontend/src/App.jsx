import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Activity, ArrowDownUp, Bot, Building2, Check, ChevronDown, CircleAlert,
  Clock3, Filter, Flame, LayoutDashboard, LoaderCircle, Plus, RefreshCw,
  Search, Sparkles, Target, Users, X, ExternalLink, RotateCw, BriefcaseBusiness, Settings2, BarChart3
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
        if (typeof payload[key] === 'string' && !payload[key].trim()) payload[key] = null;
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
          </div>
          <label className="notes-field">Qualification notes<textarea name="qualification_notes" value={form.qualification_notes} onChange={change} maxLength={12000} rows={4} placeholder="Budget, decision-making authority, business need, timeline, and supporting evidence…" /></label>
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
  const [analytics, setAnalytics] = useState(null);
  const [analyticsError, setAnalyticsError] = useState('');
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [search, setSearch] = useState('');
  const [tierFilter, setTierFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sort, setSort] = useState('newest');
  const [creating, setCreating] = useState(false);
  const [qualifying, setQualifying] = useState({});
  const [notice, setNotice] = useState(null);
  const [selectedLead, setSelectedLead] = useState(null);
  const [leadDetail, setLeadDetail] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [hubspotStatus, setHubspotStatus] = useState(null);
  const [operationsError, setOperationsError] = useState('');
  const [operationsLoading, setOperationsLoading] = useState(false);
  const [syncing, setSyncing] = useState({});
  const [view, setView] = useState('dashboard');
  const [icpName, setIcpName] = useState('Default ICP');
  const [icpCriteria, setIcpCriteria] = useState('{\n  "target_industries": [],\n  "target_job_roles": [],\n  "company_size": "",\n  "priority_needs": [],\n  "budget_guidance": "",\n  "timeline_guidance": ""\n}');
  const [icpState, setIcpState] = useState({ loading: false, saving: false, error: '', saved: '' });
  const [qualificationReport, setQualificationReport] = useState(null);
  const [qualificationReportError, setQualificationReportError] = useState('');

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

  const loadAnalytics = useCallback(async () => {
    setAnalyticsError('');
    try {
      const data = await request(`${API}/leads/analytics/summary`);
      setAnalytics(data);
    } catch (error) {
      setAnalyticsError(getErrorMessage(error));
    }
  }, []);

  const loadICP = useCallback(async () => {
    setIcpState(state => ({ ...state, loading: true, error: '' }));
    try {
      const data = await request(`${API}/leads/qualification/icp`);
      setIcpName(data.name || 'Default ICP');
      setIcpCriteria(JSON.stringify(data.criteria || {}, null, 2));
      setIcpState(state => ({ ...state, loading: false }));
    } catch (error) {
      setIcpState(state => ({ ...state, loading: false, error: getErrorMessage(error) }));
    }
  }, []);

  const loadQualificationReport = useCallback(async () => {
    setQualificationReportError('');
    try { setQualificationReport(await request(`${API}/leads/analytics/qualification-report`)); }
    catch (error) { setQualificationReportError(getErrorMessage(error)); }
  }, []);

  async function saveICP(event) {
    event.preventDefault();
    setIcpState(state => ({ ...state, saving: true, error: '', saved: '' }));
    try {
      const criteria = JSON.parse(icpCriteria);
      if (!criteria || Array.isArray(criteria) || typeof criteria !== 'object') throw new Error('Criteria must be a JSON object.');
      const saved = await request(`${API}/leads/qualification/icp`, { method: 'PUT', body: JSON.stringify({ name: icpName, criteria }) });
      setIcpCriteria(JSON.stringify(saved.criteria, null, 2));
      setIcpState(state => ({ ...state, saving: false, saved: 'ICP profile saved. New workflow runs will read these criteria.' }));
    } catch (error) { setIcpState(state => ({ ...state, saving: false, error: getErrorMessage(error) })); }
  }

  const loadOperations = useCallback(async () => {
    setOperationsLoading(true);
    setOperationsError('');
    try {
      const [jobData, hs] = await Promise.all([
        request(API + '/integrations/jobs?limit=50'),
        request(API + '/integrations/hubspot/status')
      ]);
      setJobs(Array.isArray(jobData) ? jobData : []);
      setHubspotStatus(hs);
    } catch (error) {
      setOperationsError(getErrorMessage(error));
    } finally {
      setOperationsLoading(false);
    }
  }, []);
  const refreshDashboard = useCallback(() => {
    loadLeads();
    loadAnalytics();
    loadOperations();
  }, [loadLeads, loadAnalytics, loadOperations]);

  useEffect(() => {
    refreshDashboard();
    loadICP();
    loadQualificationReport();
  }, [refreshDashboard, loadICP, loadQualificationReport]);

  async function openLead(lead) {
    setSelectedLead(lead); setLeadDetail({ loading: true });
    try { const [current, results, activities, jobData, sync] = await Promise.all([request(`${API}/leads/${lead.id}`), request(`${API}/leads/${lead.id}/qualification-results`).catch(() => []), request(`${API}/leads/${lead.id}/activities`).catch(() => []), request(`${API}/leads/${lead.id}/qualification-jobs`).catch(() => []), request(`${API}/integrations/hubspot/leads/${lead.id}`).catch(() => ({status:'unavailable'}))]); setLeadDetail({lead:current, results, activities, jobs:jobData, sync}); } catch (error) { setLeadDetail({ error: getErrorMessage(error) }); }
  }

  async function syncHubSpot(lead) {
    setSyncing(prev => ({...prev, [lead.id]: true}));
    try { const result = await request(`${API}/integrations/hubspot/leads/${lead.id}/sync`, {method:'POST'}); setNotice({type:'success', text:`HubSpot sync ${result.status}. Contact ID: ${result.hubspot_contact_id}`}); await loadOperations(); if (selectedLead?.id === lead.id) await openLead(lead); } catch (error) { setNotice({type:'error', text:`HubSpot sync failed: ${getErrorMessage(error)}`}); await loadOperations(); } finally { setSyncing(prev => ({...prev, [lead.id]: false})); }
  }



  const stats = useMemo(() => {
    const tiers = [
      { label: 'Hot', key: 'hot', color: '#ff927e' },
      { label: 'Warm', key: 'warm', color: '#ffc477' },
      { label: 'Cold', key: 'cold', color: '#83bdf2' },
      { label: 'Unscored', key: 'unscored', color: '#78849a' },
    ].map((item) => ({
      ...item,
      count:
        item.key === 'unscored'
          ? Math.max(
              0,
              (analytics?.total_leads ?? leads.length) -
                (analytics?.scored_leads ??
                  leads.filter((lead) => typeof lead.score === 'number').length)
            )
          : analytics
            ? analytics.tier_counts?.[item.key] ?? 0
            : leads.filter((lead) => lead.tier === item.key).length,
    }));

    const statusLabels = {
      new: 'New',
      enriched: 'Enriched',
      qualified: 'Qualified',
      contacted: 'Contacted',
      replied: 'Replied',
      meeting_booked: 'Meeting booked',
      converted: 'Converted',
      disqualified: 'Disqualified',
      archived: 'Archived',
    };

    const statuses = Object.entries(statusLabels).map(([key, label]) => ({
      key,
      label,
      count: analytics
        ? analytics.status_counts?.[key] ?? 0
        : leads.filter((lead) => lead.status === key).length,
    }));

    const scoredLeads = leads.filter(
      (lead) => typeof lead.score === 'number'
    );

    return {
      total: analytics?.total_leads ?? leads.length,
      qualified: analytics
        ? ['qualified', 'contacted', 'replied', 'meeting_booked', 'converted']
            .reduce(
              (sum, status) => sum + (analytics.status_counts?.[status] ?? 0),
              0
            )
        : leads.filter((lead) =>
            ['qualified', 'contacted', 'replied', 'meeting_booked', 'converted']
              .includes(lead.status)
          ).length,
      hot: analytics
        ? analytics.tier_counts?.hot ?? 0
        : leads.filter((lead) => lead.tier === 'hot').length,
      cold: analytics
        ? analytics.tier_counts?.cold ?? 0
        : leads.filter((lead) => lead.tier === 'cold').length,
      tiers,
      statuses: statuses.filter((item) => item.count > 0),
      scored: analytics?.scored_leads ?? scoredLeads.length,
      averageScore: analytics
        ? analytics.average_score
        : scoredLeads.length
          ? Math.round(
              scoredLeads.reduce((sum, lead) => sum + lead.score, 0) /
                scoredLeads.length
            )
          : null,
    };
  }, [leads, analytics]);

  const creationTrend = useMemo(() => {
    const points = Array.isArray(analytics?.creation_trend)
      ? analytics.creation_trend
      : [];
    const maxCount = Math.max(1, ...points.map((point) => Number(point.count) || 0));
    const totalCreated = points.reduce(
      (sum, point) => sum + (Number(point.count) || 0),
      0
    );
    return { points, maxCount, totalCreated };
  }, [analytics]);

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
      await Promise.all([loadLeads(), loadAnalytics(), loadOperations()]);
    } catch (error) {
      setNotice({ type: 'error', text: `Qualification failed: ${getErrorMessage(error)}. If n8n is in test mode, click “Listen for test event” and try again.` });
    } finally {
      setQualifying((prev) => ({ ...prev, [lead.id]: false }));
    }
  }

  function onCreated(lead) {
    setCreating(false);
    setLeads((prev) => [lead, ...prev.filter((item) => item.id !== lead.id)]);
    setNotice({ type: 'success', text: `Lead ${lead.first_name} ${lead.last_name} created.` });
    loadAnalytics();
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
          <button className={`nav-item ${view === 'dashboard' ? 'active' : ''}`} onClick={() => setView('dashboard')}><LayoutDashboard size={18} />Dashboard</button>
          <button className={`nav-item ${view === 'leads' ? 'active' : ''}`} onClick={() => setView('leads')}><Users size={18} />Leads <span className="nav-count">{leads.length}</span></button>
          <button className={`nav-item ${view === 'operations' ? 'active' : ''}`} onClick={() => setView('operations')}><Activity size={18} />Operations</button>
          <button className={`nav-item ${view === 'analytics' ? 'active' : ''}`} onClick={() => { setView('analytics'); loadQualificationReport(); }}><BarChart3 size={18} />Analytics</button>
          <button className={`nav-item ${view === 'icp' ? 'active' : ''}`} onClick={() => setView('icp')}><Settings2 size={18} />ICP settings</button>
        </nav>
        <div className="sidebar-bottom">
          <div className="system-status"><span className="status-dot" /><div><strong>Local services</strong><small>FastAPI · n8n · Gemini</small></div></div>
          <div className="sidebar-version">LEADOPS AI <span>v0.1.0</span></div>
        </div>
      </aside>

      <main className="main-area" id="dashboard">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> <strong>{view === 'dashboard' ? 'Dashboard' : view === 'leads' ? 'Leads' : view === 'operations' ? 'Operations' : view === 'analytics' ? 'Analytics' : 'ICP settings'}</strong></div>
          <div className="topbar-right"><span className="environment"><span className="status-dot" />LOCAL ENVIRONMENT</span><div className="avatar">LA</div></div>
        </header>

        <div className="page-content">
          <section className="page-heading">
            <div><div className="eyebrow">OVERVIEW</div><h1>Lead intelligence</h1><p>Manage prospects, run AI qualification, and track lead readiness.</p></div>
            <div className="heading-actions">
              <button className="button secondary" onClick={refreshDashboard} disabled={loading || operationsLoading}><RefreshCw size={16} className={loading ? 'spin' : ''} />Refresh</button>
              <button className="button primary" onClick={() => setCreating(true)}><Plus size={17} /> Add lead</button>
            </div>
          </section>

          {notice && <div className={`notice ${notice.type}`}><div>{notice.type === 'success' ? <Check size={17} /> : <CircleAlert size={17} />}</div><span>{notice.text}</span><button className="icon-button" onClick={() => setNotice(null)} aria-label="Dismiss"><X size={16} /></button></div>}
          {loadError && <div className="notice error"><CircleAlert size={17} /><span><strong>Could not load leads.</strong> {loadError}<br />Make sure FastAPI is running at 127.0.0.1:8000.</span><button className="button secondary small" onClick={loadLeads}>Retry</button></div>}

          <section className="stats-grid" style={{display: view === 'dashboard' ? 'grid' : 'none'}}>
            <StatCard icon={Users} label="Total leads" value={loading ? '—' : stats.total} detail="Across the full database" tone="blue" />
            <StatCard icon={Sparkles} label="Processed leads" value={loading ? '—' : stats.qualified} detail="Qualification workflow completed" tone="violet" />
            <StatCard icon={Flame} label="Hot prospects" value={loading ? '—' : stats.hot} detail="Score of 75 or higher" tone="orange" />
            <StatCard icon={Target} label="Cold prospects" value={loading ? '—' : stats.cold} detail="Score below 50" tone="cyan" />
          </section>
          
          <section className="analytics-grid" style={{display: view === 'dashboard' ? 'grid' : 'none'}}>
            <article className="panel analytics-panel">
              <div className="panel-heading">
                <div>
                  <h2>Lead distribution</h2>
                  <p>Prospect tiers across all leads</p>
                </div>
                <span className="analytics-tag">BY TIER</span>
              </div>

              <div className="tier-chart">
                <div className="tier-donut-wrap">
                  <svg
                    className="tier-donut"
                    viewBox="0 0 160 160"
                    role="img"
                    aria-label="Lead distribution by tier"
                  >
                    <circle
                      cx="80"
                      cy="80"
                      r="58"
                      fill="none"
                      stroke="rgba(148, 163, 184, 0.12)"
                      strokeWidth="17"
                    />
                    {stats.tiers.reduce(
                      (chart, tier) => {
                        const circumference = 2 * Math.PI * 58;
                        const fraction = stats.total ? tier.count / stats.total : 0;
                        const segment = fraction * circumference;

                        chart.elements.push(
                          <circle
                            key={tier.key}
                            cx="80"
                            cy="80"
                            r="58"
                            fill="none"
                            stroke={tier.color}
                            strokeWidth="17"
                            strokeDasharray={`${segment} ${circumference - segment}`}
                            strokeDashoffset={-chart.offset}
                            transform="rotate(-90 80 80)"
                            strokeLinecap="butt"
                          />
                        );

                        chart.offset += segment;
                        return chart;
                      },
                      { elements: [], offset: 0 }
                    ).elements}
                  </svg>

                  <div className="tier-donut-center">
                    <strong>{stats.total}</strong>
                    <span>Leads</span>
                  </div>
                </div>

                <div className="tier-legend">
                  {stats.tiers.map((tier) => (
                    <div className="tier-legend-item" key={tier.key}>
                      <span
                        className="tier-legend-dot"
                        style={{ backgroundColor: tier.color }}
                      />
                      <span className="tier-legend-label">{tier.label}</span>
                      <strong>{tier.count}</strong>
                      <span className="tier-legend-percent">
                        {stats.total
                          ? Math.round((tier.count / stats.total) * 100)
                          : 0}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </article>

            <article className="panel analytics-panel">
              <div className="panel-heading">
                <div>
                  <h2>Pipeline overview</h2>
                  <p>Current status across all leads</p>
                </div>
                <span className="analytics-tag">BY STATUS</span>
              </div>

              <div className="status-chart">
                {stats.statuses.length ? (
                  stats.statuses.map((status) => (
                    <div className="status-chart-row" key={status.key}>
                      <div className="status-chart-label">
                        <span>{status.label}</span>
                        <strong>{status.count}</strong>
                      </div>
                      <div className="status-chart-track">
                        <div
                          className="status-chart-fill"
                          style={{
                            width: `${stats.total
                              ? (status.count / stats.total) * 100
                              : 0}%`,
                          }}
                        />
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="analytics-empty">No lead statuses to display yet.</p>
                )}
              </div>
            </article>

            <article className="panel score-panel">
              <div className="panel-heading">
                <div>
                  <h2>Lead quality</h2>
                  <p>Scoring snapshot</p>
                </div>
                <span className="analytics-tag">SCORE</span>
              </div>

              <div className="score-summary">
                <div className="score-number">
                  {stats.averageScore === null ? '—' : stats.averageScore}
                  {stats.averageScore !== null && (
                    <span className="score-out-of">/100</span>
                  )}
                </div>
                <span className="score-caption">Average lead score</span>
              </div>

              <div className="score-progress-track">
                <div
                  className="score-progress-fill"
                  style={{
                    width: `${stats.averageScore ?? 0}%`,
                  }}
                />
              </div>

              <div className="score-footer">
                <span>{stats.scored} scored leads</span>
                <span>{stats.total - stats.scored} without a numeric score</span>
              </div>
            </article>
          </section>

          <section className="panel trend-panel" aria-labelledby="trend-title" style={{display: view === 'dashboard' ? 'block' : 'none'}}>
            <div className="panel-heading">
              <div>
                <h2 id="trend-title">Lead creation trend</h2>
                <p>New leads created per day over the last 30 days</p>
              </div>
              <span className="analytics-tag">30 DAYS</span>
            </div>

            {analyticsError && !analytics && (
              <div className="analytics-empty">
                <CircleAlert size={16} />
                <span>Creation trend is unavailable: {analyticsError}</span>
                <button className="button secondary small" onClick={loadAnalytics}>Retry</button>
              </div>
            )}

            {!analytics && !analyticsError && (
              <div className="trend-loading"><LoaderCircle size={17} className="spin" /> Loading creation trend…</div>
            )}

            {analytics && (
              <>
                <div className="trend-summary">
                  <strong>{creationTrend.totalCreated}</strong>
                  <span>leads created in this period</span>
                </div>
                {creationTrend.points.length > 0 ? (
                  <>
                    <div className="trend-chart" role="img" aria-label={`Daily lead creation for ${creationTrend.points.length} days`}>
                      {creationTrend.points.map((point) => {
                        const count = Number(point.count) || 0;
                        const dateLabel = point.date || point.day || '';
                        const height = count ? Math.max(5, (count / creationTrend.maxCount) * 100) : 0;
                        return (
                          <div className="trend-bar-column" key={dateLabel} title={`${dateLabel}: ${count} lead${count === 1 ? '' : 's'}`}>
                            <div className="trend-bar-track">
                              <div className="trend-bar" style={{ height: `${height}%` }} />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                    <div className="trend-axis">
                      <span>{creationTrend.points[0].date || creationTrend.points[0].day || ''}</span>
                      <span>{creationTrend.points[Math.floor((creationTrend.points.length - 1) / 2)].date || creationTrend.points[Math.floor((creationTrend.points.length - 1) / 2)].day || ''}</span>
                      <span>{creationTrend.points[creationTrend.points.length - 1].date || creationTrend.points[creationTrend.points.length - 1].day || ''}</span>
                    </div>
                  </>
                ) : (
                  <p className="analytics-empty">No creation trend data is available yet.</p>
                )}
              </>
            )}
          </section>

          <section className="panel" id="leads" style={{display: view === 'dashboard' || view === 'leads' ? 'block' : 'none'}}>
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
                      <td><button className="lead-open" onClick={() => openLead(lead)} aria-label={`Open ${lead.first_name} ${lead.last_name}`}><div className="lead-cell"><div className="lead-avatar">{`${lead.first_name?.[0] || '?'}${lead.last_name?.[0] || ''}`.toUpperCase()}</div><div><strong>{lead.first_name} {lead.last_name}</strong><small>{lead.email}</small></div></div></button></td>
                      <td><div className="company-cell"><strong>{lead.company || '—'}</strong><small>{lead.job_title || '—'}</small></div></td>
                      <td><StatusPill status={lead.status} /></td>
                      <td><div className="score-cell"><strong>{lead.score ?? '—'}</strong><div className="score-track"><span style={{ width: `${Math.max(0, Math.min(100, scoreOf(lead)))}%` }} /></div></div></td>
                      <td><TierPill tier={lead.tier} /></td>
                      <td className="date-cell">{lead.created_at ? new Date(lead.created_at).toLocaleDateString() : '—'}</td>
                      <td className="action-col"><div className="row-actions"><button className="qualify-button" onClick={() => qualifyLead(lead)} disabled={!!qualifying[lead.id]}>{qualifying[lead.id] ? <LoaderCircle size={14} className="spin" /> : <Bot size={15} />}{qualifying[lead.id] ? 'Running' : 'Qualify'}</button><button className="icon-button" title="Sync to HubSpot" aria-label="Sync to HubSpot" onClick={() => syncHubSpot(lead)} disabled={!!syncing[lead.id]}>{syncing[lead.id] ? <LoaderCircle size={14} className="spin" /> : <ExternalLink size={14} />}</button></div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="table-footer"><span>Showing <strong>{visibleLeads.length}</strong> of <strong>{leads.length}</strong> loaded records (up to 100)</span><span><span className="status-dot" /> Connected to local API</span></div>
          </section>

          <section className="bottom-grid" id="activity" style={{display: view === 'dashboard' ? 'grid' : 'none'}}>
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
          {view === 'operations' && <section className="operations-grid">
            {operationsError && <div className="notice error" role="alert"><CircleAlert size={17} /><span><strong>Could not load operations.</strong> {operationsError}</span><button className="button secondary small" onClick={loadOperations}>Retry</button></div>}
            <article className="panel"><div className="panel-heading"><div><h2>HubSpot synchronization</h2><p>Integration status from persisted sync records.</p></div><BriefcaseBusiness size={18} className="muted-icon" /></div><div className="ops-stats"><div><span>Configuration</span><strong>{hubspotStatus?.configured ? 'Configured' : 'Not configured'}</strong></div><div><span>Synced</span><strong>{hubspotStatus?.synced ?? '—'}</strong></div><div><span>Failed</span><strong>{hubspotStatus?.failed ?? '—'}</strong></div><div><span>Pending</span><strong>{hubspotStatus?.pending ?? '—'}</strong></div></div><div className="table-footer"><span>HubSpot credentials are configured on the backend only.</span><button className="button secondary small" onClick={loadOperations}><RefreshCw size={14}/> Refresh</button></div></article>
            <article className="panel"><div className="panel-heading"><div><h2>Qualification jobs</h2><p>Latest persisted workflow executions.</p></div><Activity size={18} className="muted-icon" /></div><div className="table-wrap"><table><thead><tr><th>LEAD</th><th>STATUS</th><th>ATTEMPTS</th><th>UPDATED</th></tr></thead><tbody>{operationsLoading && !jobs.length && <tr><td colSpan="4" className="empty-state"><LoaderCircle className="spin" size={18}/> Loading qualification jobs...</td></tr>}{jobs.map(job => <tr key={job.id}><td><div className="company-cell"><strong>{job.lead_name}</strong><small>{job.request_id}</small></div></td><td><StatusPill status={job.status}/>{job.last_error && <div className="job-error" title={job.last_error}>Error recorded</div>}</td><td>{job.attempt_count}</td><td className="date-cell">{job.updated_at ? new Date(job.updated_at).toLocaleString() : '—'}</td></tr>)}{!operationsLoading && !operationsError && !jobs.length && <tr><td colSpan="4" className="empty-state">No qualification jobs recorded yet.</td></tr>}</tbody></table></div><div className="table-footer"><span>{jobs.length} recent jobs</span><button className="button secondary small" onClick={loadOperations}><RotateCw size={14}/> Refresh jobs</button></div></article>
          </section>}

          {view === 'analytics' && <section className="analytics-grid">
            <article className="panel analytics-panel"><div className="panel-heading"><div><h2>Lead sources</h2><p>Created leads and converted outcomes by recorded source.</p></div><span className="analytics-tag">SOURCE</span></div>
              {!analytics && <p className="analytics-empty">Source analytics are unavailable{analyticsError ? `: ${analyticsError}` : '.'}</p>}
              {analytics && !(analytics.source_conversion || []).length && <p className="analytics-empty">No source data is available yet.</p>}
              {(analytics?.source_conversion || []).map(row => <div className="status-chart-row" key={row.source}><div className="status-chart-label"><span>{row.source}</span><strong>{row.converted}/{row.leads} converted · {Math.round(row.conversion_rate * 100)}%</strong></div><div className="status-chart-track"><div className="status-chart-fill" style={{width: `${row.conversion_rate * 100}%`}} /></div></div>)}
            </article>
            <article className="panel analytics-panel"><div className="panel-heading"><div><h2>Qualification outcomes</h2><p>Aggregates from persisted qualification results and jobs.</p></div><span className="analytics-tag">QUALITY</span></div>
              {!qualificationReport && !qualificationReportError && <div className="analytics-empty">Loading qualification report…</div>}
              {qualificationReportError && <div className="analytics-empty"><CircleAlert size={16}/>{qualificationReportError}</div>}
              {qualificationReport && <><div className="ops-stats"><div><span>Results</span><strong>{qualificationReport.result_count}</strong></div><div><span>Average score</span><strong>{qualificationReport.average_score ?? '—'}</strong></div><div><span>Average confidence</span><strong>{qualificationReport.average_confidence ?? '—'}</strong></div><div><span>Jobs failed</span><strong>{qualificationReport.job_outcomes?.failed ?? 0}</strong></div></div><p className="muted-copy">{qualificationReport.quality_note}</p><p className="muted-copy">Prompt versions: {Object.entries(qualificationReport.prompt_versions || {}).map(([key, count]) => `${key} (${count})`).join(', ') || 'none yet'}</p></>}
              <button className="button secondary small" onClick={loadQualificationReport}><RotateCw size={14}/> Refresh report</button>
            </article>
          </section>}

          {view === 'icp' && <section className="panel" aria-labelledby="icp-title">
            <div className="panel-heading"><div><h2 id="icp-title">Ideal customer profile</h2><p>Persist qualification guidance for future Gemini workflow runs. Changes do not rewrite historic scores.</p></div><Settings2 size={18} className="muted-icon" /></div>
            <form onSubmit={saveICP} className="icp-form"><label>Profile name<input value={icpName} maxLength={120} onChange={event => setIcpName(event.target.value)} required /></label><label>ICP criteria (JSON)<textarea value={icpCriteria} onChange={event => setIcpCriteria(event.target.value)} rows={14} spellCheck="false" /></label>
              <p className="muted-copy">Use descriptive criteria such as target industries, target job roles, company size, priority needs, budget guidance, and timeline guidance. Qualification remains evidence based; the profile provides context rather than inventing missing facts.</p>
              {icpState.error && <div className="notice error" role="alert">{icpState.error}</div>}{icpState.saved && <div className="notice success" role="status">{icpState.saved}</div>}
              <div className="modal-actions"><button type="button" className="button secondary" onClick={loadICP} disabled={icpState.loading || icpState.saving}>Reload</button><button className="button primary" type="submit" disabled={icpState.saving || icpState.loading}>{icpState.saving ? 'Saving…' : icpState.loading ? 'Loading profile…' : 'Save ICP profile'}</button></div>
            </form>
          </section>}

          <footer className="page-footer">LeadOps AI <span>·</span> Local development workspace</footer>
        </div>
      </main>
      {selectedLead && <div className="modal-backdrop" role="presentation" onMouseDown={e => e.target === e.currentTarget && (setSelectedLead(null), setLeadDetail(null))}><section className="modal detail-modal" role="dialog" aria-modal="true" aria-labelledby="lead-detail-title"><div className="modal-head"><div><div className="eyebrow">LEAD PROFILE</div><h2 id="lead-detail-title">{selectedLead.first_name} {selectedLead.last_name}</h2><p className="detail-email">{selectedLead.email}</p></div><button className="icon-button" onClick={() => {setSelectedLead(null);setLeadDetail(null)}} aria-label="Close"><X size={18}/></button></div>{leadDetail?.loading && <div className="empty-state"><LoaderCircle className="spin"/> Loading persisted lead history…</div>}{leadDetail?.error && <div className="notice error">{leadDetail.error}</div>}{leadDetail?.lead && <><div className="detail-score-row"><div><span>Score</span><strong>{leadDetail.lead.score ?? '—'}<small>/100</small></strong></div><div><span>Tier</span><TierPill tier={leadDetail.lead.tier}/></div><div><span>Status</span><StatusPill status={leadDetail.lead.status}/></div><div><span>HubSpot</span><StatusPill status={leadDetail.sync?.status || 'not_synced'}/></div></div><div className="detail-columns"><section><h3>Contact details</h3><dl><dt>Company</dt><dd>{leadDetail.lead.company || '—'}</dd><dt>Job title</dt><dd>{leadDetail.lead.job_title || '—'}</dd><dt>Phone</dt><dd>{leadDetail.lead.phone || '—'}</dd><dt>Website</dt><dd>{leadDetail.lead.website || '—'}</dd><dt>Source</dt><dd>{leadDetail.lead.source || '—'}</dd><dt>Qualification notes</dt><dd>{leadDetail.lead.qualification_notes || 'No notes provided.'}</dd></dl><button className="button secondary" onClick={() => syncHubSpot(leadDetail.lead)} disabled={!!syncing[leadDetail.lead.id]}><ExternalLink size={15}/> {syncing[leadDetail.lead.id] ? 'Syncing…' : 'Sync with HubSpot'}</button></section><section><h3>Qualification history</h3>{(leadDetail.results || []).map(result => <div className="history-card" key={result.id}><div className="history-head"><strong>{result.total_score}/100 · {result.tier}</strong><small>{new Date(result.created_at).toLocaleString()}</small></div><p>{result.reasoning || 'No summary recorded.'}</p><div className="bant-grid">{[['Budget',result.budget_score],['Authority',result.authority_score],['Need',result.need_score],['Timeline',result.timeline_score]].map(([label,value])=><div key={label}><span>{label}</span><strong>{value}/25</strong></div>)}</div>{result.evidence?.red_flags?.length > 0 && <p className="red-flags">Red flags: {Array.isArray(result.evidence.red_flags) ? result.evidence.red_flags.join(', ') : result.evidence.red_flags}</p>}</div>)}{!leadDetail.results?.length && <p className="muted-copy">No qualification results recorded yet.</p>}<h3 className="history-subhead">Activity timeline</h3>{(leadDetail.activities || []).map(item => <div className="timeline-item" key={item.id}><span className="timeline-dot"/><div><strong>{item.type.replaceAll('_',' ')}</strong><p>{item.description}</p><small>{new Date(item.created_at).toLocaleString()}</small></div></div>)}{!leadDetail.activities?.length && <p className="muted-copy">No activity recorded yet.</p>}</section></div></>}</section></div>}
      {creating && <CreateLeadModal onClose={() => setCreating(false)} onCreated={onCreated} />}
    </div>
  );
}
