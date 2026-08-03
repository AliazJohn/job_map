/* ─── State ─────────────────────────────────────────────────── */
const state = {
  jobs: [],        // { job_id, filename, uploadedAt }
  resumes: [],     // { resume_id, filename, uploadedAt }
  scoringRuns: 0,
  currentJobId: null,
  currentResults: [],
};

/* ─── Utils ─────────────────────────────────────────────────── */
const $ = id => document.getElementById(id);
const API = (path, opts) => fetch(path, opts).then(async r => {
  if (!r.ok) {
    const err = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error(err.detail || r.statusText);
  }
  return r.json();
});

function toast(msg, type = 'info') {
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.textContent = msg;
  $('toast-container').prepend(t);
  setTimeout(() => { t.style.animation = 'slideOut 0.3s ease forwards'; setTimeout(() => t.remove(), 300); }, 3500);
}

function logActivity(msg, color = 'purple') {
  const log = $('activity-log');
  const empty = log.querySelector('.log-empty');
  if (empty) empty.remove();
  const entry = document.createElement('div');
  entry.className = 'log-entry';
  entry.innerHTML = `<div class="log-dot ${color}"></div><span>${msg}</span>`;
  log.prepend(entry);
  // Keep last 10
  const entries = log.querySelectorAll('.log-entry');
  if (entries.length > 10) entries[entries.length - 1].remove();
}

function formatSize(bytes) {
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / 1024 / 1024).toFixed(1) + ' MB';
}

function timeAgo(isoStr) {
  const diff = Date.now() - new Date(isoStr);
  const secs = Math.floor(diff / 1000);
  if (secs < 60) return 'just now';
  if (secs < 3600) return Math.floor(secs / 60) + 'm ago';
  return Math.floor(secs / 3600) + 'h ago';
}

/* ─── Navigation ─────────────────────────────────────────────── */
function goTo(section) {
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
  $(`nav-${section}`).classList.add('active');
  $(`section-${section}`).classList.add('active');

  const titles = { dashboard: 'Dashboard', jobs: 'Job Descriptions', resumes: 'Resumes', scoring: 'Scoring', graph: 'Skill Graph' };
  $('page-title').textContent = titles[section] || section;

  const actions = { jobs: 'Upload Job', resumes: 'Upload Resume', scoring: 'Run Scoring', graph: 'Demo Graph', dashboard: 'Upload Job' };
  $('global-action-btn').textContent = actions[section] || 'Upload Job';
  $('global-action-btn').onclick = () => {
    if (section === 'scoring') runScoring();
    else if (section === 'graph') animateGraphDemo();
    else goTo(section === 'dashboard' ? 'jobs' : section);
  };
}

document.querySelectorAll('.nav-item').forEach(item => {
  item.addEventListener('click', e => { e.preventDefault(); goTo(item.dataset.section); });
});
$('global-action-btn').onclick = () => goTo('jobs');

/* ─── Health Check ───────────────────────────────────────────── */
async function checkHealth() {
  try {
    const data = await API('/api/v1/health');
    $('health-dot') && ($('health-badge').querySelector('.health-dot').className = 'health-dot ok');
    $('health-text').textContent = 'Online';
    $('stat-backend').textContent = data.graph_backend || 'networkx';
  } catch {
    $('health-badge').querySelector('.health-dot').className = 'health-dot err';
    $('health-text').textContent = 'Offline';
  }
}
checkHealth();
setInterval(checkHealth, 120000);

/* ─── Stats Update ───────────────────────────────────────────── */
function updateStats() {
  $('stat-jobs').textContent    = state.jobs.length;
  $('stat-resumes').textContent = state.resumes.length;
  $('stat-runs').textContent    = state.scoringRuns;
}

/* ─── Job Upload ─────────────────────────────────────────────── */
let selectedJobFile = null;

function setupDropZone(dropId, inputId, browseId, onFiles, multiple = false) {
  const zone  = $(dropId);
  const input = $(inputId);
  const browse = $(browseId);
  if (!zone || !input) return;

  browse.onclick = () => input.click();
  zone.onclick   = e => { if (e.target === zone || zone.contains(e.target)) input.click(); };
  input.addEventListener('change', () => { if (input.files.length) onFiles(input.files); });

  zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('dragging'); });
  zone.addEventListener('dragleave', ()  => zone.classList.remove('dragging'));
  zone.addEventListener('drop', e => {
    e.preventDefault(); zone.classList.remove('dragging');
    if (e.dataTransfer.files.length) onFiles(e.dataTransfer.files);
  });
}

setupDropZone('job-drop-zone', 'job-file-input', 'job-browse-btn', files => {
  selectedJobFile = files[0];
  $('job-drop-zone').querySelector('.drop-title').textContent = selectedJobFile.name;
  $('job-drop-zone').querySelector('.drop-sub').textContent   = formatSize(selectedJobFile.size);
  $('job-upload-btn').disabled = false;
});

$('job-upload-btn').onclick = async () => {
  if (!selectedJobFile) return;
  $('job-upload-btn').disabled = true;
  $('job-upload-status').textContent = 'Uploading…';
  $('job-upload-status').className   = 'upload-status';
  try {
    const fd = new FormData();
    fd.append('file', selectedJobFile);
    const res = await fetch('/api/v1/jobs/', { method: 'POST', body: fd });
    if (!res.ok) throw new Error((await res.json()).detail || 'Upload failed');
    const data = await res.json();
    const entry = { job_id: data.job_id, filename: selectedJobFile.name, uploadedAt: new Date().toISOString() };
    state.jobs.push(entry);
    renderJobsList();
    updateStats();
    updateScoringSelect();
    logActivity(`Job uploaded: ${selectedJobFile.name}`, 'purple');
    toast(`Job queued for ingestion (ID: ${data.job_id.slice(0,8)}…)`, 'success');
    $('job-upload-status').textContent = `✓ Queued — ID: ${data.job_id}`;
    $('job-upload-status').className   = 'upload-status success';
    pollStatus('job', data.job_id);
    selectedJobFile = null;
    $('job-drop-zone').querySelector('.drop-title').textContent = 'Drag & drop your JD here';
    $('job-drop-zone').querySelector('.drop-sub').innerHTML = 'or <span class="drop-link" id="job-browse-btn">browse file</span>';
    document.getElementById('job-browse-btn').onclick = () => $('job-file-input').click();
  } catch (err) {
    toast(err.message, 'error');
    $('job-upload-status').textContent = '✗ ' + err.message;
    $('job-upload-status').className   = 'upload-status error';
  }
  $('job-upload-btn').disabled = false;
};

function renderJobsList() {
  const container = $('jobs-list');
  const empty     = $('jobs-empty');
  if (!state.jobs.length) { empty.style.display = ''; container.innerHTML = ''; return; }
  empty.style.display = 'none';
  container.innerHTML = state.jobs.map(j => `
    <div class="list-item" id="job-item-${j.job_id}">
      <div class="list-item-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>
      </div>
      <div class="list-item-body">
        <div class="list-item-name">${j.filename}</div>
        <div class="list-item-meta">ID: ${j.job_id.slice(0,12)}… · ${timeAgo(j.uploadedAt)}</div>
        <div class="skill-pills" id="skills-job-${j.job_id}"></div>
      </div>
      <span class="chip queued" id="chip-job-${j.job_id}">Queued</span>
    </div>`).join('');
}

/* ─── Resume Upload ──────────────────────────────────────────── */
let selectedResumeFiles = [];

setupDropZone('resume-drop-zone', 'resume-file-input', 'resume-browse-btn', files => {
  selectedResumeFiles = [...selectedResumeFiles, ...Array.from(files)];
  renderFileQueue();
  $('resume-upload-btn').disabled = !selectedResumeFiles.length;
}, true);

function renderFileQueue() {
  const q = $('resume-file-queue');
  q.innerHTML = selectedResumeFiles.map((f, i) => `
    <div class="file-item">
      <span class="file-item-name">${f.name}</span>
      <span class="file-item-size">${formatSize(f.size)}</span>
      <button class="btn-icon" onclick="removeResumeFile(${i})">✕</button>
    </div>`).join('');
}

window.removeResumeFile = i => {
  selectedResumeFiles.splice(i, 1);
  renderFileQueue();
  $('resume-upload-btn').disabled = !selectedResumeFiles.length;
};

$('resume-upload-btn').onclick = async () => {
  if (!selectedResumeFiles.length) return;
  $('resume-upload-btn').disabled = true;
  $('resume-upload-status').textContent = 'Uploading…';
  $('resume-upload-status').className = 'upload-status';
  try {
    const fd = new FormData();
    selectedResumeFiles.forEach(f => fd.append('files', f));
    const res = await fetch('/api/v1/resumes/', { method: 'POST', body: fd });
    if (!res.ok) throw new Error((await res.json()).detail || 'Upload failed');
    const data = await res.json();
    data.uploaded.forEach(u => {
      state.resumes.push({ resume_id: u.resume_id, filename: u.filename, uploadedAt: new Date().toISOString() });
    });
    renderResumesList();
    updateStats();
    logActivity(`${data.uploaded.length} resume(s) uploaded`, 'cyan');
    toast(`${data.uploaded.length} resume(s) queued for ingestion`, 'success');
    $('resume-upload-status').textContent = `\u2713 ${data.uploaded.length} file(s) queued`;
    $('resume-upload-status').className   = 'upload-status success';
    data.uploaded.forEach(u => pollStatus('resume', u.resume_id));
    selectedResumeFiles = [];
    $('resume-file-queue').innerHTML = '';
  } catch (err) {
    toast(err.message, 'error');
    $('resume-upload-status').textContent = '✗ ' + err.message;
    $('resume-upload-status').className   = 'upload-status error';
  }
  $('resume-upload-btn').disabled = false;
};

function renderResumesList() {
  const container = $('resumes-list');
  const empty     = $('resumes-empty');
  if (!state.resumes.length) { empty.style.display = ''; container.innerHTML = ''; return; }
  empty.style.display = 'none';
  container.innerHTML = state.resumes.map(r => `
    <div class="list-item" id="resume-item-${r.resume_id}">
      <div class="list-item-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
      </div>
      <div class="list-item-body">
        <div class="list-item-name">${r.filename}</div>
        <div class="list-item-meta">ID: ${r.resume_id.slice(0,12)}… · ${timeAgo(r.uploadedAt)}</div>
        <div class="skill-pills" id="skills-resume-${r.resume_id}"></div>
      </div>
      <span class="chip queued" id="chip-resume-${r.resume_id}">Queued</span>
    </div>`).join('');
}

/* ─── Scoring ────────────────────────────────────────────────── */
function updateScoringSelect() {
  const sel = $('scoring-job-select');
  sel.innerHTML = '<option value="">— choose a job —</option>';
  state.jobs.forEach(j => {
    const opt = document.createElement('option');
    opt.value = j.job_id;
    opt.textContent = j.filename + ' (' + j.job_id.slice(0,8) + '…)';
    sel.appendChild(opt);
  });
}
$('scoring-job-select').addEventListener('change', function() {
  $('run-scoring-btn').disabled = !this.value;
  state.currentJobId = this.value || null;
});

async function runScoring() {
  if (!state.currentJobId) return;
  $('run-scoring-btn').disabled = true;
  $('scoring-btn-text').textContent = 'Running…';
  $('scoring-spinner').style.display = 'block';
  $('results-card').style.display = 'none';
  $('explain-card').style.display = 'none';
  try {
    const res = await API(`/api/v1/scoring/${state.currentJobId}/run`, { method: 'POST' });
    // /run now returns results directly
    const results = res.results || await API(`/api/v1/scoring/${state.currentJobId}/results`);
    state.currentResults = results;
    state.scoringRuns++;
    updateStats();
    renderResults(results);
    logActivity(`Scoring run — ${results.length} candidates ranked`, 'green');
    toast(`Scoring complete — ${results.length} candidates ranked`, 'success');
  } catch (err) {
    toast(err.message, 'error');
  }
  $('scoring-btn-text').textContent = 'Run Scoring';
  $('scoring-spinner').style.display = 'none';
  $('run-scoring-btn').disabled = false;
}
$('run-scoring-btn').onclick = runScoring;

function renderResults(results) {
  if (!results.length) { toast('No candidates found in graph', 'info'); return; }
  $('results-count-badge').textContent = results.length + ' candidate' + (results.length > 1 ? 's' : '');
  const rankClass = i => i === 0 ? 'gold' : i === 1 ? 'silver' : i === 2 ? 'bronze' : '';
  const rankIcon  = i => i === 0 ? '\uD83E\uDD47' : i === 1 ? '\uD83E\uDD48' : i === 2 ? '\uD83E\uDD49' : '#' + (i+1);

  $('results-tbody').innerHTML = results.map((r, i) => {
    const pct     = Math.round(r.similarity * 100);
    const overlap = Math.round((r.overlap_score || 0) * 100);
    const path    = Math.round((r.path_score   || 0) * 100);
    const dist    = r.distance != null ? r.distance.toFixed(1) : '\u2014';
    const name    = r.candidate_name || r.resume_id.slice(0,12) + '\u2026';
    const shared  = r.shared_skills || 0;
    const skills  = (r.shared_skill_names || []).slice(0,3).join(', ');
    return `<tr>
      <td class="rank-cell ${rankClass(i)}">${rankIcon(i)}</td>
      <td>
        <div style="font-weight:600;font-size:13px">${name}</div>
        <div style="font-size:11px;color:var(--text3);margin-top:2px">${shared} shared skill${shared!==1?'s':''} ${skills ? '\u00b7 '+skills : ''}</div>
      </td>
      <td>
        <div class="score-bar-wrap">
          <div class="score-bar"><div class="score-bar-fill" style="width:${pct}%"></div></div>
          <span class="score-pct">${pct}%</span>
        </div>
        <div style="display:flex;gap:8px;margin-top:4px">
          <span style="font-size:10px;color:var(--text3)">overlap ${overlap}%</span>
          <span style="font-size:10px;color:var(--text3)">proximity ${path}%</span>
        </div>
      </td>
      <td style="color:var(--text3);font-size:13px">${dist}</td>
      <td><button class="btn btn-ghost" style="padding:5px 12px;font-size:12px" onclick="explainMatch('${state.currentJobId}','${r.resume_id}')">Explain</button></td>
    </tr>`;
  }).join('');
  $('results-card').style.display = '';
}

async function explainMatch(jobId, resumeId) {
  $('explain-card').style.display = '';
  $('explain-content').innerHTML = '<span style="color:var(--text3)">Loading\u2026</span>';
  try {
    const d = await API(`/api/v1/scoring/${jobId}/explain/${resumeId}`);

    const section = (title, color, items, emptyMsg) => {
      if (!items || !items.length) return `<div class="ex-section"><div class="ex-title" style="color:${color}">${title}</div><div class="ex-empty">${emptyMsg}</div></div>`;
      const pills = items.map(s => {
        const label = typeof s === 'object' ? s.skill_name : s;
        return `<span class="ex-tag" style="background:${color}22;color:${color};border-color:${color}44">${label}</span>`;
      }).join('');
      return `<div class="ex-section"><div class="ex-title" style="color:${color}">${title} (${items.length})</div><div class="ex-tags">${pills}</div></div>`;
    };

    const name  = d.candidate_name || resumeId.slice(0,12) + '\u2026';
    const score = Math.round((d.match_score || 0) * 100);
    $('explain-content').innerHTML = `
      <div class="ex-header">
        <strong>${name}</strong>
        <span class="badge">${score}% match</span>
      </div>
      ${section('\u2713 Shared ESCO Skills', 'var(--green)',  d.shared_skills,  'No shared skills found')}
      ${section('\u25b3 Skill Gaps (job needs, candidate missing)', 'var(--rose)',   d.skills_gap,     'No gaps \u2014 full coverage!')}
      ${section('\u2295 Candidate Extras (not required by job)', 'var(--cyan)',   d.resume_extras,  'No extra skills')}
      <div class="ex-section">
        <div class="ex-title" style="color:var(--indigo)">Graph Path</div>
        <div class="ex-path">${d.graph_path || 'N/A'}</div>
      </div>`;
  } catch (err) {
    $('explain-content').innerHTML = '<span style="color:var(--rose)">\u26a0 ' + err.message + '</span>';
  }
  $('explain-card').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}
$('close-explain-btn').onclick = () => { $('explain-card').style.display = 'none'; };

/* ─── Graph Demo Animation ───────────────────────────────────── */
function animateGraphDemo() {
  $('graph-overlay').style.display = 'none';
  const canvas = $('graph-canvas');
  const ctx = canvas.getContext('2d');
  canvas.width  = canvas.offsetWidth;
  canvas.height = canvas.offsetHeight;

  const colors = { job: '#6366f1', resume: '#22d3ee', skill: '#8b5cf6', group: '#10b981' };
  const nodes = [
    { id: 'JD-1',    type: 'job',    x: 0.18, y: 0.45, label: 'Senior Dev JD' },
    { id: 'RES-1',   type: 'resume', x: 0.82, y: 0.28, label: 'Candidate A' },
    { id: 'RES-2',   type: 'resume', x: 0.82, y: 0.72, label: 'Candidate B' },
    { id: 'SK-py',   type: 'skill',  x: 0.45, y: 0.20, label: 'Python' },
    { id: 'SK-ml',   type: 'skill',  x: 0.45, y: 0.50, label: 'Machine Learning' },
    { id: 'SK-sql',  type: 'skill',  x: 0.45, y: 0.80, label: 'SQL' },
    { id: 'GRP-ds',  type: 'group',  x: 0.65, y: 0.35, label: 'Data Science' },
    { id: 'GRP-db',  type: 'group',  x: 0.65, y: 0.65, label: 'Databases' },
  ];
  const edges = [
    ['JD-1','SK-py'],['JD-1','SK-ml'],['JD-1','SK-sql'],
    ['SK-py','GRP-ds'],['SK-ml','GRP-ds'],['SK-sql','GRP-db'],
    ['GRP-ds','RES-1'],['GRP-ds','RES-2'],['GRP-db','RES-2'],
    ['RES-1','SK-py'],['RES-2','SK-sql'],
  ];

  const W = canvas.width, H = canvas.height;
  let frame = 0;

  function draw() {
    ctx.clearRect(0,0,W,H);
    // Draw edges
    edges.forEach(([a,b]) => {
      const na = nodes.find(n=>n.id===a), nb = nodes.find(n=>n.id===b);
      ctx.beginPath();
      ctx.moveTo(na.x*W, na.y*H);
      ctx.lineTo(nb.x*W, nb.y*H);
      ctx.strokeStyle = 'rgba(99,102,241,0.25)';
      ctx.lineWidth = 1.5;
      ctx.stroke();
    });
    // Draw nodes
    nodes.forEach(n => {
      const x=n.x*W, y=n.y*H;
      const r = n.type==='job'||n.type==='resume' ? 22 : 16;
      const pulse = 1 + 0.05 * Math.sin(frame*0.04 + n.x*10);
      // glow
      ctx.beginPath();
      ctx.arc(x,y,r*pulse*1.6,0,Math.PI*2);
      ctx.fillStyle = colors[n.type]+'22';
      ctx.fill();
      // circle
      ctx.beginPath();
      ctx.arc(x,y,r*pulse,0,Math.PI*2);
      ctx.fillStyle = colors[n.type]+'44';
      ctx.fill();
      ctx.strokeStyle = colors[n.type];
      ctx.lineWidth = 2;
      ctx.stroke();
      // label
      ctx.fillStyle = '#f1f5f9';
      ctx.font = `${n.type==='job'||n.type==='resume' ? 600 : 400} 11px Inter, sans-serif`;
      ctx.textAlign = 'center';
      ctx.fillText(n.label, x, y + r*pulse + 14);
    });
    frame++;
    requestAnimationFrame(draw);
  }
  draw();
}

/* ─── Status Polling & Skill Display ────────────────────────── */
function renderSkillPills(containerId, mappings) {
  const el = $(containerId);
  if (!el || !mappings || !mappings.length) return;
  const matched   = mappings.filter(m => m.esco_id);
  const unmatched = mappings.filter(m => !m.esco_id);
  const pills = [
    ...matched.slice(0, 10).map(m =>
      `<span class="skill-pill matched" title="ESCO: ${m.esco_name || m.esco_id} (sim ${m.similarity})">${m.raw}</span>`
    ),
    ...unmatched.slice(0, 5).map(m =>
      `<span class="skill-pill unmatched" title="Not found in ESCO graph">${m.raw}</span>`
    ),
  ];
  const extra = mappings.length - pills.length;
  el.innerHTML = pills.join('') + (extra > 0 ? `<span class="skill-pill more">+${extra} more</span>` : '');
}

function updateChip(chipId, status) {
  const chip = $(chipId);
  if (!chip) return;
  const map = {
    queued:     ['queued',    'Queued'],
    processing: ['processing','Processing…'],
    processed:  ['done',      'Processed ✓'],
    error:      ['error',     'Error ✗'],
  };
  const [cls, label] = map[status] || ['queued', status];
  chip.className = `chip ${cls}`;
  chip.textContent = label;
}

function pollStatus(type, id, maxAttempts = 40) {
  // type: 'job' | 'resume'
  const endpoint = type === 'job' ? `/api/v1/jobs/${id}/status` : `/api/v1/resumes/${id}/status`;
  const chipId   = `chip-${type}-${id}`;
  const skillsId = `skills-${type}-${id}`;
  let attempts = 0;

  const interval = setInterval(async () => {
    attempts++;
    try {
      const data = await API(endpoint);
      updateChip(chipId, data.status);
      if (data.status === 'processed') {
        renderSkillPills(skillsId, data.mappings);
        const matched = (data.mappings || []).filter(m => m.esco_id).length;
        const total   = data.skills_extracted || data.mappings?.length || 0;
        logActivity(
          `${type === 'job' ? 'Job' : 'Resume'} processed — ${total} skill(s) extracted, ${matched} mapped to ESCO`,
          type === 'job' ? 'purple' : 'cyan'
        );
        clearInterval(interval);
      } else if (data.status === 'error') {
        toast(`Ingestion error: ${data.error}`, 'error');
        clearInterval(interval);
      } else if (attempts >= maxAttempts) {
        clearInterval(interval);
      }
    } catch {
      clearInterval(interval);
    }
  }, 3000);
}

/* ─── Init ───────────────────────────────────────────────────── */
updateStats();
