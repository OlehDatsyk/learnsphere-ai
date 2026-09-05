/* LearnSphere AI - frontend application logic (vanilla JS, no build step). */
"use strict";

// ============================================================= STATE ====
const state = {
  view: "dashboard",
  courses: [],
  courseId: null,
  topics: [],
  topicId: null,
  lessonId: null,
  assessmentId: null,
  attemptId: null,
  takingAssessment: null, // { assessment, answers: {qid: value} }
  lastResult: null,
  tutorHistory: [],
  charts: {},
  routing: {},
};

const OPERATIONS = [
  { key: "generate_lesson", label: "Lesson Generation" },
  { key: "generate_questions", label: "Question Generation" },
  { key: "mark_open_response", label: "Open-Response Marking" },
  { key: "generate_feedback", label: "Personalised Feedback" },
  { key: "tutor_chat", label: "AI Tutor" },
  { key: "generate_report", label: "Report Narrative" },
  { key: "generate_revision_plan", label: "Revision Planning" },
];

// =========================================================== HELPERS ====
function $(sel, root) { return (root || document).querySelector(sel); }
function $all(sel, root) { return Array.from((root || document).querySelectorAll(sel)); }
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
function fmtDate(d) { if (!d) return "-"; try { return new Date(d).toLocaleString(); } catch (e) { return d; } }
function fmtPct(n) { return (n === null || n === undefined) ? "-" : `${n.toFixed(1)}%`; }

async function api(path, opts = {}) {
  const options = { method: opts.method || "GET", headers: { "Content-Type": "application/json" } };
  if (opts.body !== undefined) options.body = JSON.stringify(opts.body);
  let res;
  try {
    res = await fetch(path, options);
  } catch (e) {
    throw new Error("Network error - could not reach the LearnSphere AI server.");
  }
  let data = null;
  const text = await res.text();
  try { data = text ? JSON.parse(text) : null; } catch (e) { data = text; }
  if (!res.ok) {
    let message = "Request failed.";
    if (data && typeof data === "object") {
      if (typeof data.detail === "string") message = data.detail;
      else if (data.detail && data.detail.message) message = data.detail.message;
      else message = JSON.stringify(data.detail || data);
    }
    const err = new Error(message);
    err.detail = data && data.detail;
    err.status = res.status;
    throw err;
  }
  return data;
}

function toast(type, message) {
  const container = $("#toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 5200);
}

function aiMetaLine(meta) {
  if (!meta) return "";
  const parts = [];
  if (meta.provider_used) parts.push(`<span><b>Provider:</b> ${esc(meta.provider_used)}</span>`);
  if (meta.model_used) parts.push(`<span><b>Model:</b> ${esc(meta.model_used)}</span>`);
  parts.push(`<span><b>Fallback used:</b> ${meta.fallback_used ? "Yes" : "No"}</span>`);
  if (meta.processing_time_ms !== undefined) parts.push(`<span><b>Time:</b> ${meta.processing_time_ms}ms</span>`);
  return `<div class="ai-meta-line">${parts.join("")}</div>`;
}

function mastery_class(level) {
  return "mastery-" + (level || "").replace(/\s+/g, ".");
}

function providerSelectHtml(id, operationKey) {
  const def = state.routing[operationKey] || "auto";
  return `<select id="${id}">
    <option value="auto" ${def === "auto" ? "selected" : ""}>Automatic (recommended)</option>
    <option value="openai" ${def === "openai" ? "selected" : ""}>OpenAI</option>
    <option value="anthropic" ${def === "anthropic" ? "selected" : ""}>Claude</option>
    <option value="gemini" ${def === "gemini" ? "selected" : ""}>Gemini</option>
  </select>`;
}

function openModal(title, bodyHtml, { onMount, wide } = {}) {
  const root = $("#modal-root");
  root.innerHTML = `
    <div class="modal-backdrop" id="modal-backdrop">
      <div class="modal" style="${wide ? "max-width:760px" : ""}">
        <h2>${esc(title)}</h2>
        <div id="modal-body">${bodyHtml}</div>
      </div>
    </div>`;
  $("#modal-backdrop").addEventListener("click", (e) => { if (e.target.id === "modal-backdrop") closeModal(); });
  if (onMount) onMount($("#modal-body"));
}
function closeModal() { $("#modal-root").innerHTML = ""; }

function downloadText(filename, content, mime) {
  const blob = new Blob([content], { type: mime || "text/plain" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

// ============================================================ THEME =====
function initTheme() {
  const saved = localStorage.getItem("ls_theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
  updateThemeBtn(saved);
  $("#theme-toggle").addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme");
    const next = cur === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("ls_theme", next);
    updateThemeBtn(next);
  });
}
function updateThemeBtn(theme) {
  $("#theme-toggle").textContent = theme === "dark" ? "☀️ Light Mode" : "🌙 Dark Mode";
}

// ============================================================== NAV =====
function initNav() {
  $all(".nav-item").forEach(btn => {
    btn.addEventListener("click", () => setView(btn.dataset.view));
  });
  $("#mobile-nav-toggle").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
  $("#course-switcher").addEventListener("change", async (e) => {
    state.courseId = e.target.value ? parseInt(e.target.value) : null;
    localStorage.setItem("ls_course_id", state.courseId || "");
    state.topicId = null; state.lessonId = null; state.assessmentId = null;
    await refreshCurrentView();
  });
}

const VIEW_TITLES = {
  dashboard: "Dashboard", courses: "Courses", topics: "Topics", lessons: "Lessons",
  assessments: "Assessments", results: "Results", progress: "Progress", mastery: "Mastery",
  revision: "Revision Planner", tutor: "AI Tutor", reports: "Reports", providers: "AI Providers",
  settings: "Settings",
};

async function setView(view) {
  state.view = view;
  $all(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === view));
  $("#topbar-title").textContent = VIEW_TITLES[view] || view;
  $("#sidebar").classList.remove("open");
  await refreshCurrentView();
}

async function refreshCurrentView() {
  const container = $("#view-container");
  container.innerHTML = `<div class="empty-state"><span class="spinner"></span> Loading...</div>`;
  try {
    const renderer = RENDERERS[state.view];
    await renderer();
  } catch (e) {
    container.innerHTML = `<div class="empty-state"><div class="icon">⚠️</div><p>${esc(e.message)}</p></div>`;
    toast("error", e.message);
  }
}

async function loadCourseSwitcher() {
  state.courses = await api("/api/courses");
  const sel = $("#course-switcher");
  const savedId = localStorage.getItem("ls_course_id");
  if (!state.courseId && savedId) state.courseId = parseInt(savedId) || null;
  if (!state.courseId && state.courses.length) state.courseId = state.courses[0].id;
  sel.innerHTML = `<option value="">Select a course...</option>` + state.courses.map(c =>
    `<option value="${c.id}" ${c.id === state.courseId ? "selected" : ""}>${esc(c.name)}${c.is_demo ? " (Demo)" : ""}</option>`
  ).join("");
}

function currentCourse() { return state.courses.find(c => c.id === state.courseId); }

function requireCourseHtml() {
  return `<div class="empty-state"><div class="icon">📚</div><p>Select or create a course to get started.</p>
    <button class="btn" onclick="setView('courses')">Go to Courses</button></div>`;
}

// =========================================================== DASHBOARD ==
async function renderDashboard() {
  const [summary, achievements] = await Promise.all([api("/api/dashboard"), api("/api/achievements")]);
  const cards = [
    ["📚", "Active Courses", summary.active_courses],
    ["📖", "Lessons Completed", summary.lessons_completed],
    ["📝", "Assessments Taken", summary.assessments_taken],
    ["🎯", "Average Score", fmtPct(summary.average_score)],
    ["🏆", "Topics Mastered", summary.topics_mastered],
    ["🔁", "Topics Needing Revision", summary.topics_needing_revision],
    ["🔥", "Study Streak (days)", summary.current_study_streak],
    ["🤖", "AI Feedback Generated", summary.ai_feedback_generated],
  ];
  $("#view-container").innerHTML = `
    <div class="grid grid-cards">
      ${cards.map(([icon, label, val]) => `
        <div class="card stat-card">
          <div class="stat-icon">${icon}</div>
          <div class="stat-value">${val}</div>
          <div class="stat-label">${label}</div>
        </div>`).join("")}
    </div>

    <div class="section-title">Your Courses</div>
    <div class="grid grid-cards" id="dash-courses"></div>

    <div class="section-title">Achievements</div>
    <div class="card">
      ${achievements.length ? achievements.map(a => `<span class="chip">🏅 ${esc(a.title)}</span>`).join("") :
        `<p style="color:var(--text-muted);margin:0">No achievements yet - complete a lesson or assessment to earn your first one.</p>`}
    </div>
  `;
  $("#dash-courses").innerHTML = state.courses.length ? state.courses.map(courseCardHtml).join("") :
    `<div class="empty-state" style="grid-column:1/-1"><div class="icon">📚</div><p>No courses yet.</p>
     <button class="btn" onclick="setView('courses')">Create your first course</button></div>`;
  $all("#dash-courses .course-card").forEach(el => el.addEventListener("click", () => {
    state.courseId = parseInt(el.dataset.id); $("#course-switcher").value = state.courseId;
    localStorage.setItem("ls_course_id", state.courseId);
    setView("topics");
  }));
}

function courseCardHtml(c) {
  return `
    <div class="card course-card" data-id="${c.id}" style="cursor:pointer">
      <div class="card-title-row">
        <h3>${esc(c.name)} ${c.is_demo ? '<span class="demo-tag">Demo</span>' : ""}</h3>
        <span class="badge blue">${esc(c.difficulty)}</span>
      </div>
      <p style="color:var(--text-muted);font-size:13px;min-height:36px">${esc(c.description || "No description yet.")}</p>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px">
        <span class="badge grey">${esc(c.subject || "General")}</span>
        <span class="badge ${c.status === "Completed" ? "green" : c.status === "In Progress" ? "amber" : "grey"}">${esc(c.status)}</span>
      </div>
    </div>`;
}

// ============================================================= COURSES ==
async function renderCourses() {
  await loadCourseSwitcher();
  $("#view-container").innerHTML = `
    <div class="card-title-row"><h2>All Courses</h2><button class="btn" id="new-course-btn">+ New Course</button></div>
    <div class="grid grid-cards" id="courses-grid"></div>`;
  $("#courses-grid").innerHTML = state.courses.length ? state.courses.map(c => `
    <div class="card">
      <div class="card-title-row">
        <h3>${esc(c.name)} ${c.is_demo ? '<span class="demo-tag">Demo</span>' : ""}</h3>
        <span class="badge blue">${esc(c.difficulty)}</span>
      </div>
      <p style="color:var(--text-muted);font-size:13px;min-height:36px">${esc(c.description || "No description yet.")}</p>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
        <button class="btn sm" data-open="${c.id}">Open</button>
        <button class="btn sm secondary" data-edit="${c.id}">Edit</button>
        <button class="btn sm danger" data-del="${c.id}">Delete</button>
      </div>
    </div>`).join("") : `<div class="empty-state" style="grid-column:1/-1"><div class="icon">📚</div><p>No courses yet.</p></div>`;

  $("#new-course-btn").addEventListener("click", () => courseFormModal());
  $all("[data-open]").forEach(b => b.addEventListener("click", () => {
    state.courseId = parseInt(b.dataset.open); $("#course-switcher").value = state.courseId;
    localStorage.setItem("ls_course_id", state.courseId); setView("topics");
  }));
  $all("[data-edit]").forEach(b => b.addEventListener("click", () => {
    const course = state.courses.find(c => c.id === parseInt(b.dataset.edit));
    courseFormModal(course);
  }));
  $all("[data-del]").forEach(b => b.addEventListener("click", async () => {
    if (!confirm("Delete this course and all its topics, lessons and assessments?")) return;
    await api(`/api/courses/${b.dataset.del}`, { method: "DELETE" });
    toast("success", "Course deleted.");
    renderCourses();
  }));
}

function courseFormModal(course) {
  const isEdit = !!course;
  openModal(isEdit ? "Edit Course" : "Create Course", `
    <div class="form-group"><label>Course Name</label><input type="text" id="f-name" value="${esc(course?.name || "")}"></div>
    <div class="form-row">
      <div class="form-group"><label>Subject</label><input type="text" id="f-subject" value="${esc(course?.subject || "")}"></div>
      <div class="form-group"><label>Difficulty</label>
        <select id="f-difficulty">
          ${["Beginner", "Intermediate", "Advanced"].map(d => `<option ${course?.difficulty === d ? "selected" : ""}>${d}</option>`).join("")}
        </select>
      </div>
    </div>
    <div class="form-group"><label>Description</label><textarea id="f-description">${esc(course?.description || "")}</textarea></div>
    <div class="form-group"><label>Learning Goal</label><textarea id="f-goal">${esc(course?.learning_goal || "")}</textarea></div>
    <div class="form-row">
      <div class="form-group"><label>Target Completion Date</label><input type="date" id="f-date" value="${course?.target_completion_date || ""}"></div>
      <div class="form-group"><label>Status</label>
        <select id="f-status">
          ${["Not Started", "In Progress", "Completed", "Archived"].map(s => `<option ${course?.status === s ? "selected" : ""}>${s}</option>`).join("")}
        </select>
      </div>
    </div>
    <div class="modal-actions">
      <button class="btn secondary" id="modal-cancel">Cancel</button>
      <button class="btn" id="modal-save">${isEdit ? "Save Changes" : "Create Course"}</button>
    </div>
  `, {
    onMount: (body) => {
      $("#modal-cancel", body).addEventListener("click", closeModal);
      $("#modal-save", body).addEventListener("click", async () => {
        const payload = {
          name: $("#f-name", body).value.trim(), subject: $("#f-subject", body).value.trim(),
          description: $("#f-description", body).value.trim(), difficulty: $("#f-difficulty", body).value,
          learning_goal: $("#f-goal", body).value.trim(), target_completion_date: $("#f-date", body).value || null,
          status: $("#f-status", body).value,
        };
        if (!payload.name) { toast("error", "Course name is required."); return; }
        try {
          if (isEdit) await api(`/api/courses/${course.id}`, { method: "PUT", body: payload });
          else await api("/api/courses", { method: "POST", body: payload });
          toast("success", isEdit ? "Course updated." : "Course created.");
          closeModal();
          renderCourses();
        } catch (e) { toast("error", e.message); }
      });
    },
  });
}

// =============================================================== TOPICS =
async function renderTopics() {
  await loadCourseSwitcher();
  if (!state.courseId) { $("#view-container").innerHTML = requireCourseHtml(); return; }
  state.topics = await api(`/api/courses/${state.courseId}/topics`);
  const course = currentCourse();

  $("#view-container").innerHTML = `
    <div class="card-title-row">
      <h2>Topics - ${esc(course?.name || "")}</h2>
      <button class="btn" id="new-topic-btn">+ New Topic</button>
    </div>
    <div id="topics-list"></div>
    <div id="topic-detail"></div>
  `;
  $("#topics-list").innerHTML = state.topics.length ? state.topics.map((t, i) => `
    <div class="list-item" data-topic="${t.id}">
      <div>
        <div style="display:flex;align-items:center;gap:8px">
          <strong>${i + 1}. ${esc(t.name)}</strong>
          <span class="mastery-badge ${mastery_class(t.mastery_level)}">${t.mastery_score.toFixed(0)}% · ${esc(t.mastery_level)}</span>
        </div>
        <div class="meta">${esc(t.difficulty)} · ${t.estimated_study_time} min · ${esc(t.status)}</div>
      </div>
      <div style="display:flex;gap:6px" onclick="event.stopPropagation()">
        <button class="btn sm secondary" data-up="${t.id}" ${i === 0 ? "disabled" : ""}>↑</button>
        <button class="btn sm secondary" data-down="${t.id}" ${i === state.topics.length - 1 ? "disabled" : ""}>↓</button>
        <button class="btn sm secondary" data-edit-topic="${t.id}">Edit</button>
        <button class="btn sm danger" data-del-topic="${t.id}">Delete</button>
      </div>
    </div>`).join("") : `<div class="empty-state"><div class="icon">🧩</div><p>No topics yet - add your first topic.</p></div>`;

  $("#new-topic-btn").addEventListener("click", () => topicFormModal());
  $all("[data-topic]").forEach(el => el.addEventListener("click", () => openTopicDetail(parseInt(el.dataset.topic))));
  $all("[data-edit-topic]").forEach(b => b.addEventListener("click", (e) => {
    e.stopPropagation(); topicFormModal(state.topics.find(t => t.id === parseInt(b.dataset.editTopic)));
  }));
  $all("[data-del-topic]").forEach(b => b.addEventListener("click", async (e) => {
    e.stopPropagation();
    if (!confirm("Delete this topic and all its lessons/questions?")) return;
    await api(`/api/topics/${b.dataset.delTopic}`, { method: "DELETE" });
    toast("success", "Topic deleted."); renderTopics();
  }));
  $all("[data-up]").forEach(b => b.addEventListener("click", (e) => { e.stopPropagation(); moveTopic(parseInt(b.dataset.up), -1); }));
  $all("[data-down]").forEach(b => b.addEventListener("click", (e) => { e.stopPropagation(); moveTopic(parseInt(b.dataset.down), 1); }));

  if (state.topicId && state.topics.find(t => t.id === state.topicId)) openTopicDetail(state.topicId);
}

async function moveTopic(topicId, dir) {
  const idx = state.topics.findIndex(t => t.id === topicId);
  const swapIdx = idx + dir;
  if (swapIdx < 0 || swapIdx >= state.topics.length) return;
  const a = state.topics[idx], b = state.topics[swapIdx];
  await api(`/api/courses/${state.courseId}/topics/reorder`, {
    method: "POST", body: [{ id: a.id, order: b.order }, { id: b.id, order: a.order }],
  });
  renderTopics();
}

function topicFormModal(topic) {
  const isEdit = !!topic;
  openModal(isEdit ? "Edit Topic" : "Create Topic", `
    <div class="form-group"><label>Topic Name</label><input type="text" id="f-name" value="${esc(topic?.name || "")}"></div>
    <div class="form-group"><label>Description</label><textarea id="f-desc">${esc(topic?.description || "")}</textarea></div>
    <div class="form-row">
      <div class="form-group"><label>Difficulty</label>
        <select id="f-diff">${["Beginner", "Intermediate", "Advanced"].map(d => `<option ${topic?.difficulty === d ? "selected" : ""}>${d}</option>`).join("")}</select>
      </div>
      <div class="form-group"><label>Estimated Study Time (min)</label><input type="number" id="f-time" value="${topic?.estimated_study_time || 30}"></div>
    </div>
    <div class="form-group"><label>Status</label>
      <select id="f-status">${["Not Started", "In Progress", "Completed"].map(s => `<option ${topic?.status === s ? "selected" : ""}>${s}</option>`).join("")}</select>
    </div>
    <div class="modal-actions">
      <button class="btn secondary" id="modal-cancel">Cancel</button>
      <button class="btn" id="modal-save">${isEdit ? "Save Changes" : "Create Topic"}</button>
    </div>
  `, {
    onMount: (body) => {
      $("#modal-cancel", body).addEventListener("click", closeModal);
      $("#modal-save", body).addEventListener("click", async () => {
        const payload = {
          name: $("#f-name", body).value.trim(), description: $("#f-desc", body).value.trim(),
          difficulty: $("#f-diff", body).value, estimated_study_time: parseInt($("#f-time", body).value) || 30,
          status: $("#f-status", body).value,
        };
        if (!payload.name) { toast("error", "Topic name is required."); return; }
        try {
          if (isEdit) await api(`/api/topics/${topic.id}`, { method: "PUT", body: payload });
          else await api(`/api/courses/${state.courseId}/topics`, { method: "POST", body: { ...payload, order: 0 } });
          toast("success", "Saved."); closeModal(); renderTopics();
        } catch (e) { toast("error", e.message); }
      });
    },
  });
}

async function openTopicDetail(topicId) {
  state.topicId = topicId;
  const topic = state.topics.find(t => t.id === topicId);
  const [lessons, questions, flashcards] = await Promise.all([
    api(`/api/topics/${topicId}/lessons`), api(`/api/topics/${topicId}/questions`), api(`/api/topics/${topicId}/flashcards`),
  ]);
  const el = $("#topic-detail");
  el.innerHTML = `
    <div class="divider"></div>
    <div class="card-title-row"><h2>${esc(topic.name)}</h2>
      <span class="mastery-badge ${mastery_class(topic.mastery_level)}">${topic.mastery_score.toFixed(0)}% · ${esc(topic.mastery_level)}</span>
    </div>
    <p style="color:var(--text-muted)">${esc(topic.description || "")}</p>

    <div class="tabs">
      <div class="tab active" data-tab="lessons">Lessons (${lessons.length})</div>
      <div class="tab" data-tab="questions">Question Bank (${questions.length})</div>
      <div class="tab" data-tab="flashcards">Flashcards (${flashcards.length})</div>
    </div>
    <div id="topic-tab-content"></div>
  `;

  function renderLessonsTab() {
    $("#topic-tab-content").innerHTML = `
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
        <button class="btn sm" id="gen-lesson-btn">✨ Generate Lesson with AI</button>
        <button class="btn sm secondary" id="add-lesson-btn">+ Add Lesson Manually</button>
      </div>
      ${lessons.length ? lessons.map(l => `
        <div class="list-item" data-lesson="${l.id}">
          <div><strong>${esc(l.title)}</strong> ${l.generated_by_ai ? `<span class="badge purple">AI-generated · ${esc(l.ai_provider_used || "")}</span>` : '<span class="badge grey">Manual</span>'}
            <div class="meta">${l.estimated_duration} min · ${esc(l.progress_status)}</div></div>
          <span class="badge ${l.progress_status === "Completed" ? "green" : "grey"}">${esc(l.progress_status)}</span>
        </div>`).join("") : `<div class="empty-state"><div class="icon">📖</div><p>No lessons yet for this topic.</p></div>`}
    `;
    $("#gen-lesson-btn").addEventListener("click", () => generateLessonModal(topic));
    $("#add-lesson-btn").addEventListener("click", () => manualLessonModal(topic));
    $all("[data-lesson]").forEach(l => l.addEventListener("click", () => {
      state.lessonId = parseInt(l.dataset.lesson); setView("lessons");
    }));
  }

  function renderQuestionsTab() {
    $("#topic-tab-content").innerHTML = `
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
        <button class="btn sm" id="gen-assessment-btn">✨ Generate Assessment with AI</button>
        <button class="btn sm secondary" id="add-question-btn">+ Add Question Manually</button>
      </div>
      <div class="table-wrap"><table>
        <thead><tr><th>Type</th><th>Question</th><th>Marks</th><th>Source</th><th></th></tr></thead>
        <tbody>${questions.map(q => `
          <tr>
            <td><span class="badge blue">${esc(q.type)}</span></td>
            <td style="max-width:340px">${esc(q.text)}</td>
            <td>${q.marks_available}</td>
            <td>${q.source === "ai" ? '<span class="badge purple">AI</span>' : '<span class="badge grey">Manual</span>'}</td>
            <td><button class="btn sm danger" data-del-q="${q.id}">Delete</button></td>
          </tr>`).join("")}
        </tbody>
      </table></div>
      ${questions.length === 0 ? `<div class="empty-state"><div class="icon">❓</div><p>No questions yet.</p></div>` : ""}
    `;
    $("#gen-assessment-btn").addEventListener("click", () => generateAssessmentModal(topic));
    $("#add-question-btn").addEventListener("click", () => manualQuestionModal(topic));
    $all("[data-del-q]").forEach(b => b.addEventListener("click", async () => {
      if (!confirm("Delete this question from the bank?")) return;
      await api(`/api/questions/${b.dataset.delQ}`, { method: "DELETE" });
      toast("success", "Question deleted."); openTopicDetail(topicId);
    }));
  }

  function renderFlashcardsTab() {
    $("#topic-tab-content").innerHTML = `
      <div style="margin-bottom:12px"><button class="btn sm" id="gen-flash-btn">✨ Generate Flashcards with AI</button></div>
      <div class="grid grid-cards">
        ${flashcards.map(c => `
          <div class="card">
            <div style="font-weight:700;margin-bottom:6px">${esc(c.front)}</div>
            <div style="color:var(--text-muted);font-size:13px;margin-bottom:10px">${esc(c.back)}</div>
            <div style="display:flex;gap:6px">
              <button class="btn sm secondary" data-know="${c.id}">Know</button>
              <button class="btn sm secondary" data-unsure="${c.id}">Unsure</button>
              <button class="btn sm secondary" data-dontknow="${c.id}">Don't Know</button>
            </div>
            ${c.last_status ? `<div class="meta" style="margin-top:6px">Last: ${esc(c.last_status)}</div>` : ""}
          </div>`).join("")}
      </div>
      ${flashcards.length === 0 ? `<div class="empty-state"><div class="icon">🗂️</div><p>No flashcards yet.</p></div>` : ""}
    `;
    $("#gen-flash-btn").addEventListener("click", async () => {
      try {
        toast("info", "Generating flashcards...");
        await api(`/api/topics/${topicId}/flashcards/generate`, { method: "POST", body: { count: 8, provider: "auto" } });
        toast("success", "Flashcards generated."); openTopicDetail(topicId);
      } catch (e) { toast("error", e.message); }
    });
    ["know", "unsure", "dontknow"].forEach(status => {
      $all(`[data-${status}]`).forEach(b => b.addEventListener("click", async () => {
        await api(`/api/flashcards/${b.dataset[status]}/review`, { method: "PUT", body: { status: status === "dontknow" ? "dont_know" : status } });
        toast("success", "Recorded."); openTopicDetail(topicId);
      }));
    });
  }

  const tabs = { lessons: renderLessonsTab, questions: renderQuestionsTab, flashcards: renderFlashcardsTab };
  $all(".tab", el).forEach(tabEl => tabEl.addEventListener("click", () => {
    $all(".tab", el).forEach(t => t.classList.remove("active"));
    tabEl.classList.add("active");
    tabs[tabEl.dataset.tab]();
  }));
  renderLessonsTab();
}

function generateLessonModal(topic) {
  openModal(`Generate Lesson - ${topic.name}`, `
    <div class="form-row">
      <div class="form-group"><label>Difficulty</label>
        <select id="f-diff">${["Beginner", "Intermediate", "Advanced"].map(d => `<option ${topic.difficulty === d ? "selected" : ""}>${d}</option>`).join("")}</select></div>
      <div class="form-group"><label>Estimated Duration (min)</label><input type="number" id="f-dur" value="20"></div>
    </div>
    <div class="form-group"><label>Learning Goals (optional)</label><textarea id="f-goals" placeholder="e.g. focus on practical examples"></textarea></div>
    <div class="form-group"><label>Explanation Mode</label>
      <select id="f-mode">
        <option value="standard">Standard</option><option value="simple">Simple</option>
        <option value="detailed">Detailed</option><option value="example_based">Example-Based</option>
      </select></div>
    <div class="form-group"><label>Optional Source Material (pasted text)</label><textarea id="f-source" placeholder="Paste notes or reference text to ground the lesson in..."></textarea></div>
    <div class="form-group"><label>AI Provider</label>${providerSelectHtml("f-provider", "generate_lesson")}</div>
    <div class="modal-actions"><button class="btn secondary" id="modal-cancel">Cancel</button><button class="btn" id="modal-generate">Generate Lesson</button></div>
    <div id="gen-status"></div>
  `, {
    onMount: (body) => {
      $("#modal-cancel", body).addEventListener("click", closeModal);
      $("#modal-generate", body).addEventListener("click", async () => {
        const btn = $("#modal-generate", body); btn.disabled = true; btn.innerHTML = `<span class="spinner"></span> Generating...`;
        try {
          const res = await api(`/api/topics/${topic.id}/lessons/generate`, { method: "POST", body: {
            difficulty: $("#f-diff", body).value, learning_goals: $("#f-goals", body).value,
            estimated_duration: parseInt($("#f-dur", body).value) || 20, explanation_mode: $("#f-mode", body).value,
            source_material: $("#f-source", body).value, provider: $("#f-provider", body).value,
          }});
          toast("success", `Lesson generated using ${res.ai_meta.provider_used}${res.ai_meta.fallback_used ? " (fallback)" : ""}.`);
          closeModal(); state.lessonId = res.lesson.id; setView("lessons");
        } catch (e) {
          $("#gen-status", body).innerHTML = `<p style="color:var(--danger);font-size:13px">${esc(e.message)}</p>`;
          btn.disabled = false; btn.textContent = "Generate Lesson";
        }
      });
    },
  });
}

function manualLessonModal(topic) {
  openModal(`Add Lesson - ${topic.name}`, `
    <div class="form-group"><label>Title</label><input type="text" id="f-title"></div>
    <div class="form-group"><label>Introduction</label><textarea id="f-intro"></textarea></div>
    <div class="form-group"><label>Detailed Explanation</label><textarea id="f-detail" style="min-height:120px"></textarea></div>
    <div class="form-group"><label>Summary</label><textarea id="f-summary"></textarea></div>
    <div class="modal-actions"><button class="btn secondary" id="modal-cancel">Cancel</button><button class="btn" id="modal-save">Create Lesson</button></div>
  `, {
    onMount: (body) => {
      $("#modal-cancel", body).addEventListener("click", closeModal);
      $("#modal-save", body).addEventListener("click", async () => {
        const title = $("#f-title", body).value.trim();
        if (!title) { toast("error", "Title is required."); return; }
        try {
          const lesson = await api(`/api/topics/${topic.id}/lessons`, { method: "POST", body: {
            title, introduction: $("#f-intro", body).value, detailed_explanation: $("#f-detail", body).value,
            summary: $("#f-summary", body).value, objectives: [], key_concepts: [], examples: [],
            important_terms: [], common_mistakes: [], knowledge_check: [],
          }});
          toast("success", "Lesson created."); closeModal(); state.lessonId = lesson.id; setView("lessons");
        } catch (e) { toast("error", e.message); }
      });
    },
  });
}

function manualQuestionModal(topic) {
  openModal(`Add Question - ${topic.name}`, `
    <div class="form-group"><label>Type</label>
      <select id="f-type">
        <option value="mcq">Multiple Choice</option><option value="true_false">True/False</option>
        <option value="short_answer">Short Answer</option><option value="open_response">Open Response</option>
      </select></div>
    <div class="form-group"><label>Question Text</label><textarea id="f-text"></textarea></div>
    <div id="type-fields"></div>
    <div class="form-group"><label>Learning Objective</label><input type="text" id="f-obj"></div>
    <div class="form-group"><label>Explanation</label><textarea id="f-expl"></textarea></div>
    <div class="modal-actions"><button class="btn secondary" id="modal-cancel">Cancel</button><button class="btn" id="modal-save">Add Question</button></div>
  `, {
    wide: true,
    onMount: (body) => {
      function renderTypeFields() {
        const type = $("#f-type", body).value;
        const box = $("#type-fields", body);
        if (type === "mcq") {
          box.innerHTML = ["A", "B", "C", "D"].map(k => `<div class="form-group"><label>Option ${k}</label><input type="text" class="mcq-opt" data-key="${k}"></div>`).join("") +
            `<div class="form-group"><label>Correct Option</label><select id="f-correct">${["A","B","C","D"].map(k=>`<option>${k}</option>`).join("")}</select></div>
             <div class="form-group"><label>Marks Available</label><input type="number" id="f-marks" value="1"></div>`;
        } else if (type === "true_false") {
          box.innerHTML = `<div class="form-group"><label>Correct Answer</label><select id="f-tf"><option value="true">True</option><option value="false">False</option></select></div>
            <div class="form-group"><label>Marks Available</label><input type="number" id="f-marks" value="1"></div>`;
        } else if (type === "short_answer") {
          box.innerHTML = `<div class="form-group"><label>Accepted Answers (comma-separated)</label><input type="text" id="f-accepted" placeholder="HTTP, Hypertext Transfer Protocol"></div>
            <div class="form-group"><label>Marks Available</label><input type="number" id="f-marks" value="1"></div>`;
        } else {
          box.innerHTML = `<div class="form-group"><label>Rubric Criteria (one per line: "criterion, marks")</label>
            <textarea id="f-rubric" placeholder="Explains authentication, 2\nMentions authorisation distinction, 2\nUses relevant example, 1"></textarea></div>
            <div class="form-group"><label>Expected Concepts (comma-separated)</label><input type="text" id="f-concepts"></div>`;
        }
      }
      $("#f-type", body).addEventListener("change", renderTypeFields);
      renderTypeFields();
      $("#modal-cancel", body).addEventListener("click", closeModal);
      $("#modal-save", body).addEventListener("click", async () => {
        const type = $("#f-type", body).value;
        const text = $("#f-text", body).value.trim();
        if (!text) { toast("error", "Question text is required."); return; }
        const payload = { type, text, learning_objective: $("#f-obj", body).value, explanation: $("#f-expl", body).value };
        try {
          if (type === "mcq") {
            payload.options = $all(".mcq-opt", body).map(inp => ({ key: inp.dataset.key, text: inp.value.trim() })).filter(o => o.text);
            payload.correct_option = $("#f-correct", body).value;
            payload.marks_available = parseFloat($("#f-marks", body).value) || 1;
          } else if (type === "true_false") {
            payload.correct_answer = $("#f-tf", body).value === "true";
            payload.marks_available = parseFloat($("#f-marks", body).value) || 1;
          } else if (type === "short_answer") {
            payload.accepted_answers = $("#f-accepted", body).value.split(",").map(s => s.trim()).filter(Boolean);
            payload.marks_available = parseFloat($("#f-marks", body).value) || 1;
          } else {
            payload.rubric = $("#f-rubric", body).value.split("\n").map(l => l.trim()).filter(Boolean).map(l => {
              const idx = l.lastIndexOf(","); return { criterion: l.slice(0, idx).trim(), marks: parseFloat(l.slice(idx + 1)) || 1 };
            });
            payload.expected_concepts = $("#f-concepts", body).value.split(",").map(s => s.trim()).filter(Boolean);
          }
          await api(`/api/topics/${topic.id}/questions`, { method: "POST", body: payload });
          toast("success", "Question added."); closeModal(); openTopicDetail(topic.id);
        } catch (e) { toast("error", e.message); }
      });
    },
  });
}

// =============================================================== LESSONS
async function renderLessons() {
  await loadCourseSwitcher();
  if (!state.courseId) { $("#view-container").innerHTML = requireCourseHtml(); return; }
  if (!state.lessonId) {
    const topics = await api(`/api/courses/${state.courseId}/topics`);
    const allLessons = (await Promise.all(topics.map(t => api(`/api/topics/${t.id}/lessons`).then(ls => ls.map(l => ({ ...l, topicName: t.name })))))).flat();
    $("#view-container").innerHTML = `
      <div class="card-title-row"><h2>Lessons</h2></div>
      ${allLessons.length ? allLessons.map(l => `
        <div class="list-item" data-lesson="${l.id}">
          <div><strong>${esc(l.title)}</strong> ${l.generated_by_ai ? '<span class="badge purple">AI</span>' : '<span class="badge grey">Manual</span>'}
            <div class="meta">${esc(l.topicName)} · ${l.estimated_duration} min</div></div>
          <span class="badge ${l.progress_status === "Completed" ? "green" : "grey"}">${esc(l.progress_status)}</span>
        </div>`).join("") : `<div class="empty-state"><div class="icon">📖</div><p>No lessons yet. Open a topic to create one.</p>
          <button class="btn" onclick="setView('topics')">Go to Topics</button></div>`}
    `;
    $all("[data-lesson]").forEach(l => l.addEventListener("click", () => { state.lessonId = parseInt(l.dataset.lesson); renderLessons(); }));
    return;
  }

  const lesson = await api(`/api/lessons/${state.lessonId}`);
  $("#view-container").innerHTML = `
    <button class="btn ghost sm" id="back-btn">&larr; Back to Lessons</button>
    <div class="card" style="margin-top:10px">
      <div class="card-title-row">
        <h2>${esc(lesson.title)}</h2>
        ${lesson.generated_by_ai ? `<span class="badge purple">AI-generated · ${esc(lesson.ai_provider_used || "")}</span>` : '<span class="badge grey">Manual</span>'}
      </div>
      <div class="meta" style="margin-bottom:14px">⏱ ${lesson.estimated_duration} min · ${esc(lesson.difficulty)}</div>

      ${lesson.objectives.length ? `<div class="section-title">Learning Objectives</div>
        <p>By the end of this lesson, you should be able to:</p>
        <ul>${lesson.objectives.map(o => `<li>${esc(o)}</li>`).join("")}</ul>` : ""}

      ${lesson.introduction ? `<div class="section-title">Introduction</div><p>${esc(lesson.introduction)}</p>` : ""}

      ${lesson.key_concepts.length ? `<div class="section-title">Key Concepts</div>
        <div>${lesson.key_concepts.map(k => `<span class="chip">${esc(k)}</span>`).join("")}</div>` : ""}

      ${lesson.detailed_explanation ? `<div class="section-title">Detailed Explanation</div><p style="white-space:pre-wrap">${esc(lesson.detailed_explanation)}</p>` : ""}

      ${lesson.examples.length ? `<div class="section-title">Examples</div>
        ${lesson.examples.map(ex => `<pre style="background:var(--bg);border:1px solid var(--border);border-radius:8px;padding:12px;overflow-x:auto;white-space:pre-wrap">${esc(ex)}</pre>`).join("")}` : ""}

      ${lesson.important_terms.length ? `<div class="section-title">Important Terms</div>
        <div class="table-wrap"><table><tbody>${lesson.important_terms.map(t => `<tr><td style="width:200px"><strong>${esc(t.term)}</strong></td><td>${esc(t.definition)}</td></tr>`).join("")}</tbody></table></div>` : ""}

      ${lesson.common_mistakes.length ? `<div class="section-title">Common Mistakes</div>
        <ul>${lesson.common_mistakes.map(m => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}

      ${lesson.knowledge_check.length ? `<div class="section-title">Knowledge Check</div>
        ${lesson.knowledge_check.map((kc, i) => `
          <div class="card" style="margin-bottom:8px">
            <div style="font-weight:600;margin-bottom:8px">${i + 1}. ${esc(kc.question || "")}</div>
            ${(kc.options || []).map(o => `<div class="option-row" data-kc="${i}" data-val="${esc(o)}">${esc(o)}</div>`).join("")}
            <div class="meta" id="kc-result-${i}" style="margin-top:6px"></div>
          </div>`).join("")}` : ""}

      ${lesson.summary ? `<div class="section-title">Summary</div><p>${esc(lesson.summary)}</p>` : ""}
      ${lesson.next_steps ? `<div class="section-title">Next Steps</div><p>${esc(lesson.next_steps)}</p>` : ""}

      <div class="divider"></div>
      <button class="btn ${lesson.progress_status === "Completed" ? "secondary" : ""}" id="complete-btn" ${lesson.progress_status === "Completed" ? "disabled" : ""}>
        ${lesson.progress_status === "Completed" ? "✅ Lesson Completed" : "Mark Lesson Complete"}
      </button>
    </div>
  `;
  $("#back-btn").addEventListener("click", () => { state.lessonId = null; renderLessons(); });
  $("#complete-btn").addEventListener("click", async () => {
    await api(`/api/lessons/${lesson.id}/complete`, { method: "POST" });
    toast("success", "Lesson marked complete."); renderLessons();
  });
  $all("[data-kc]").forEach(row => row.addEventListener("click", () => {
    const kcIndex = row.dataset.kc;
    const kc = lesson.knowledge_check[kcIndex];
    const correct = row.dataset.val === kc.correct_answer;
    $all(`[data-kc="${kcIndex}"]`).forEach(r => r.classList.remove("selected"));
    row.classList.add("selected");
    $(`#kc-result-${kcIndex}`).innerHTML = correct
      ? `<span style="color:var(--success);font-weight:600">✓ Correct</span>`
      : `<span style="color:var(--danger);font-weight:600">✗ Not quite - correct answer: ${esc(kc.correct_answer)}</span>`;
  }));
}

// =========================================================== ASSESSMENTS
async function renderAssessments() {
  await loadCourseSwitcher();
  if (!state.courseId) { $("#view-container").innerHTML = requireCourseHtml(); return; }

  if (state.takingAssessment) { renderAssessmentTaking(); return; }

  const assessments = await api(`/api/courses/${state.courseId}/assessments`);
  $("#view-container").innerHTML = `
    <div class="card-title-row"><h2>Assessments</h2></div>
    ${assessments.length ? assessments.map(a => `
      <div class="list-item">
        <div><strong>${esc(a.title)}</strong> ${a.source === "ai" ? '<span class="badge purple">AI</span>' : '<span class="badge grey">Manual</span>'} ${a.is_adaptive_followup ? '<span class="badge amber">Adaptive Follow-Up</span>' : ""}
          <div class="meta">${a.question_count} questions · ${esc(a.difficulty)} · ${fmtDate(a.created_at)}</div></div>
        <button class="btn sm" data-start="${a.id}">Take Assessment</button>
      </div>`).join("") : `<div class="empty-state"><div class="icon">📝</div><p>No assessments yet. Open a topic and generate one.</p>
        <button class="btn" onclick="setView('topics')">Go to Topics</button></div>`}
  `;
  $all("[data-start]").forEach(b => b.addEventListener("click", () => startAssessment(parseInt(b.dataset.start))));
}

async function startAssessment(assessmentId) {
  try {
    const assessment = await api(`/api/assessments/${assessmentId}`);
    const attempt = await api(`/api/assessments/${assessmentId}/start`, { method: "POST" });
    state.takingAssessment = { assessment, attemptId: attempt.id, answers: {}, current: 0 };
    renderAssessmentTaking();
  } catch (e) { toast("error", e.message); }
}

function renderAssessmentTaking() {
  const t = state.takingAssessment;
  const questions = t.assessment.questions;
  const answeredCount = Object.keys(t.answers).filter(k => t.answers[k] && t.answers[k].length).length;

  $("#view-container").innerHTML = `
    <div class="card">
      <div class="card-title-row">
        <h2>${esc(t.assessment.title)}</h2>
        <span class="badge blue">${answeredCount}/${questions.length} answered</span>
      </div>
      <div class="progress-bar" style="margin-bottom:18px"><div style="width:${(answeredCount / questions.length) * 100}%"></div></div>
      <div id="questions-list"></div>
      <div class="divider"></div>
      <button class="btn block" id="submit-assessment-btn">Submit Assessment</button>
    </div>
  `;
  $("#questions-list").innerHTML = questions.map((q, i) => `
    <div class="question-card">
      <div class="q-head">
        <strong>Question ${i + 1} of ${questions.length}</strong>
        <span class="badge blue">${q.marks_available} mark${q.marks_available === 1 ? "" : "s"} · ${esc(q.type.replace("_", " "))}</span>
      </div>
      <p>${esc(q.text)}</p>
      ${renderAnswerInput(q)}
    </div>`).join("");

  questions.forEach(q => {
    if (q.type === "mcq") {
      $all(`[data-answer-mcq="${q.id}"]`).forEach(row => row.addEventListener("click", () => {
        t.answers[q.id] = row.dataset.key;
        $all(`[data-answer-mcq="${q.id}"]`).forEach(r => r.classList.remove("selected"));
        row.classList.add("selected");
        renderAssessmentTaking();
      }));
    } else if (q.type === "true_false") {
      $all(`[data-answer-tf="${q.id}"]`).forEach(row => row.addEventListener("click", () => {
        t.answers[q.id] = row.dataset.val;
        $all(`[data-answer-tf="${q.id}"]`).forEach(r => r.classList.remove("selected"));
        row.classList.add("selected");
        renderAssessmentTaking();
      }));
    } else {
      const input = $(`[data-answer-text="${q.id}"]`);
      if (input) {
        input.value = t.answers[q.id] || "";
        input.addEventListener("input", () => { t.answers[q.id] = input.value; });
      }
    }
  });

  $("#submit-assessment-btn").addEventListener("click", submitAssessment);
}

function renderAnswerInput(q) {
  const t = state.takingAssessment;
  if (q.type === "mcq") {
    return q.options.map(o => `<div class="option-row ${t.answers[q.id] === o.key ? "selected" : ""}" data-answer-mcq="${q.id}" data-key="${o.key}">
      <strong>${o.key}.</strong> ${esc(o.text)}</div>`).join("");
  }
  if (q.type === "true_false") {
    return ["true", "false"].map(v => `<div class="option-row ${t.answers[q.id] === v ? "selected" : ""}" data-answer-tf="${q.id}" data-val="${v}">
      ${v === "true" ? "True" : "False"}</div>`).join("");
  }
  if (q.type === "open_response") {
    return `<textarea data-answer-text="${q.id}" placeholder="Write your full response here..." style="min-height:120px"></textarea>
      <div class="hint" style="font-size:11.5px;color:var(--text-muted);margin-top:4px">This will be marked by AI against a rubric - labelled clearly as AI-assisted marking.</div>`;
  }
  return `<input type="text" data-answer-text="${q.id}" placeholder="Your answer">`;
}

async function submitAssessment() {
  const t = state.takingAssessment;
  const answers = t.assessment.questions.map(q => ({ question_id: q.id, answer: t.answers[q.id] || "" }));
  const btn = $("#submit-assessment-btn"); btn.disabled = true; btn.innerHTML = `<span class="spinner"></span> Marking...`;
  try {
    const result = await api(`/api/attempts/${t.attemptId}/submit`, { method: "POST", body: { answers, provider: "auto" } });
    state.takingAssessment = null;
    state.lastResult = result;
    state.attemptId = result.id;
    setView("results");
  } catch (e) { toast("error", e.message); btn.disabled = false; btn.textContent = "Submit Assessment"; }
}

// =============================================================== RESULTS
async function renderResults() {
  await loadCourseSwitcher();
  if (state.lastResult && state.lastResult.id === state.attemptId) { renderResultDetail(state.lastResult); return; }
  if (state.attemptId) {
    try { const result = await api(`/api/attempts/${state.attemptId}`); renderResultDetail(result); return; } catch (e) { /* fall through */ }
  }
  if (!state.courseId) { $("#view-container").innerHTML = requireCourseHtml(); return; }
  const progressData = await api(`/api/courses/${state.courseId}/progress`);
  const attempts = progressData.score_over_time.slice().reverse();
  $("#view-container").innerHTML = `
    <div class="card-title-row"><h2>Past Results</h2></div>
    ${attempts.length ? attempts.map(a => `
      <div class="list-item" data-attempt="${a.attempt_id}">
        <div><strong>${esc(a.assessment_title)}</strong><div class="meta">${fmtDate(a.date)}</div></div>
        <span class="badge ${a.passed ? "green" : "red"}">${fmtPct(a.percentage)} · ${a.passed ? "Passed" : "Review"}</span>
      </div>`).join("") : `<div class="empty-state"><div class="icon">✅</div><p>No assessment attempts yet.</p>
        <button class="btn" onclick="setView('assessments')">Take an Assessment</button></div>`}
  `;
  $all("[data-attempt]").forEach(el => el.addEventListener("click", async () => {
    state.attemptId = parseInt(el.dataset.attempt);
    const result = await api(`/api/attempts/${state.attemptId}`);
    renderResultDetail(result);
  }));
}

function renderResultDetail(result) {
  const feedback = result.feedback;
  $("#view-container").innerHTML = `
    <button class="btn ghost sm" id="back-btn">&larr; Back to Results</button>
    <div class="card" style="margin-top:10px;text-align:center">
      <div style="font-size:42px;font-weight:800">${fmtPct(result.percentage)}</div>
      <div style="color:var(--text-muted);margin-bottom:10px">${result.marks_earned} / ${result.marks_available} marks</div>
      <span class="badge ${result.passed ? "green" : "red"}" style="font-size:14px;padding:6px 16px">${result.passed ? "Passed" : "Needs Review"}</span>
      ${aiMetaLine({ provider_used: result.provider_used, fallback_used: result.fallback_used, processing_time_ms: result.processing_time_ms })}
    </div>

    ${result.mastery_changes && result.mastery_changes.length ? `
      <div class="section-title">Mastery Change</div>
      <div class="grid grid-2">
        ${result.mastery_changes.map(m => `
          <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center">
              <strong>${esc(m.topic_name)}</strong>
              <span class="mastery-badge ${mastery_class(m.level)}">${m.new_score.toFixed(0)}%</span>
            </div>
            <div class="meta">${m.previous_score.toFixed(0)}% -> ${m.new_score.toFixed(0)}% (${m.change >= 0 ? "+" : ""}${m.change.toFixed(1)})</div>
          </div>`).join("")}
      </div>` : ""}

    ${feedback ? `
      <div class="section-title">Personalised Feedback <span class="badge purple">AI-Assisted</span></div>
      <div class="card">
        ${feedback.summary ? `<p>${esc(feedback.summary)}</p>` : ""}
        ${feedback.strengths?.length ? `<strong>What You Did Well</strong><ul>${feedback.strengths.map(s => `<li>${esc(s)}</li>`).join("")}</ul>` : ""}
        ${feedback.weaknesses?.length ? `<strong>What Needs Improvement</strong><ul>${feedback.weaknesses.map(s => `<li>${esc(s)}</li>`).join("")}</ul>` : ""}
        ${feedback.important_mistakes?.length ? `<strong>Important Mistakes</strong><ul>${feedback.important_mistakes.map(s => `<li>${esc(s)}</li>`).join("")}</ul>` : ""}
        ${feedback.recommended_actions?.length ? `<strong>Recommended Revision</strong><ul>${feedback.recommended_actions.map(s => `<li>${esc(s)}</li>`).join("")}</ul>` : ""}
        ${feedback.next_learning_step ? `<strong>Next Learning Step</strong><p>${esc(feedback.next_learning_step)}</p>` : ""}
      </div>` : `<div class="section-title">Personalised Feedback</div><div class="card"><p style="color:var(--text-muted)">AI feedback was not available for this attempt (no provider configured or all providers failed).</p></div>`}

    <div class="section-title">Question Breakdown</div>
    ${result.answers.map((a, i) => `
      <div class="question-card">
        <div class="q-head">
          <strong>Q${i + 1}. ${esc(a.question_type.replace("_", " "))}</strong>
          <div style="display:flex;gap:8px;align-items:center">
            ${a.marking_method === "ai" ? '<span class="badge purple">AI-Assisted Marking</span>' : a.marking_method === "manual" ? '<span class="badge amber">Manual Review Needed</span>' : '<span class="badge blue">Deterministic</span>'}
            <span class="review-flag ${a.review_status}">${esc(a.review_status.replace("_", " "))}</span>
          </div>
        </div>
        <p>${esc(a.question_text)}</p>
        <p><strong>Your answer:</strong> ${esc(a.learner_answer) || "<em>No answer given</em>"}</p>
        ${a.correct_answer ? `<p><strong>Correct answer:</strong> ${esc(a.correct_answer)}</p>` : ""}
        <p><strong>Marks:</strong> ${a.marks_awarded} / ${a.marks_available} ${a.is_correct === true ? "✅" : a.is_correct === false ? "❌" : ""}</p>
        ${a.ai_feedback ? `<p style="color:var(--text-muted);font-size:13px"><strong>Feedback:</strong> ${esc(a.ai_feedback)}</p>` : ""}
        ${a.ai_criteria && a.ai_criteria.length ? `<div class="table-wrap"><table><thead><tr><th>Criterion</th><th>Awarded</th><th>Max</th></tr></thead><tbody>
          ${a.ai_criteria.map(c => `<tr><td>${esc(c.criterion || "")}</td><td>${esc(c.marks_awarded ?? "")}</td><td>${esc(c.max_marks ?? "")}</td></tr>`).join("")}
        </tbody></table></div>` : ""}
        ${a.ai_confidence !== null && a.ai_confidence !== undefined ? `<div class="meta">AI confidence: ${(a.ai_confidence * 100).toFixed(0)}%${a.ai_provider_used ? " · Provider: " + esc(a.ai_provider_used) : ""}</div>` : ""}
        ${a.explanation ? `<p style="color:var(--text-muted);font-size:13px"><strong>Explanation:</strong> ${esc(a.explanation)}</p>` : ""}
        ${a.marking_method === "ai" ? `<button class="btn sm secondary" data-remark="${a.answer_id}">Re-Mark with AI</button>` : ""}
      </div>`).join("")}
  `;
  $("#back-btn").addEventListener("click", () => { state.attemptId = null; state.lastResult = null; setView("results"); });
  $all("[data-remark]").forEach(b => b.addEventListener("click", async () => {
    try {
      toast("info", "Re-marking with AI...");
      await api(`/api/attempts/${result.id}/answers/${b.dataset.remark}/remark`, { method: "POST", body: { provider: "auto" } });
      toast("success", "Re-marked."); const fresh = await api(`/api/attempts/${result.id}`); renderResultDetail(fresh);
    } catch (e) { toast("error", e.message); }
  }));
}

function generateAssessmentModal(topic) {
  openModal(`Generate Assessment - ${topic.name}`, `
    <div class="form-group"><label>Title</label><input type="text" id="f-title" value="${esc(topic.name)} Assessment"></div>
    <div class="form-row">
      <div class="form-group"><label>Number of Questions</label><input type="number" id="f-num" value="8"></div>
      <div class="form-group"><label>Difficulty</label>
        <select id="f-diff">${["Beginner", "Intermediate", "Advanced"].map(d => `<option ${topic.difficulty === d ? "selected" : ""}>${d}</option>`).join("")}</select></div>
    </div>
    <div class="form-group"><label>Question Types</label>
      <div class="checkbox-row"><input type="checkbox" class="qtype" value="mcq" checked> Multiple Choice</div>
      <div class="checkbox-row"><input type="checkbox" class="qtype" value="true_false" checked> True/False</div>
      <div class="checkbox-row"><input type="checkbox" class="qtype" value="short_answer" checked> Short Answer</div>
      <div class="checkbox-row"><input type="checkbox" class="qtype" value="open_response"> Open Response</div>
    </div>
    <div class="form-group"><label>Time Limit (minutes, optional)</label><input type="number" id="f-time"></div>
    <div class="form-group"><label>AI Provider</label>${providerSelectHtml("f-provider", "generate_questions")}</div>
    <div class="form-group hint">If enough questions already exist in the bank, they'll be reused; otherwise AI generates the shortfall (validated and de-duplicated before saving).</div>
    <div class="modal-actions"><button class="btn secondary" id="modal-cancel">Cancel</button><button class="btn" id="modal-generate">Generate Assessment</button></div>
    <div id="gen-status"></div>
  `, {
    onMount: (body) => {
      $("#modal-cancel", body).addEventListener("click", closeModal);
      $("#modal-generate", body).addEventListener("click", async () => {
        const types = $all(".qtype", body).filter(c => c.checked).map(c => c.value);
        if (!types.length) { toast("error", "Select at least one question type."); return; }
        const btn = $("#modal-generate", body); btn.disabled = true; btn.innerHTML = `<span class="spinner"></span> Generating...`;
        try {
          const res = await api(`/api/topics/${topic.id}/assessments/generate`, { method: "POST", body: {
            title: $("#f-title", body).value, num_questions: parseInt($("#f-num", body).value) || 8,
            question_types: types, difficulty: $("#f-diff", body).value,
            time_limit_minutes: $("#f-time", body).value ? parseInt($("#f-time", body).value) : null,
            provider: $("#f-provider", body).value,
          }});
          toast("success", `Assessment created with ${res.assessment.question_count} questions.`);
          closeModal(); state.assessmentId = res.assessment.id; setView("assessments");
        } catch (e) {
          $("#gen-status", body).innerHTML = `<p style="color:var(--danger);font-size:13px">${esc(e.message)}</p>`;
          btn.disabled = false; btn.textContent = "Generate Assessment";
        }
      });
    },
  });
}

// ============================================================== PROGRESS
async function renderProgress() {
  await loadCourseSwitcher();
  if (!state.courseId) { $("#view-container").innerHTML = requireCourseHtml(); return; }
  const data = await api(`/api/courses/${state.courseId}/progress`);

  $("#view-container").innerHTML = `
    <div class="card-title-row"><h2>Progress - ${esc(currentCourse()?.name || "")}</h2></div>

    <div class="grid grid-cards" style="margin-bottom:18px">
      <div class="card stat-card">
        <div class="stat-label">Recent Average</div>
        <div class="stat-value">${data.trend.recent_average !== null ? fmtPct(data.trend.recent_average) : "-"}</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">Previous Average</div>
        <div class="stat-value">${data.trend.previous_average !== null ? fmtPct(data.trend.previous_average) : "-"}</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">Trend</div>
        <div class="stat-value" style="color:${data.trend.change > 0 ? 'var(--success)' : data.trend.change < 0 ? 'var(--danger)' : 'inherit'}">
          ${data.trend.change !== null ? (data.trend.change >= 0 ? "+" : "") + data.trend.change.toFixed(1) + " pts" : "Not enough data"}
        </div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="chart-card"><h3>Assessment Score Over Time</h3><canvas id="chart-score"></canvas></div>
      <div class="chart-card"><h3>Mastery by Topic</h3><canvas id="chart-mastery"></canvas></div>
      <div class="chart-card"><h3>Questions Correct vs Incorrect</h3><canvas id="chart-correct"></canvas></div>
      <div class="chart-card"><h3>Assessment Attempts Over Time</h3><canvas id="chart-attempts"></canvas></div>
      <div class="chart-card"><h3>Revision Task Completion</h3><canvas id="chart-revision"></canvas></div>
    </div>
  `;

  destroyCharts();
  const theme = document.documentElement.getAttribute("data-theme");
  const gridColor = theme === "dark" ? "#262b4d" : "#e3e6f0";
  const textColor = theme === "dark" ? "#9aa0c3" : "#5b6280";
  Chart.defaults.color = textColor; Chart.defaults.borderColor = gridColor;

  state.charts.score = new Chart($("#chart-score"), {
    type: "line",
    data: { labels: data.score_over_time.map(s => new Date(s.date).toLocaleDateString()),
      datasets: [{ label: "Score %", data: data.score_over_time.map(s => s.percentage), borderColor: "#4f5bd5", backgroundColor: "rgba(79,91,213,.15)", fill: true, tension: .3 }] },
    options: { scales: { y: { min: 0, max: 100 } } },
  });
  state.charts.mastery = new Chart($("#chart-mastery"), {
    type: "bar",
    data: { labels: data.mastery_by_topic.map(m => m.topic_name), datasets: [{ label: "Mastery %", data: data.mastery_by_topic.map(m => m.mastery_score), backgroundColor: "#7c3aed" }] },
    options: { scales: { y: { min: 0, max: 100 } } },
  });
  state.charts.correct = new Chart($("#chart-correct"), {
    type: "doughnut",
    data: { labels: ["Correct", "Incorrect", "Partial"], datasets: [{ data: [data.correct_vs_incorrect.correct, data.correct_vs_incorrect.incorrect, data.correct_vs_incorrect.partial], backgroundColor: ["#1a9c6f", "#d64550", "#c88a12"] }] },
  });
  state.charts.attempts = new Chart($("#chart-attempts"), {
    type: "bar",
    data: { labels: data.attempts_over_time.map(a => a.date), datasets: [{ label: "Attempts", data: data.attempts_over_time.map(a => a.attempts), backgroundColor: "#2b8fd6" }] },
  });
  const rc = data.revision_completion;
  state.charts.revision = new Chart($("#chart-revision"), {
    type: "doughnut",
    data: { labels: Object.keys(rc), datasets: [{ data: Object.values(rc), backgroundColor: ["#9aa0c3", "#c88a12", "#1a9c6f"] }] },
  });
}

function destroyCharts() { Object.values(state.charts).forEach(c => c && c.destroy()); state.charts = {}; }

// =============================================================== MASTERY
async function renderMastery() {
  await loadCourseSwitcher();
  if (!state.courseId) { $("#view-container").innerHTML = requireCourseHtml(); return; }
  const topics = await api(`/api/courses/${state.courseId}/topics`);
  $("#view-container").innerHTML = `
    <div class="card-title-row"><h2>Mastery by Topic</h2></div>
    <div id="mastery-list"></div>
  `;
  const list = $("#mastery-list");
  for (const t of topics) {
    const detail = await api(`/api/topics/${t.id}/mastery`);
    const comp = detail.live_calculation.components;
    const card = document.createElement("div");
    card.className = "card";
    card.style.marginBottom = "12px";
    card.innerHTML = `
      <div class="card-title-row">
        <h3>${esc(t.name)}</h3>
        <span class="mastery-badge ${mastery_class(t.mastery_level)}">${t.mastery_score.toFixed(1)}% · ${esc(t.mastery_level)}</span>
      </div>
      <div class="progress-bar" style="margin-bottom:10px"><div style="width:${t.mastery_score}%"></div></div>
      <div class="table-wrap"><table>
        <tbody>
          <tr><td>Recent Assessment Average (55%)</td><td>${comp.recent_assessment_average}% <span class="meta">(${comp.recent_attempts_considered} attempts)</span></td></tr>
          <tr><td>Lesson Completion (20%)</td><td>${comp.lesson_completion_rate}% <span class="meta">(${comp.lessons_completed}/${comp.lessons_total} lessons)</span></td></tr>
          <tr><td>Knowledge Check Engagement (15%)</td><td>${comp.knowledge_check_engagement}%</td></tr>
          <tr><td>Evidence Confidence (10%)</td><td>${comp.evidence_confidence}%</td></tr>
        </tbody>
      </table></div>
      <div class="meta" style="margin-top:8px">This score is calculated deterministically from real stored data - never estimated by AI.</div>
    `;
    list.appendChild(card);
  }
  if (!topics.length) list.innerHTML = `<div class="empty-state"><div class="icon">🏆</div><p>No topics yet.</p></div>`;
}

// ============================================================== REVISION
async function renderRevision() {
  await loadCourseSwitcher();
  if (!state.courseId) { $("#view-container").innerHTML = requireCourseHtml(); return; }
  const [tasks, plan] = await Promise.all([
    api(`/api/courses/${state.courseId}/revision`), api(`/api/courses/${state.courseId}/study-plan`),
  ]);
  $("#view-container").innerHTML = `
    <div class="card-title-row"><h2>Revision Planner</h2><button class="btn" id="gen-revision-btn">✨ Generate Revision Plan</button></div>
    <div id="revision-tasks">
      ${tasks.length ? tasks.map(t => `
        <div class="list-item">
          <div>
            <strong>#${t.priority} ${esc(t.topic_name)}</strong> ${t.generated_by_ai ? '<span class="badge purple">AI</span>' : ""}
            <div class="meta">${esc(t.reason)}</div>
            <div class="meta">Activity: ${esc(t.activity)} (${t.suggested_duration_minutes} min)</div>
          </div>
          <select data-task="${t.id}">
            ${["Not Started", "In Progress", "Completed"].map(s => `<option ${t.status === s ? "selected" : ""}>${s}</option>`).join("")}
          </select>
        </div>`).join("") : `<div class="empty-state"><div class="icon">🔁</div><p>No revision plan yet - generate one from your assessment results.</p></div>`}
    </div>

    <div class="section-title">Weekly Study Plan</div>
    <div class="grid grid-cards">
      ${plan.map(p => `
        <div class="card">
          <h3>${esc(p.day)}</h3>
          <p style="font-size:13px;color:var(--text-muted)">${esc(p.activity)}</p>
          ${p.duration_minutes ? `<span class="badge blue">${p.duration_minutes} min</span>` : ""}
        </div>`).join("")}
    </div>
  `;
  $("#gen-revision-btn").addEventListener("click", async () => {
    try {
      toast("info", "Generating revision plan...");
      await api(`/api/courses/${state.courseId}/revision/generate`, { method: "POST", body: { provider: "auto", available_study_minutes_per_week: 180 } });
      toast("success", "Revision plan generated."); renderRevision();
    } catch (e) { toast("error", e.message); }
  });
  $all("[data-task]").forEach(sel => sel.addEventListener("change", async () => {
    await api(`/api/revision/${sel.dataset.task}`, { method: "PUT", body: { status: sel.value } });
    toast("success", "Updated."); renderRevision();
  }));
}

// ================================================================= TUTOR
async function renderTutor() {
  await loadCourseSwitcher();
  if (!state.courseId) { $("#view-container").innerHTML = requireCourseHtml(); return; }
  const topics = await api(`/api/courses/${state.courseId}/topics`);
  $("#view-container").innerHTML = `
    <div class="form-row" style="margin-bottom:14px">
      <div class="form-group"><label>Focus Topic (optional)</label>
        <select id="tutor-topic"><option value="">General (course-level)</option>
          ${topics.map(t => `<option value="${t.id}">${esc(t.name)}</option>`).join("")}</select></div>
      <div class="form-group"><label>AI Provider</label>${providerSelectHtml("tutor-provider", "tutor_chat")}</div>
    </div>
    <div class="tutor-panel">
      <div class="tutor-messages" id="tutor-messages"></div>
      <div class="tutor-input-row">
        <textarea id="tutor-input" placeholder="Ask about this topic, e.g. 'Explain this more simply' or 'Test me on this'"></textarea>
        <button class="btn" id="tutor-send">Send</button>
      </div>
    </div>
  `;
  renderTutorMessages();
  $("#tutor-send").addEventListener("click", sendTutorMessage);
  $("#tutor-input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendTutorMessage(); } });
}

function renderTutorMessages() {
  const box = $("#tutor-messages");
  if (!box) return;
  box.innerHTML = state.tutorHistory.length ? state.tutorHistory.map(m => `
    <div class="tutor-msg ${m.role}">${esc(m.text)}${m.meta ? aiMetaLine(m.meta) : ""}</div>`).join("") :
    `<div class="empty-state"><div class="icon">🤖</div><p>Ask the AI Tutor anything about your current course or topic. It only uses this course's real content and your actual weak areas - never invented information.</p></div>`;
  box.scrollTop = box.scrollHeight;
}

async function sendTutorMessage() {
  const input = $("#tutor-input");
  const message = input.value.trim();
  if (!message) return;
  input.value = "";
  state.tutorHistory.push({ role: "user", text: message });
  renderTutorMessages();
  try {
    const res = await api("/api/tutor/chat", { method: "POST", body: {
      message, course_id: state.courseId, topic_id: $("#tutor-topic").value ? parseInt($("#tutor-topic").value) : null,
      provider: $("#tutor-provider").value,
    }});
    state.tutorHistory.push({ role: "ai", text: res.reply, meta: { provider_used: res.provider_used, fallback_used: res.fallback_used, model_used: res.model_used } });
  } catch (e) {
    state.tutorHistory.push({ role: "ai", text: `⚠️ ${e.message}` });
  }
  renderTutorMessages();
}

// =============================================================== REPORTS
async function renderReports() {
  await loadCourseSwitcher();
  const reports = await api("/api/reports");
  $("#view-container").innerHTML = `
    <div class="card-title-row"><h2>Reports</h2></div>
    <div class="card" style="margin-bottom:18px">
      <div class="form-row">
        <div class="form-group"><label>Report Type</label>
          <select id="r-type">
            <option value="course_progress">Course Progress Report</option>
            <option value="topic_mastery">Topic Mastery Report</option>
            <option value="revision">Revision Report</option>
            <option value="learning_summary">Learning Summary</option>
            <option value="assessment">Assessment Report (needs attempt ID)</option>
          </select></div>
        <div class="form-group" id="attempt-id-group" style="display:none"><label>Attempt ID</label><input type="number" id="r-attempt"></div>
        <div class="form-group"><label>Format</label>
          <select id="r-format"><option value="json">View in app</option><option value="markdown">Markdown</option><option value="html">HTML</option><option value="txt">Plain Text</option></select></div>
      </div>
      <button class="btn" id="gen-report-btn">Generate Report</button>
    </div>
    <div id="report-output"></div>
    <div class="section-title">Report History</div>
    <div id="report-history">
      ${reports.length ? reports.map(r => `
        <div class="list-item" data-report="${r.id}">
          <div><strong>${esc(r.title)}</strong><div class="meta">${esc(r.report_type)} · ${fmtDate(r.generated_at)}</div></div>
          <span class="badge blue">View</span>
        </div>`).join("") : `<div class="empty-state"><div class="icon">📄</div><p>No reports generated yet.</p></div>`}
    </div>
  `;
  $("#r-type").addEventListener("change", () => {
    $("#attempt-id-group").style.display = $("#r-type").value === "assessment" ? "" : "none";
  });
  $("#gen-report-btn").addEventListener("click", async () => {
    const type = $("#r-type").value, format = $("#r-format").value;
    if (type !== "assessment" && !state.courseId) { toast("error", "Select a course first."); return; }
    const payload = { report_type: type, format, course_id: state.courseId };
    if (type === "assessment") payload.assessment_id = parseInt($("#r-attempt").value);
    try {
      if (format === "json") {
        const res = await api("/api/reports/generate", { method: "POST", body: payload });
        $("#report-output").innerHTML = `<div class="card"><h3>${esc(res.title)}</h3><pre style="white-space:pre-wrap;font-size:12px;max-height:420px;overflow:auto">${esc(JSON.stringify(res.content_json, null, 2))}</pre>
          <div style="display:flex;gap:8px;margin-top:10px">
            <button class="btn sm secondary" id="dl-json">Download JSON</button>
          </div></div>`;
        $("#dl-json").addEventListener("click", () => downloadText(`${res.title}.json`, JSON.stringify(res.content_json, null, 2), "application/json"));
        toast("success", "Report generated.");
        renderReports();
      } else {
        const res = await fetch("/api/reports/generate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
        const text = await res.text();
        if (!res.ok) throw new Error("Report generation failed.");
        const ext = format === "markdown" ? "md" : format;
        $("#report-output").innerHTML = `<div class="card"><h3>Report (${format})</h3>
          ${format === "html" ? `<iframe style="width:100%;height:420px;border:1px solid var(--border);border-radius:8px" srcdoc="${esc(text)}"></iframe>` : `<pre style="white-space:pre-wrap;font-size:12px;max-height:420px;overflow:auto">${esc(text)}</pre>`}
          <button class="btn sm secondary" id="dl-file" style="margin-top:10px">Download ${format.toUpperCase()}</button></div>`;
        $("#dl-file").addEventListener("click", () => downloadText(`report.${ext}`, text, format === "html" ? "text/html" : "text/plain"));
        toast("success", "Report generated.");
      }
    } catch (e) { toast("error", e.message); }
  });
  $all("[data-report]").forEach(el => el.addEventListener("click", async () => {
    const r = await api(`/api/reports/${el.dataset.report}`);
    $("#report-output").innerHTML = `<div class="card"><h3>${esc(r.title)}</h3><pre style="white-space:pre-wrap;font-size:12px;max-height:420px;overflow:auto">${esc(JSON.stringify(r.content_json, null, 2))}</pre></div>`;
    window.scrollTo(0, 0);
  }));
}

// ============================================================= PROVIDERS
async function renderProviders() {
  const providers = await api("/api/ai/providers");
  const logs = await api("/api/ai/logs?limit=25");
  $("#view-container").innerHTML = `
    <div class="card-title-row"><h2>AI Providers</h2><button class="btn" id="test-all-btn">Test All</button></div>
    <div class="grid grid-cards" id="providers-grid"></div>
    <div class="section-title">Recent AI Activity Log</div>
    <div class="table-wrap"><table>
      <thead><tr><th>Time</th><th>Operation</th><th>Provider</th><th>Model</th><th>Latency</th><th>Success</th><th>Fallback</th><th>Error</th></tr></thead>
      <tbody>${logs.length ? logs.map(l => `
        <tr><td>${fmtDate(l.timestamp)}</td><td>${esc(l.operation)}</td><td>${esc(l.provider || "-")}</td><td>${esc(l.model || "-")}</td>
          <td>${l.latency_ms || "-"}ms</td><td>${l.success ? "✅" : "❌"}</td><td>${l.fallback_used ? "Yes" : "No"}</td><td>${esc(l.error_category || "-")}</td></tr>`).join("") :
        `<tr><td colspan="8" style="text-align:center;color:var(--text-muted)">No AI activity yet.</td></tr>`}
      </tbody></table></div>
  `;
  function card(p) {
    return `
      <div class="card" id="provider-card-${p.name}">
        <div class="card-title-row"><h3>${esc(p.display_name)}</h3>
          <span class="badge ${p.configured ? "green" : "grey"}">${p.configured ? "Configured" : "Not Configured"}</span></div>
        <div class="meta">Model: ${esc(p.model)}</div>
        <div class="meta" id="provider-status-${p.name}">
          ${p.available === undefined ? "Not tested yet" : p.available ? `<span style="color:var(--success)">✅ Available - ${p.latency_ms}ms</span>` : `<span style="color:var(--danger)">❌ ${esc(p.error || "Unavailable")}</span>`}
        </div>
        <button class="btn sm secondary" data-test="${p.name}" style="margin-top:10px">Test ${esc(p.display_name)}</button>
      </div>`;
  }
  $("#providers-grid").innerHTML = providers.map(card).join("");
  $all("[data-test]").forEach(b => b.addEventListener("click", async () => {
    b.disabled = true; b.innerHTML = `<span class="spinner"></span> Testing...`;
    try {
      const res = await api(`/api/ai/test/${b.dataset.test}`, { method: "POST" });
      $(`#provider-status-${res.provider}`).innerHTML = res.available
        ? `<span style="color:var(--success)">✅ Available - ${res.latency_ms}ms</span>`
        : `<span style="color:var(--danger)">❌ ${esc(res.error || "Unavailable")}</span>`;
    } catch (e) { toast("error", e.message); }
    b.disabled = false; b.textContent = `Test ${b.dataset.test}`;
    renderProviders();
  }));
  $("#test-all-btn").addEventListener("click", async () => {
    toast("info", "Testing all providers...");
    await api("/api/ai/test-all", { method: "POST" });
    renderProviders();
  });
}

// ============================================================== SETTINGS
async function renderSettings() {
  const [config, routing] = await Promise.all([api("/api/config"), api("/api/ai/routing")]);
  state.routing = routing;
  $("#view-container").innerHTML = `
    <div class="section-title">Appearance</div>
    <div class="card">
      <p>Theme is remembered on this device.</p>
      <button class="btn secondary" onclick="document.getElementById('theme-toggle').click()">Toggle Dark / Light Mode</button>
    </div>

    <div class="section-title">Per-Feature AI Provider Routing (default: Automatic)</div>
    <div class="card">
      <p class="hint" style="margin-bottom:12px">These set the default provider pre-selected in each AI action's form. "Automatic" tries OpenAI -> Claude -> Gemini in order and falls back on failure.</p>
      ${OPERATIONS.map(op => `
        <div class="form-row" style="align-items:center">
          <div style="flex:2">${esc(op.label)}</div>
          <div style="flex:1">${providerSelectHtml("route-" + op.key, op.key)}</div>
        </div>`).join("")}
      <button class="btn" id="save-routing-btn" style="margin-top:12px">Save Routing Preferences</button>
    </div>

    <div class="section-title">Application Configuration</div>
    <div class="card">
      <table>
        <tbody>
          <tr><td>Application</td><td>${esc(config.app_name)} v${esc(config.version)}</td></tr>
          <tr><td>Pass Threshold</td><td>${config.pass_threshold_percent}%</td></tr>
          <tr><td>Mastery Threshold ("Topics Mastered" count)</td><td>${config.mastery_threshold_percent}%</td></tr>
          <tr><td>Default Quiz Size</td><td>${config.default_quiz_size} questions</td></tr>
          <tr><td>AI Configured</td><td>${config.ai_configured ? "Yes" : "No - deterministic features only"}</td></tr>
        </tbody>
      </table>
      <p class="hint">These values are set via environment variables (.env) and are not editable from the UI.</p>
    </div>
  `;
  $("#save-routing-btn").addEventListener("click", async () => {
    const payload = {};
    OPERATIONS.forEach(op => { payload[op.key] = $("#route-" + op.key).value; });
    await api("/api/ai/routing", { method: "POST", body: payload });
    toast("success", "Routing preferences saved.");
  });
}

// ================================================================== INIT
const RENDERERS = {
  dashboard: renderDashboard, courses: renderCourses, topics: renderTopics, lessons: renderLessons,
  assessments: renderAssessments, results: renderResults, progress: renderProgress, mastery: renderMastery,
  revision: renderRevision, tutor: renderTutor, reports: renderReports, providers: renderProviders,
  settings: renderSettings,
};

document.addEventListener("DOMContentLoaded", async () => {
  initTheme();
  initNav();
  await refreshCurrentView();
});
