/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onMounted } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class StudentDashboard extends Component {

    setup() {
        this.orm        = useService("orm");
        this.action     = useService("action");   // for navigating to records
        this.charts     = {};
        this._searchTimer = null;

        this.state = useState({
            total_students: 0,
            total_present: 0,
            total_lectures: 0,
            attendance_percent: 0,
            kpi_mode: "average",
            total_faculty: 0,
            total_classes: 0,
            total_subjects: 0,
            total_departments: 0,
            matched_student_ids: [],  // resolved IDs from student_name search — used by _baseDomain
            departments: [],
            classes: [],
            subjects: [],
            department_id: null,
            class_id: null,
            subject_id: null,
            student_name: null,
            semester: null,
            suggestions: [],
            suggestion_loading: false,
            show_no_results: false,
        });

        onMounted(this.loadDashboard.bind(this));
    }

    async loadDashboard() {
        try {
        try {
            this.state.departments = await this.orm.searchRead("school.department", [], ["id", "name"]);
        } catch(e) { this.state.departments = []; }
        try {
            this.state.classes = await this.orm.searchRead("student.class", [], ["id", "name"]);
        } catch(e) { this.state.classes = []; }

        // ── Load subjects filtered by semester + department ────────
        await this._loadFilteredSubjects();

        // Resolve student_name → matched student IDs so _baseDomain can use them for attendance
        if (this.state.student_name) {
            try {
                const matched = await this.orm.searchRead(
                    "student.student",
                    [['name', 'ilike', this.state.student_name]],
                    ["id"],
                    { limit: 100 }
                );
                this.state.matched_student_ids = matched.map(s => s.id);
            } catch(accessErr) {
                this.state.matched_student_ids = [];
            }
        } else {
            this.state.matched_student_ids = [];
        }

        const data = await this.orm.call(
            "student.attendance.line",
            "get_dashboard_data",
            [],
            {
                department_id: this.state.department_id,
                class_id:      this.state.class_id,
                subject_id:    this.state.subject_id,
                student_name:  this.state.student_name,
                semester:      this.state.semester,
            }
        );

        this.state.total_students     = data.total_students;
        this.state.total_present      = data.total_present;
        this.state.total_lectures     = data.total_lectures || 0;
        this.state.attendance_percent = data.attendance_percent;
        this.state.kpi_mode           = data.kpi_mode || "average";
        this.state.total_faculty      = data.total_faculty     || 0;
        this.state.total_classes      = data.total_classes     || 0;
        this.state.total_subjects     = data.total_subjects    || 0;
        this.state.total_departments  = data.total_departments || 0;

        setTimeout(() => this.renderCharts(data), 60);
        } catch(e) { console.warn("Dashboard load error (access):", e); }
    }

    // ── KPI CARD CLICK HANDLERS ──────────────────────────────────

    /**
     * Reload subjects dropdown filtered by active semester + department.
     * Called on init and whenever semester or department filter changes.
     * - No filters → all subjects
     * - Semester selected → only subjects of that semester
     * - Department selected → only subjects of that department
     * - Both → intersection
     */
    async _loadFilteredSubjects() {
        const domain = [['status', '=', 'active']];  // Only active subjects
        if (this.state.semester) {
            domain.push(['semester', '=', String(this.state.semester)]);
        }
        if (this.state.department_id) {
            domain.push(['department_id', '=', parseInt(this.state.department_id)]);
        }
        try {
            this.state.subjects = await this.orm.searchRead(
                "student.subject", domain, ["id", "name"], { order: "name asc" }
            );
        } catch(e) { this.state.subjects = []; }
        // If currently selected subject is no longer in the filtered list, clear it
        if (this.state.subject_id) {
            const ids = this.state.subjects.map(s => s.id.toString());
            if (!ids.includes(String(this.state.subject_id))) {
                this.state.subject_id = null;
            }
        }
    }

    /** Build domain based on ALL current active filters */
    _baseDomain(model) {
        const domain = [];

        // ── Department filter ──────────────────────────────────────
        if (this.state.department_id) {
            const deptId = parseInt(this.state.department_id);
            if (model === 'school.department') {
                domain.push(['id', '=', deptId]);
            } else if (model === 'student.student') {
                domain.push(['department_id', '=', deptId]);
            } else {
                // attendance.line, faculty, class, subject
                domain.push(['department_id', '=', deptId]);
            }
        }

        // ── Class filter ───────────────────────────────────────────
        if (this.state.class_id) {
            const classId = parseInt(this.state.class_id);
            if (model === 'student.student') {
                domain.push(['class_id', '=', classId]);
            } else if (model === 'student.attendance.line') {
                domain.push(['class_id', '=', classId]);
            }
        }

        // ── Subject filter ─────────────────────────────────────────
        if (this.state.subject_id) {
            const subjectId = parseInt(this.state.subject_id);
            if (model === 'student.attendance.line') {
                domain.push(['subject_id', '=', subjectId]);
            }
        }

        // ── Semester filter ────────────────────────────────────────
        if (this.state.semester) {
            if (model === 'student.student') {
                domain.push(['current_semester', '=', String(this.state.semester)]);
            } else if (model === 'student.attendance.line') {
                domain.push(['semester', '=', String(this.state.semester)]);
            }
        }

        // ── Student name filter ────────────────────────────────────
        // For student.student: filter by name
        // For attendance.line: filter by student_id.name using stored matched IDs
        if (this.state.student_name) {
            if (model === 'student.student') {
                domain.push(['name', 'ilike', this.state.student_name]);
            } else if (model === 'student.attendance.line') {
                // Use the resolved student IDs stored from last dashboard load
                if (this.state.matched_student_ids && this.state.matched_student_ids.length > 0) {
                    domain.push(['student_id', 'in', this.state.matched_student_ids]);
                } else {
                    // Fallback: filter by name on the related field
                    domain.push(['student_id.name', 'ilike', this.state.student_name]);
                }
            }
        }

        return domain;
    }

    // Total Students → Students list
    onClickStudents() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Students',
            res_model: 'student.student',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: this._baseDomain('student.student'),
        });
    }

    // Total Present → Attendance lines filtered to present
    onClickPresent() {
        const domain = this._baseDomain('student.attendance.line');
        domain.push(['status', '=', 'present']);
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Present Records',
            res_model: 'student.attendance.line',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain,
        });
    }

    // Total Absent → Attendance lines filtered to absent
    onClickAbsent() {
        const domain = this._baseDomain('student.attendance.line');
        domain.push(['status', '=', 'absent']);
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Absent Records',
            res_model: 'student.attendance.line',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain,
        });
    }

    // Attendance % → All attendance lines
    onClickAttendancePct() {
        const domain = this._baseDomain('student.attendance.line');
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Attendance Records',
            res_model: 'student.attendance.line',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain,
        });
    }

    // Total Faculty → Faculty list
    onClickFaculty() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Faculty',
            res_model: 'school.faculty',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: this._baseDomain('school.faculty'),
        });
    }

    // Total Classes → Classes list
    onClickClasses() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Classes',
            res_model: 'student.class',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: this._baseDomain('student.class'),
        });
    }

    // Total Subjects → Subjects list
    onClickSubjects() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Subjects',
            res_model: 'student.subject',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: this._baseDomain('student.subject'),
        });
    }

    // Total Departments → Departments list
    onClickDepartments() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Departments',
            res_model: 'school.department',
            view_mode: 'list,form',
            views: [[false, 'list'], [false, 'form']],
            domain: this._baseDomain('school.department'),
        });
    }

    // ── AUTOCOMPLETE ──────────────────────────────────────────────

    _positionDropdown() {
        const input    = document.getElementById('student_search_input');
        const dropdown = document.getElementById('student_suggestions');
        if (!input || !dropdown) return;
        const rect = input.getBoundingClientRect();
        dropdown.style.top   = (rect.bottom + 4) + 'px';
        dropdown.style.left  = rect.left + 'px';
        dropdown.style.width = Math.max(rect.width, 260) + 'px';
    }

    async _fetchSuggestions(nameFilter) {
    const domain = [];
    if (this.state.department_id)
        domain.push(['department_id', '=', parseInt(this.state.department_id)]);
    if (this.state.class_id)
        domain.push(['class_id', '=', parseInt(this.state.class_id)]);
    if (nameFilter && nameFilter.length > 0)
        domain.push(['name', 'ilike', nameFilter]);

    this.state.suggestion_loading = true;
    this.state.show_no_results    = false;
    try {
        let students = [];
        try {
            students = await this.orm.searchRead(
                "student.student", domain, ["id", "name", "class_id"], { limit: 10 }
            );
        } catch(accessErr) {
            students = [];
        }
            this.state.suggestions    = students.map(s => ({
                id: s.id, name: s.name,
                class_name: s.class_id ? s.class_id[1] : '',
            }));
            this.state.show_no_results = this.state.suggestions.length === 0;
        } catch (e) {
            this.state.suggestions = [];
        } finally {
            this.state.suggestion_loading = false;
        }
    }

    async showSuggestions() {
        const dropdown = document.getElementById('student_suggestions');
        const input    = document.getElementById('student_search_input');
        if (!dropdown) return;
        this._positionDropdown();
        dropdown.style.display = 'block';
        await this._fetchSuggestions(input ? input.value.trim() : '');
        this._positionDropdown();
    }

    hideSuggestions() {
        setTimeout(() => {
            const dropdown = document.getElementById('student_suggestions');
            if (dropdown) dropdown.style.display = 'none';
            this.state.suggestions     = [];
            this.state.show_no_results = false;
        }, 220);
    }

    selectSuggestion(ev, name) {
        ev.preventDefault();
        const input    = document.getElementById('student_search_input');
        const dropdown = document.getElementById('student_suggestions');
        if (input) input.value = name;
        if (dropdown) dropdown.style.display = 'none';
        this.state.suggestions  = [];
        this.state.student_name = name;
        this.loadDashboard();
    }

    // ── FILTER HANDLERS ───────────────────────────────────────────

    filterDepartment(ev) {
        this.state.department_id = ev.target.value || null;
        this.state.subject_id    = null;  // reset subject when dept changes
        const input = document.getElementById('student_search_input');
        if (input) input.value = '';
        this.state.student_name = null;
        this.state.suggestions  = [];
        const dropdown = document.getElementById('student_suggestions');
        if (dropdown) dropdown.style.display = 'none';
        this.loadDashboard();
    }

    filterClass(ev) {
        this.state.class_id = ev.target.value || null;
        const input = document.getElementById('student_search_input');
        this._fetchSuggestions(input ? input.value.trim() : '');
        this.loadDashboard();
    }

    filterSubject(ev) { this.state.subject_id = ev.target.value || null; this.loadDashboard(); }

    filterSemester(ev) {
        this.state.semester    = ev.target.value || null;
        this.state.subject_id  = null;  // reset subject — different semester has different subjects
        this.loadDashboard();
    }

    filterStudentName(ev) {
        const val = ev.target.value.trim();
        this.state.student_name = val || null;
        if (this._suggestTimer) clearTimeout(this._suggestTimer);
        this._suggestTimer = setTimeout(async () => {
            await this._fetchSuggestions(val);
            this._positionDropdown();
            const dropdown = document.getElementById('student_suggestions');
            if (dropdown && (this.state.suggestions.length > 0 || this.state.show_no_results))
                dropdown.style.display = 'block';
        }, 250);
        if (this._searchTimer) clearTimeout(this._searchTimer);
        this._searchTimer = setTimeout(() => this.loadDashboard(), 400);
    }

    // ── CHART HELPERS ─────────────────────────────────────────────

    destroyCharts() {
        for (const key in this.charts) {
            try { this.charts[key].destroy(); } catch(e) {}
        }
        this.charts = {};
    }

    _sizeCanvas(canvasId) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;
        const card = canvas.closest(".dash-card");
        if (!card) return canvas;
        const titleEl = card.querySelector(".dash-card-title");
        const titleH  = titleEl ? titleEl.offsetHeight + 10 : 22;
        const cardH   = card.clientHeight;
        const h       = Math.max(80, cardH - titleH - 26);
        canvas.style.height = h + "px";
        canvas.style.width  = "100%";
        return canvas;
    }

    renderCharts(data) {
        this.destroyCharts();

        const defaults = {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
        };

        if (data.department_chart) {
            const ctx = this._sizeCanvas("department_chart");
            if (ctx) {
                this.charts.dept = new Chart(ctx, {
                    type: "bar",
                    data: {
                        labels: data.department_chart.labels,
                        datasets: [{
                            label: "Present",
                            data: data.department_chart.datasets[0].data,
                            backgroundColor: ["#4f46e5","#7c3aed","#db2777","#ea580c","#16a34a","#0891b2","#f59e0b","#6366f1"],
                            borderRadius: 6,
                        }]
                    },
                    options: { ...defaults, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } }
                });
            }
        }

        if (data.month_chart) {
            const ctx = this._sizeCanvas("monthly_chart");
            if (ctx) {
                this.charts.month = new Chart(ctx, {
                    type: "line",
                    data: data.month_chart,
                    options: { ...defaults, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } }
                });
            }
        }

        if (data.subject_chart) {
            const ctx = this._sizeCanvas("subject_chart");
            if (ctx) {
                this.charts.subject = new Chart(ctx, {
                    type: "doughnut",
                    data: data.subject_chart,
                    options: {
                        responsive: true, maintainAspectRatio: false,
                        plugins: { legend: { position: "bottom", labels: { font: { size: 9 }, boxWidth: 10, padding: 6 } } }
                    }
                });
            }
        }

        if (data.student_chart) {
            const ctx = this._sizeCanvas("student_chart");
            if (ctx) {
                const chartType = data.student_chart.chart_type || "result";
                const isResult  = chartType === "result";
                const isPercent = chartType === "percent";
                const xMax      = isResult ? 10 : (isPercent ? 100 : undefined);

                // Shorten labels: "Arjun Prajapati (Sem 2)" → "Arjun P.\n(Sem 2)"
                const shortLabels = (data.student_chart.labels || []).map(l => {
                    const nameMatch = l.match(/^(\w+)\s+(\w)/);
                    const semMatch  = l.match(/\(Sem\s*\d+\)/);
                    const shortName = nameMatch ? `${nameMatch[1]} ${nameMatch[2]}.` : l.slice(0, 10);
                    return semMatch ? [shortName, semMatch[0]] : [shortName];
                });

                if (isResult && data.student_chart.datasets.length >= 2) {
                    // ── GROUPED VERTICAL BAR — 2 bars per student ─────────────
                    this.charts.student = new Chart(ctx, {
                        type: "bar",
                        data: {
                            labels: shortLabels,
                            datasets: [
                                {
                                    label: "SGPA",
                                    data: data.student_chart.datasets[0].data,
                                    backgroundColor: "#4f46e5",
                                    borderColor: "#4f46e5",
                                    borderWidth: 0,
                                    borderRadius: 4,
                                    barPercentage: 0.8,
                                    categoryPercentage: 0.75,
                                },
                                {
                                    label: "CGPA",
                                    data: data.student_chart.datasets[1].data,
                                    backgroundColor: "#10b981",
                                    borderColor: "#10b981",
                                    borderWidth: 0,
                                    borderRadius: 4,
                                    barPercentage: 0.8,
                                    categoryPercentage: 0.75,
                                }
                            ]
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            layout: {
                                padding: { bottom: 10, left: 4, right: 4 }
                            },
                            plugins: {
                                legend: {
                                    display: true,
                                    position: "top",
                                    align: "end",
                                    labels: {
                                        font: { size: 11, weight: "bold" },
                                        boxWidth: 14,
                                        padding: 10,
                                        color: "#374151",
                                        usePointStyle: true,
                                        pointStyle: "rect",
                                    }
                                },
                                tooltip: {
                                    callbacks: {
                                        title: (items) => {
                                            // Join multiline label back into one string for tooltip title
                                            const lbl = items[0].label;
                                            return Array.isArray(lbl) ? lbl.join(' ') : lbl;
                                        },
                                        label: (ctx) =>
                                            ` ${ctx.dataset.label}: ${ctx.parsed.y.toFixed(2)} / 10`
                                    }
                                }
                            },
                            scales: {
                                x: {
                                    grid: { display: false },
                                    ticks: {
                                        font: { size: 10 },
                                        color: "#374151",
                                        maxRotation: 0,    // keep labels horizontal
                                        minRotation: 0,
                                        autoSkip: false,   // never skip — show ALL labels
                                    }
                                },
                                y: {
                                    beginAtZero: true,
                                    max: 10,
                                    ticks: {
                                        stepSize: 2,
                                        font: { size: 9 },
                                        color: "#6b7280",
                                    },
                                    grid: { color: "rgba(0,0,0,0.06)" },
                                    title: {
                                        display: true,
                                        text: "GPA (out of 10)",
                                        font: { size: 9 },
                                        color: "#6b7280",
                                    }
                                }
                            }
                        }
                    });
                } else {
                    // ── GROUPED BAR fallback for percentage data ───────────────
                    this.charts.student = new Chart(ctx, {
                        type: "bar",
                        data: {
                            labels: shortLabels,
                            datasets: data.student_chart.datasets.map((ds, idx) => ({
                                ...ds,
                                backgroundColor: idx === 0 ? "#4f46e5" : "#10b981",
                                borderRadius: 4,
                                barPercentage: 0.8,
                                categoryPercentage: 0.75,
                            }))
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            layout: { padding: { bottom: 10 } },
                            plugins: {
                                legend: {
                                    display: true,
                                    position: "top",
                                    align: "end",
                                    labels: { font: { size: 10 }, boxWidth: 12, padding: 8 }
                                },
                                tooltip: {
                                    callbacks: {
                                        title: (items) => {
                                            const lbl = items[0].label;
                                            return Array.isArray(lbl) ? lbl.join(' ') : lbl;
                                        },
                                        label: (ctx) =>
                                            ` ${ctx.dataset.label}: ${ctx.parsed.y.toFixed(1)}${isPercent ? '%' : ' / 10'}`
                                    }
                                }
                            },
                            scales: {
                                x: {
                                    grid: { display: false },
                                    ticks: { font: { size: 10 }, maxRotation: 0, minRotation: 0, autoSkip: false }
                                },
                                y: {
                                    beginAtZero: true,
                                    max: xMax,
                                    ticks: { font: { size: 9 } },
                                    grid: { color: "rgba(0,0,0,0.06)" }
                                }
                            }
                        }
                    });
                }
            }
        }

        if (data.heatmap) {
            const ctx = this._sizeCanvas("heatmap_chart");
            if (ctx) {
                this.charts.heatmap = new Chart(ctx, {
                    type: "bar",
                    data: data.heatmap,
                    options: { ...defaults, scales: { y: { beginAtZero: true } } }
                });
            }
        }
    }
}

StudentDashboard.template = "student_dashboard_template";
registry.category("actions").add("student_dashboard", StudentDashboard);