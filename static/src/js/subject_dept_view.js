/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, useState, onWillStart, xml } from "@odoo/owl";

// ─── Subject Card ────────────────────────────────────────────────────────────
class SubjectCard extends Component {
    static template = xml`
        <div class="sms-subject-card" t-att-data-type="props.subject.subject_type" t-on-click="() => props.onSelect(props.subject)">
            <div class="sms-subject-card__strip"/>
            <div class="sms-subject-card__body">
                <div class="sms-subject-card__header">
                    <span class="sms-subject-card__name" t-esc="props.subject.name"/>
                    <span t-attf-class="sms-subject-card__status sms-subject-card__status--#{props.subject.status}">
                        <t t-if="props.subject.status === 'active'">● Active</t>
                        <t t-else="">● Inactive</t>
                    </span>
                </div>
                <div class="sms-subject-card__code" t-esc="props.subject.code"/>
                <div class="sms-subject-card__pills">
                    <span class="sms-pill sms-pill--sem" t-esc="props.subject.semester"/>
                    <span t-attf-class="sms-pill sms-pill--#{props.subject.subject_type}" t-esc="props.subject.subject_type_label"/>
                </div>
                <div class="sms-subject-card__footer">
                    <span class="sms-subject-card__credits">
                        ★ <strong t-esc="props.subject.credits"/> Credits
                    </span>
                    <span class="sms-subject-card__year" t-esc="props.subject.academic_year"/>
                </div>
            </div>
        </div>`;
    static props = ["subject", "onSelect"];
}

// ─── Department Card ─────────────────────────────────────────────────────────
class DepartmentCard extends Component {
    static template = xml`
        <div class="sms-dept-card" t-att-data-index="props.index" t-on-click="() => props.onSelect(props.dept)">
            <div class="sms-dept-card__icon">
                <t t-esc="props.dept.icon"/>
            </div>
            <div class="sms-dept-card__info">
                <div class="sms-dept-card__name" t-esc="props.dept.name"/>
                <div class="sms-dept-card__meta">
                    <span class="sms-dept-card__count"><t t-esc="props.dept.total"/> subjects</span>
                    <span class="sms-dept-card__active">
                        <t t-esc="props.dept.active"/> active
                    </span>
                </div>
            </div>
            <div class="sms-dept-card__type-pills">
                <t t-foreach="props.dept.typeCounts" t-as="tc" t-key="tc.type">
                    <span t-attf-class="sms-mini-pill sms-mini-pill--#{tc.type}">
                        <t t-esc="tc.count"/>
                        <t t-esc="' ' + tc.type"/>
                    </span>
                </t>
            </div>
            <div class="sms-dept-card__arrow">→</div>
        </div>`;
    static props = ["dept", "index", "onSelect"];
}

// ─── Main Client Action ───────────────────────────────────────────────────────
class SubjectDeptView extends Component {
    static template = xml`
        <div class="sms-root">
            <!-- ── CSS injected inline ── -->
            <style t-raw="this.css"/>

            <!-- ── DEPARTMENT GRID ── -->
            <t t-if="!state.selectedDept">
                <div class="sms-header">
                    <div class="sms-header__title">
                        <span class="sms-header__icon">📚</span>
                        Subjects by Department
                    </div>
                    <div class="sms-header__sub">Select a department to browse its subjects</div>
                </div>
                <div class="sms-dept-grid">
                    <t t-if="state.loading">
                        <div class="sms-loading">Loading departments…</div>
                    </t>
                    <t t-else="">
                        <t t-foreach="state.departments" t-as="dept" t-key="dept.id">
                            <DepartmentCard dept="dept" index="dept_index" onSelect.bind="selectDept"/>
                        </t>
                    </t>
                </div>
            </t>

            <!-- ── SUBJECT DETAIL VIEW ── -->
            <t t-if="state.selectedDept">
                <div class="sms-detail-header">
                    <button class="sms-back-btn" t-on-click="back">← Back</button>
                    <button class="sms-add-btn" t-on-click="addSubject">+ Add Subject</button>
                    <div class="sms-detail-title">
                        <span class="sms-detail-icon" t-esc="state.selectedDept.icon"/>
                        <div>
                            <div class="sms-detail-name" t-esc="state.selectedDept.name"/>
                            <div class="sms-detail-meta">
                                <t t-esc="state.selectedDept.total"/> subjects total ·
                                <t t-esc="state.selectedDept.active"/> active
                            </div>
                        </div>
                    </div>
                    <!-- Filter bar -->
                    <div class="sms-filter-bar">
                        <button t-attf-class="sms-filter-btn #{state.filterType === '' ? 'active' : ''}"
                                t-on-click="() => this.setFilter('')">All</button>
                        <button t-attf-class="sms-filter-btn #{state.filterType === 'theory' ? 'active' : ''}"
                                t-on-click="() => this.setFilter('theory')">Theory</button>
                        <button t-attf-class="sms-filter-btn #{state.filterType === 'practical' ? 'active' : ''}"
                                t-on-click="() => this.setFilter('practical')">Practical</button>
                        <button t-attf-class="sms-filter-btn #{state.filterType === 'lab' ? 'active' : ''}"
                                t-on-click="() => this.setFilter('lab')">Lab</button>
                        <button t-attf-class="sms-filter-btn #{state.filterType === 'elective' ? 'active' : ''}"
                                t-on-click="() => this.setFilter('elective')">Elective</button>
                    </div>
                </div>
                <div class="sms-subject-grid">
                    <t t-if="state.subjectsLoading">
                        <div class="sms-loading">Loading subjects…</div>
                    </t>
                    <t t-else="">
                        <t t-foreach="filteredSubjects" t-as="subj" t-key="subj.id">
                            <SubjectCard subject="subj" onSelect.bind="selectSubject"/>
                        </t>
                        <t t-if="filteredSubjects.length === 0">
                            <div class="sms-empty">No subjects found for this filter.</div>
                        </t>
                    </t>
                </div>
            </t>
        </div>`;

    static components = { DepartmentCard, SubjectCard };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            departments: [],
            selectedDept: null,
            subjects: [],
            subjectsLoading: false,
            filterType: "",
        });
        onWillStart(() => this.loadDepartments());
    }

    get filteredSubjects() {
        if (!this.state.filterType) return this.state.subjects;
        return this.state.subjects.filter(s => s.subject_type === this.state.filterType);
    }

    setFilter(type) {
        this.state.filterType = type;
    }

    async loadDepartments() {
        const typeLabels = { theory: "Theory", practical: "Practical", lab: "Lab", elective: "Elective" };
        const icons = ["🖥️", "⚙️", "🔧", "🏗️", "⚡", "🧪", "📐", "🔬", "💡", "🎓"];

        // Get all subjects with department info
        const subjects = await this.orm.searchRead(
            "student.subject",
            [],
            ["name", "code", "department_id", "semester", "subject_type", "credits", "academic_year", "status"],
            { limit: 500 }
        );

        // Group by department
        const deptMap = {};
        for (const s of subjects) {
            if (!s.department_id) continue;
            const [dId, dName] = s.department_id;
            if (!deptMap[dId]) {
                deptMap[dId] = { id: dId, name: dName, subjects: [], active: 0, typeCounts: {} };
            }
            deptMap[dId].subjects.push(s);
            if (s.status === "active") deptMap[dId].active++;
            deptMap[dId].typeCounts[s.subject_type] = (deptMap[dId].typeCounts[s.subject_type] || 0) + 1;
        }

        let idx = 0;
        this.state.departments = Object.values(deptMap).map(d => ({
            ...d,
            total: d.subjects.length,
            icon: icons[idx++ % icons.length],
            typeCounts: Object.entries(d.typeCounts)
                .map(([type, count]) => ({ type, count, label: typeLabels[type] || type }))
                .sort((a, b) => b.count - a.count),
        }));
        this.state.loading = false;
    }

    selectDept(dept) {
        this.state.filterType = "";
        this.state.selectedDept = dept;
        this.state.subjects = dept.subjects.map(s => ({
            ...s,
            subject_type_label: { theory: "Theory", practical: "Practical", lab: "Lab", elective: "Elective" }[s.subject_type] || s.subject_type,
        }));
    }

    selectSubject(subject) {
        // Remove existing modal if any
        const existing = document.getElementById('sms-subject-modal');
        if (existing) existing.remove();

        const modal = document.createElement('div');
        modal.id = 'sms-subject-modal';
        modal.style.cssText = `
            position:fixed;top:0;left:0;width:100%;height:100%;
            background:rgba(0,0,0,0.5);z-index:9999;
            display:flex;align-items:center;justify-content:center;
        `;
        modal.innerHTML = `
            <div style="background:#fff;border-radius:16px;padding:32px;min-width:360px;max-width:480px;box-shadow:0 20px 60px rgba(0,0,0,0.3);position:relative;">
                <button id="sms-modal-close" style="position:absolute;top:14px;right:16px;background:none;border:none;font-size:22px;cursor:pointer;color:#64748b;">✕</button>
                <div style="font-size:20px;font-weight:700;color:#1e293b;margin-bottom:6px;">${subject.name}</div>
                <div style="font-family:monospace;background:#f1f5f9;border:1px solid #e2e8f0;border-radius:6px;padding:3px 10px;font-size:12px;font-weight:700;color:#475569;display:inline-block;margin-bottom:16px;">${subject.code}</div>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
                    <div style="background:#f8fafc;border-radius:10px;padding:12px;">
                        <div style="font-size:11px;color:#94a3b8;font-weight:600;margin-bottom:4px;">SEMESTER</div>
                        <div style="font-size:15px;font-weight:700;color:#1e293b;">${subject.semester}</div>
                    </div>
                    <div style="background:#f8fafc;border-radius:10px;padding:12px;">
                        <div style="font-size:11px;color:#94a3b8;font-weight:600;margin-bottom:4px;">CREDITS</div>
                        <div style="font-size:15px;font-weight:700;color:#1e293b;">★ ${subject.credits}</div>
                    </div>
                    <div style="background:#f8fafc;border-radius:10px;padding:12px;">
                        <div style="font-size:11px;color:#94a3b8;font-weight:600;margin-bottom:4px;">TYPE</div>
                        <div style="font-size:15px;font-weight:700;color:#6366f1;">${subject.subject_type_label}</div>
                    </div>
                    <div style="background:#f8fafc;border-radius:10px;padding:12px;">
                        <div style="font-size:11px;color:#94a3b8;font-weight:600;margin-bottom:4px;">STATUS</div>
                        <div style="font-size:15px;font-weight:700;color:${subject.status === 'active' ? '#16a34a' : '#dc2626'};">${subject.status === 'active' ? '● Active' : '● Inactive'}</div>
                    </div>
                    <div style="background:#f8fafc;border-radius:10px;padding:12px;grid-column:1/-1;">
                        <div style="font-size:11px;color:#94a3b8;font-weight:600;margin-bottom:4px;">ACADEMIC YEAR</div>
                        <div style="font-size:15px;font-weight:700;color:#1e293b;">${subject.academic_year}</div>
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        document.getElementById('sms-modal-close').onclick = () => modal.remove();
        modal.onclick = (e) => { if (e.target === modal) modal.remove(); };
    }

    addSubject() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            name: 'Add Subject',
            res_model: 'student.subject',
            view_mode: 'form',
            views: [[false, 'form']],
            target: 'new',
            context: {
                default_department_id: this.state.selectedDept.id,
            },
        });
    }

    back() {
        this.state.selectedDept = null;
        this.state.filterType = "";
    }
    get css() {
        return `
.sms-root {
    font-family: 'Segoe UI', system-ui, sans-serif;
    background: #f8fafc;
    padding: 24px 28px;
    box-sizing: border-box;
    max-height: calc(100vh - 60px);
    overflow-y: auto;
}
/* ── Header ── */
.sms-header { margin-bottom: 28px; }
.sms-header__title {
    font-size: 22px; font-weight: 700; color: #1e293b;
    display: flex; align-items: center; gap: 10px;
}
.sms-header__icon { font-size: 26px; }
.sms-header__sub { font-size: 13px; color: #64748b; margin-top: 4px; }

/* ── Department Grid ── */
.sms-dept-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 16px;
}
.sms-dept-card {
    background: #fff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 20px 22px;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 16px;
    transition: all 0.18s ease;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    position: relative;
    overflow: hidden;
}
.sms-dept-card::before {
    content: '';
    position: absolute;
    left: 0; top: 0; bottom: 0;
    width: 4px;
    background: linear-gradient(180deg, #6366f1, #8b5cf6);
    border-radius: 14px 0 0 14px;
}
.sms-dept-card:nth-child(2)::before { background: linear-gradient(180deg,#10b981,#34d399); }
.sms-dept-card:nth-child(3)::before { background: linear-gradient(180deg,#f97316,#fb923c); }
.sms-dept-card:nth-child(4)::before { background: linear-gradient(180deg,#ef4444,#f87171); }
.sms-dept-card:nth-child(5)::before { background: linear-gradient(180deg,#0ea5e9,#38bdf8); }
.sms-dept-card:nth-child(6)::before { background: linear-gradient(180deg,#d946ef,#e879f9); }
.sms-dept-card:hover {
    border-color: #6366f1;
    box-shadow: 0 6px 20px rgba(99,102,241,0.13);
    transform: translateY(-2px);
}
.sms-dept-card__icon {
    font-size: 32px;
    width: 54px; height: 54px;
    background: #f1f5f9;
    border-radius: 12px;
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
}
.sms-dept-card__info { flex: 1; min-width: 0; }
.sms-dept-card__name {
    font-size: 15px; font-weight: 700; color: #1e293b;
    margin-bottom: 4px; line-height: 1.3;
}
.sms-dept-card__meta { font-size: 12px; color: #64748b; }
.sms-dept-card__count { margin-right: 8px; }
.sms-dept-card__active { color: #10b981; font-weight: 600; }
.sms-dept-card__type-pills {
    display: flex; flex-direction: column; gap: 4px; align-items: flex-end;
}
.sms-dept-card__arrow {
    font-size: 18px; color: #94a3b8;
    margin-left: 4px; flex-shrink: 0;
    transition: transform 0.18s;
}
.sms-dept-card:hover .sms-dept-card__arrow { transform: translateX(4px); color: #6366f1; }

/* ── Mini pills on dept card ── */
.sms-mini-pill {
    font-size: 10px; font-weight: 600;
    border-radius: 20px; padding: 1px 7px;
    white-space: nowrap;
}
.sms-mini-pill--theory    { background:#ede9fe; color:#7c3aed; }
.sms-mini-pill--practical { background:#d1fae5; color:#059669; }
.sms-mini-pill--lab       { background:#ffedd5; color:#ea580c; }
.sms-mini-pill--elective  { background:#fee2e2; color:#dc2626; }

/* ── Detail Header ── */
.sms-detail-header {
    display: flex; align-items: center; gap: 16px;
    flex-wrap: wrap; margin-bottom: 24px;
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 14px; padding: 16px 20px;
}
.sms-back-btn {
    background: #f1f5f9; border: 1px solid #e2e8f0;
    border-radius: 8px; padding: 8px 16px;
    font-size: 13px; font-weight: 600; color: #475569;
    cursor: pointer; transition: all 0.15s; flex-shrink: 0;
}
.sms-back-btn:hover { background: #6366f1; color: #fff; border-color: #6366f1; }
.sms-add-btn {
    background: #6366f1; border: 1px solid #6366f1;
    border-radius: 8px; padding: 8px 16px;
    font-size: 13px; font-weight: 600; color: #fff;
    cursor: pointer; transition: all 0.15s; flex-shrink: 0;
}
.sms-add-btn:hover { background: #4f46e5; border-color: #4f46e5; }
.sms-detail-title { display: flex; align-items: center; gap: 12px; flex: 1; }
.sms-detail-icon { font-size: 28px; }
.sms-detail-name { font-size: 18px; font-weight: 700; color: #1e293b; }
.sms-detail-meta { font-size: 12px; color: #64748b; margin-top: 2px; }

/* ── Filter Bar ── */
.sms-filter-bar { display: flex; gap: 6px; flex-wrap: wrap; }
.sms-filter-btn {
    background: #f1f5f9; border: 1px solid #e2e8f0;
    border-radius: 20px; padding: 5px 14px;
    font-size: 12px; font-weight: 600; color: #64748b;
    cursor: pointer; transition: all 0.15s;
}
.sms-filter-btn:hover, .sms-filter-btn.active {
    background: #6366f1; color: #fff; border-color: #6366f1;
}

/* ── Subject Grid ── */
.sms-subject-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
    gap: 14px;
}
.sms-subject-card {
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 12px; overflow: hidden;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06);
    transition: all 0.16s ease;
}
.sms-subject-card:hover {
    box-shadow: 0 6px 18px rgba(0,0,0,0.1);
    transform: translateY(-2px);
}
.sms-subject-card__strip { height: 5px; }
.sms-subject-card[data-type="theory"]    .sms-subject-card__strip { background: linear-gradient(90deg,#6366f1,#8b5cf6); }
.sms-subject-card[data-type="practical"] .sms-subject-card__strip { background: linear-gradient(90deg,#10b981,#34d399); }
.sms-subject-card[data-type="lab"]       .sms-subject-card__strip { background: linear-gradient(90deg,#f97316,#fb923c); }
.sms-subject-card[data-type="elective"]  .sms-subject-card__strip { background: linear-gradient(90deg,#ef4444,#f87171); }
.sms-subject-card__body { padding: 12px 14px 11px; }
.sms-subject-card__header {
    display: flex; justify-content: space-between;
    align-items: flex-start; margin-bottom: 6px; gap: 6px;
}
.sms-subject-card__name {
    font-size: 13px; font-weight: 700; color: #1e293b;
    line-height: 1.3; flex: 1;
}
.sms-subject-card__status {
    font-size: 10px; border-radius: 20px; padding: 2px 8px;
    font-weight: 600; white-space: nowrap; flex-shrink: 0;
}
.sms-subject-card__status--active   { background:#dcfce7; color:#16a34a; }
.sms-subject-card__status--inactive { background:#fee2e2; color:#dc2626; }
.sms-subject-card__code {
    font-family: monospace; background: #f1f5f9;
    border: 1px solid #e2e8f0; border-radius: 5px;
    padding: 2px 7px; font-size: 11px; font-weight: 700;
    color: #475569; display: inline-block; margin-bottom: 8px;
}
.sms-subject-card__pills { display: flex; gap: 5px; flex-wrap: wrap; margin-bottom: 10px; }
.sms-pill {
    font-size: 10px; border-radius: 20px;
    padding: 2px 9px; font-weight: 500;
}
.sms-pill--sem      { background:#eff6ff; color:#2563eb; }
.sms-pill--theory    { background:#ede9fe; color:#7c3aed; }
.sms-pill--practical { background:#d1fae5; color:#059669; }
.sms-pill--lab       { background:#ffedd5; color:#ea580c; }
.sms-pill--elective  { background:#fee2e2; color:#dc2626; }
.sms-subject-card__footer {
    display: flex; justify-content: space-between; align-items: center;
    border-top: 1px solid #f1f5f9; padding-top: 8px;
    font-size: 11px;
}
.sms-subject-card__credits { color: #475569; font-weight: 600; }
.sms-subject-card__year { color: #94a3b8; }

/* ── Misc ── */
.sms-loading, .sms-empty {
    grid-column: 1/-1; text-align: center;
    padding: 48px; color: #94a3b8; font-size: 15px;
}
        `;
    }
}

registry.category("actions").add("subject_dept_view", SubjectDeptView);