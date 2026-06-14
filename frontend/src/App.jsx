import React, { useState } from 'react';

const API = '/api';

const loadingSteps = [
  'Initializing OSINT collectors…',
  'Querying WhatsMyName database (500+ sites)…',
  'Running domain RDAP / WHOIS lookup…',
  'Performing DuckDuckGo correlation search…',
  'Checking AbuseIPDB reputation feeds…',
  'Running Shodan InternetDB port scan…',
  'Extracting secondary indicators…',
  'Normalizing and deduplicating observations…',
  'Running entity resolution pipeline…',
  'Computing correlation graph elements…',
  'Finalising profile dossier entry…',
];

const sourceColors = {
  abuseipdb: 'badge-red',
  ip_geolocation: 'badge-teal',
  shodan_internetdb: 'badge-amber',
  duckduckgo_search: 'badge-blue',
  rdap_whois: 'badge-purple',
  breach_lookup: 'badge-red',
  whatsmyname: 'badge-green',
  default: 'badge-blue',
};

export default function App() {
  const [selType, setSelType] = useState('Username');
  const [targetVal, setTargetVal] = useState('');
  const [intel, setIntel] = useState(null);
  const [sources, setSources] = useState([]);
  
  // Status and scanning
  const [statusMsg, setStatusMsg] = useState('Ready. Enter an indicator to profile the target.');
  const [statusMode, setStatusMode] = useState('idle');
  const [isLoading, setIsLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState('');
  const [scanProgress, setScanProgress] = useState(0);

  // Fetch API Helper
  async function apiFetch(url, options = {}) {
    const resp = await fetch(url, options);
    if (!resp.ok) {
      let detail = resp.statusText;
      try {
        const j = await resp.json();
        detail = j.detail || j.error || detail;
      } catch {}
      throw new Error(`HTTP ${resp.status}: ${detail}`);
    }
    return resp.json();
  }

  // Active Intel Scanning
  async function runInvestigation(e) {
    if (e) e.preventDefault();
    if (!targetVal.trim()) {
      setStatusMsg('⚠️ Enter an indicator value.');
      setStatusMode('warn');
      return;
    }

    setIsLoading(true);
    setScanProgress(0);
    setStatusMsg(`Profiling ${selType}: ${targetVal}...`);
    setStatusMode('warn');

    // Simulate animated loading progress
    let currentProgress = 0;
    const progressTimer = setInterval(() => {
      currentProgress = Math.min(currentProgress + Math.random() * 8, 85);
      setScanProgress(currentProgress);
    }, 400);

    // Scan steps animation
    let stepIdx = 0;
    setLoadingStep(loadingSteps[0]);
    const stepTimer = setInterval(() => {
      stepIdx = Math.min(stepIdx + 1, loadingSteps.length - 1);
      setLoadingStep(loadingSteps[stepIdx]);
    }, 1800);

    try {
      const data = await apiFetch(`${API}/investigate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ selector: selType, value: targetVal }),
      });

      clearInterval(progressTimer);
      clearInterval(stepTimer);
      setScanProgress(100);

      const extracted = data.extracted_intelligence;
      setIntel(extracted);
      setSources(extracted.source_hits || []);

      setStatusMsg(`✅ Profiling complete. Extracted ${extracted.source_hits?.length || 0} intelligence sources.`);
      setStatusMode('success');
    } catch (err) {
      clearInterval(progressTimer);
      clearInterval(stepTimer);
      setStatusMsg(`❌ Profiling failed: ${err.message}`);
      setStatusMode('error');
    } finally {
      setIsLoading(false);
      setTimeout(() => setScanProgress(0), 1000);
    }
  }

  function copyToClipboard(text, fieldName) {
    navigator.clipboard.writeText(text);
    setStatusMsg(`📋 Copied ${fieldName} to clipboard!`);
    setStatusMode('success');
  }

  return (
    <div className="app-shell" style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh', background: 'var(--bg)' }}>
      {/* Loading Overlay */}
      {isLoading && (
        <div id="loading-overlay" className="active">
          <div className="spinner"></div>
          <div>
            <div className="loading-text" style={{ fontWeight: 700 }}>Scraping and Profiling {selType}: {targetVal}</div>
            <div className="loading-steps" style={{ marginTop: '8px' }}>{loadingStep}</div>
          </div>
        </div>
      )}

      {/* Animated Scan Progress Bar */}
      {scanProgress > 0 && (
        <div id="scan-progress" style={{ width: `${scanProgress}%`, transition: 'width 0.3s ease' }}></div>
      )}

      {/* Top Bar Header */}
      <header className="topbar" style={{ flexShrink: 0 }}>
        <div className="topbar-brand">
          <div className="brand-icon">👤</div>
          <div>
            <div className="brand-name">Looker Profile Engine</div>
            <div className="brand-sub">Identity Resolution & Entity Profiler</div>
          </div>
        </div>
        <div className="topbar-status">
          <div className="status-pill"><div className="dot dot-green"></div>Active Profile Mode</div>
        </div>
      </header>

      {/* Main Container */}
      <main style={{ flex: 1, padding: '24px', display: 'flex', flexDirection: 'column', alignItems: 'center', overflowY: 'auto' }}>
        
        {/* Lookup Card */}
        <div className="dossier-card" style={{ width: '100%', maxWidth: '850px', marginBottom: '24px' }}>
          <div className="dossier-card-title">🔍 Resolve Target Identity</div>
          <form onSubmit={runInvestigation} style={{ display: 'flex', gap: '16px', alignItems: 'flex-end', flexWrap: 'wrap' }}>
            <div className="field-wrap" style={{ flex: '1 1 200px' }}>
              <label className="field-label">Indicator Type</label>
              <select className="field" value={selType} onChange={(e) => setSelType(e.target.value)}>
                <option value="Username">👤 Username / Handle</option>
                <option value="Email">📧 Email Address</option>
                <option value="Phone Number">📱 Phone Number</option>
                <option value="Domain">🌐 Domain / URL</option>
                <option value="IP Address">🖥️ IP Address</option>
              </select>
            </div>
            <div className="field-wrap" style={{ flex: '2 1 300px' }}>
              <label className="field-label">Target Value</label>
              <input
                className="field"
                type="text"
                placeholder="e.g. username, +919496563674, email@domain.com, target.com"
                autoComplete="off"
                spellCheck="false"
                value={targetVal}
                onChange={(e) => setTargetVal(e.target.value)}
              />
            </div>
            <button className="btn btn-primary" type="submit" disabled={isLoading} style={{ height: '42px', padding: '0 24px' }}>
              Profile Target
            </button>
          </form>
          <div id="status-log" className={statusMode === 'success' ? 'log-success' : statusMode === 'warn' ? 'log-warn' : statusMode === 'error' ? 'log-error' : ''} style={{ marginTop: '12px' }}>
            {statusMsg}
          </div>
        </div>

        {/* Dossier Card Panel */}
        {intel ? (
          <div className="profile-container" style={{ width: '100%', maxWidth: '850px', background: 'transparent', padding: 0 }}>
            
            {/* Dossier Header */}
            <div className="profile-header" style={{ marginBottom: '20px' }}>
              <div className="profile-avatar-container">
                <img 
                  src={intel.resolved_images && intel.resolved_images.length > 0 ? intel.resolved_images[0] : "/assets/dossier_avatar.png"} 
                  className="dossier-avatar-img" 
                  alt="Target Profile" 
                  onError={(e) => { e.target.src = "/assets/dossier_avatar.png" }}
                />
              </div>
              <div className="profile-meta-info">
                <div className="profile-alias">{intel.real_name || intel.indicator_value}</div>
                <div className="profile-sub">Primary Indicator: <span className="profile-sub-val">{intel.indicator_type}: {intel.indicator_value}</span></div>
                {intel.geo_country && (
                  <div className="profile-sub" style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '4px' }}>
                    <span>Location: </span>
                    <span className="profile-sub-val" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                      {intel.geo_country}
                    </span>
                  </div>
                )}
              </div>
            </div>

            <div className="dossier-layout" style={{ gridTemplateColumns: '1fr' }}>
              <div className="dossier-left-col">
                
                {/* Core Dossier Details */}
                <div className="dossier-card">
                  <div className="dossier-card-title">
                    📁 Target Dossier Details
                    <span className="badge-confidence">Confidence Match: {((intel.source_reliability || 0.85) * 100).toFixed(0)}%</span>
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '16px' }}>
                    <div className="dossier-row">
                      <span className="dossier-label">👤 Resolved Alias / Username</span>
                      <span className="dossier-field-val">{(intel.raw_indicators?.username || []).join(', ') || intel.indicator_value}</span>
                    </div>
                    <div className="dossier-row">
                      <span className="dossier-label">🏷️ Full / Real Name</span>
                      <span className="dossier-field-val" style={{ color: 'var(--green)', fontWeight: 'bold' }}>{intel.real_name || 'Not resolved'}</span>
                    </div>
                    <div className="dossier-row">
                      <span className="dossier-label">📱 Associated Phone Numbers</span>
                      <span className="dossier-field-val">{(intel.raw_indicators?.phone || []).join(', ') || 'Not resolved'}</span>
                    </div>
                    <div className="dossier-row">
                      <span className="dossier-label">📧 Associated Email Addresses</span>
                      <span className="dossier-field-val">{(intel.raw_indicators?.email || []).join(', ') || 'Not resolved'}</span>
                    </div>
                    <div className="dossier-row">
                      <span className="dossier-label">🖥️ Recorded IP Address Footprints</span>
                      <span className="dossier-field-val">{(intel.raw_indicators?.ip || []).join(', ') || 'Not resolved'}</span>
                    </div>
                    <div className="dossier-row">
                      <span className="dossier-label">📍 Country / Location</span>
                      <span className="dossier-field-val">{intel.geo_country || 'Not resolved'}</span>
                    </div>
                  </div>
                </div>

                {/* Social Media accounts & Site Presence */}
                {((intel.raw_indicators?.username?.length > 0) || (sources.some(s => s.source === 'whatsmyname'))) && (
                  <div className="dossier-card">
                    <div className="dossier-card-title">🌐 Social Registry & Platform Presence</div>
                    <div className="dossier-list" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: '10px' }}>
                      
                      {/* Instagram */}
                      {sources.some(s => s.source === 'phoneintel' && s.snippet.toLowerCase().includes('instagram account registered: yes')) && (
                        <div className="dossier-list-item">
                          <span className="dossier-value" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                            <span style={{ color: '#e1306c' }}>📸</span> Instagram
                          </span>
                          <span className="badge badge-green">Registered</span>
                        </div>
                      )}

                      {/* WhatsMyName site results */}
                      {sources.filter(s => s.source === 'whatsmyname').map((s, idx) => {
                        const site = s.snippet.replace("Username found on ", "");
                        return (
                          <div key={idx} className="dossier-list-item">
                            <span className="dossier-value" style={{ color: 'var(--text)' }}>
                              🔗 {site}
                            </span>
                            <a className="source-url" href={s.url} target="_blank" rel="noopener noreferrer" style={{ fontSize: '11px' }}>
                              View
                            </a>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* OSINT Image Assets */}
                {intel.resolved_images && intel.resolved_images.length > 0 && (
                  <div className="dossier-card">
                    <div className="dossier-card-title">🖼️ Extracted Images & Media</div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '16px' }}>
                      {intel.resolved_images.map((imgUrl, idx) => (
                        <div key={idx} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '4px' }}>
                          <a href={imgUrl} target="_blank" rel="noopener noreferrer">
                            <img 
                              src={imgUrl} 
                              alt={`OSINT asset ${idx + 1}`} 
                              onError={(e) => { e.target.style.display = 'none'; }}
                              style={{ width: '80px', height: '80px', objectFit: 'cover', borderRadius: '8px', border: '1px solid var(--border)', boxShadow: '0 0 10px rgba(0,0,0,0.5)' }} 
                            />
                          </a>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Raw Ingestion Evidence Hits */}
                {sources.length > 0 && (
                  <div className="dossier-card">
                    <div className="dossier-card-title">📋 Source Intelligence Matches ({sources.length})</div>
                    <div className="sources-grid" style={{ gridTemplateColumns: '1fr' }}>
                      {sources.map((h, i) => {
                        const src = (h.source || '').toLowerCase();
                        let badgeClass = 'badge-blue';
                        for (const [key, cls] of Object.entries(sourceColors)) {
                          if (src.includes(key)) {
                            badgeClass = cls;
                            break;
                          }
                        }
                        return (
                          <div key={i} className="source-card" style={{ background: 'var(--bg)', border: '1px solid var(--border)' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                              <span className={`badge ${badgeClass}`}>{h.source || 'unknown'}</span>
                              {h.confidence && <span style={{ fontSize: '10px', color: 'var(--green)' }}>Match: {(h.confidence * 100).toFixed(0)}%</span>}
                            </div>
                            <div className="source-title" style={{ fontSize: '12px', fontWeight: 'bold' }}>{h.title}</div>
                            <div className="source-snippet" style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '4px' }}>{h.snippet}</div>
                            {h.url && (
                              <a className="source-url" href={h.url} target="_blank" rel="noopener noreferrer" style={{ display: 'inline-block', marginTop: '6px' }}>
                                🔗 {h.url}
                              </a>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

              </div>
            </div>

          </div>
        ) : (
          <div className="empty-state" style={{ marginTop: '80px' }}>
            <div className="empty-icon" style={{ fontSize: '48px' }}>👤</div>
            <div style={{ fontSize: '16px', fontWeight: 600, color: 'var(--text-muted)' }}>No Target Profile Loaded</div>
            <div style={{ fontSize: '12px', color: 'var(--text-dim)', marginTop: '4px' }}>Enter a selector value in the lookup card above to scan open-source resources.</div>
          </div>
        )}

      </main>
    </div>
  );
}
