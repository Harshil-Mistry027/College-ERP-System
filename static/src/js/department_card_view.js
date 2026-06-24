/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, useState, onWillStart, xml } from "@odoo/owl";

const ICONS = ["🖥️", "⚙️", "🔧", "🏗️", "⚡", "🧪"];
const COLORS = [
    "linear-gradient(180deg,#6366f1,#8b5cf6)",
    "linear-gradient(180deg,#10b981,#34d399)",
    "linear-gradient(180deg,#f97316,#fb923c)",
    "linear-gradient(180deg,#ef4444,#f87171)",
    "linear-gradient(180deg,#0ea5e9,#38bdf8)",
    "linear-gradient(180deg,#d946ef,#e879f9)",
];

// ─── Department Card ──────────────────────────────────────────────────────────
class DeptCard extends Component {
    static template = xml`
        <div class="dv-card" t-on-click="() => props.onOpen(props.dept)">
            <div class="dv-card__strip" t-attf-style="background: #{props.color}"/>
            <div class="dv-card__body">
                <div class="dv-card__top">
                    <div class="dv-card__icon"><t t-esc="props.icon"/></div>
                    <div class="dv-card__info">
                        <div class="dv-card__name" t-esc="props.dept.name"/>
                        <div class="dv-card__code" t-esc="props.dept.code"/>
                    </div>
                    <div class="dv-card__arrow">→</div>
                </div>
                <div class="dv-card__hod">
                    👤 <t t-esc="props.dept.hod"/>
                </div>
                <div class="dv-card__stats">
                    <div class="dv-stat">
                        <div class="dv-stat__val" t-esc="props.dept.faculty_count"/>
                        <div class="dv-stat__lbl">Faculty</div>
                    </div>
                    <div class="dv-stat">
                        <div class="dv-stat__val" t-esc="props.dept.student_count"/>
                        <div class="dv-stat__lbl">Students</div>
                    </div>
                    <div class="dv-stat">
                        <div class="dv-stat__val" t-esc="props.dept.subject_count"/>
                        <div class="dv-stat__lbl">Subjects</div>
                    </div>
                    <div class="dv-stat">
                        <div class="dv-stat__val" t-esc="props.dept.class_count"/>
                        <div class="dv-stat__lbl">Classes</div>
                    </div>
                </div>
            </div>
        </div>`;
    static props = ["dept", "icon", "color", "onOpen"];
}

// ─── Main View ────────────────────────────────────────────────────────────────
class DepartmentCardView extends Component {
    static template = xml`
        <div class="dv-root">
            <style t-raw="this.css"/>
            <div class="dv-header">
                <div class="dv-header__left">
                    <span class="dv-header__icon">🏛️</span>
                    <div>
                        <div class="dv-header__title">Departments</div>
                        <div class="dv-header__sub">Overview of all departments</div>
                    </div>
                </div>
                <button class="dv-add-btn" t-on-click="openNew">+ New Department</button>
            </div>

            <t t-if="state.loading">
                <div class="dv-loading">Loading departments…</div>
            </t>
            <t t-else="">
                <div class="dv-grid">
                    <t t-foreach="state.departments" t-as="dept" t-key="dept.id">
                        <DeptCard
                            dept="dept"
                            icon="icons[dept_index % icons.length]"
                            color="colors[dept_index % colors.length]"
                            onOpen.bind="openDept"
                        />
                    </t>
                </div>
            </t>
        </div>`;

    static components = { DeptCard };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.icons = ICONS;
        this.colors = COLORS;
        this.state = useState({ loading: true, departments: [] });
        onWillStart(() => this.load());
    }

    async load() {
        const depts = await this.orm.searchRead(
            "school.department",
            [],
            ["name", "code", "hod_id", "faculty_count", "student_count", "subject_count", "class_count"]
        );
        this.state.departments = depts.map(d => ({
            ...d,
            hod: d.hod_id ? d.hod_id[1] : "—",
        }));
        this.state.loading = false;
    }

    openDept(dept) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "school.department",
            res_id: dept.id,
            views: [[false, "form"]],
            target: "current",
        });
    }

    openNew() {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "school.department",
            views: [[false, "form"]],
            target: "current",
        });
    }

    get css() {
        return `
.dv-root {
    font-family: 'Segoe UI', system-ui, sans-serif;
    background: #f8fafc;
    min-height: 100vh;
    padding: 24px 28px;
    box-sizing: border-box;
}
.dv-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 28px;
    flex-wrap: wrap;
    gap: 12px;
}
.dv-header__left {
    display: flex;
    align-items: center;
    gap: 12px;
}
.dv-header__icon { font-size: 28px; }
.dv-header__title {
    font-size: 22px;
    font-weight: 700;
    color: #1e293b;
}
.dv-header__sub {
    font-size: 13px;
    color: #64748b;
    margin-top: 2px;
}
.dv-add-btn {
    background: #6366f1;
    color: #fff;
    border: none;
    border-radius: 10px;
    padding: 10px 20px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.15s;
}
.dv-add-btn:hover { background: #4f46e5; }

.dv-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 18px;
}

/* ── Card ── */
.dv-card {
    background: #fff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    overflow: hidden;
    cursor: pointer;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    transition: all 0.18s ease;
}
.dv-card:hover {
    box-shadow: 0 8px 24px rgba(99,102,241,0.13);
    transform: translateY(-3px);
    border-color: #6366f1;
}
.dv-card__strip {
    height: 5px;
    width: 100%;
}
.dv-card__body {
    padding: 18px 20px 16px;
}
.dv-card__top {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 12px;
}
.dv-card__icon {
    font-size: 28px;
    width: 50px;
    height: 50px;
    background: #f1f5f9;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.dv-card__info { flex: 1; min-width: 0; }
.dv-card__name {
    font-size: 15px;
    font-weight: 700;
    color: #1e293b;
    margin-bottom: 3px;
}
.dv-card__code {
    display: inline-block;
    background: #ede9fe;
    color: #6d28d9;
    border-radius: 20px;
    padding: 1px 10px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.4px;
}
.dv-card__arrow {
    font-size: 18px;
    color: #94a3b8;
    transition: transform 0.18s, color 0.18s;
}
.dv-card:hover .dv-card__arrow {
    transform: translateX(4px);
    color: #6366f1;
}
.dv-card__hod {
    font-size: 12px;
    color: #64748b;
    font-style: italic;
    margin-bottom: 14px;
    padding-bottom: 12px;
    border-bottom: 1px solid #f1f5f9;
}
.dv-card__stats {
    display: flex;
    justify-content: space-between;
    gap: 8px;
}
.dv-stat {
    flex: 1;
    text-align: center;
    background: #f8fafc;
    border-radius: 10px;
    padding: 8px 4px;
    border: 1px solid #f1f5f9;
}
.dv-stat__val {
    font-size: 18px;
    font-weight: 700;
    color: #6366f1;
    line-height: 1;
    margin-bottom: 3px;
}
.dv-stat__lbl {
    font-size: 10px;
    color: #94a3b8;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.4px;
}

.dv-loading {
    text-align: center;
    padding: 60px;
    color: #94a3b8;
    font-size: 15px;
}
        `;
    }
}

registry.category("actions").add("department_card_view", DepartmentCardView);