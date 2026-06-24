/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, useState, onWillStart, xml } from "@odoo/owl";

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
const TIME_SLOTS = ['9:00','10:00','11:00','12:00','13:00','14:00','15:00','16:00'];

const DAY_COLORS = {
    Monday:    { bg: '#dbeafe', text: '#1e40af', strip: '#3b82f6' },
    Tuesday:   { bg: '#d1fae5', text: '#065f46', strip: '#10b981' },
    Wednesday: { bg: '#fef3c7', text: '#92400e', strip: '#f59e0b' },
    Thursday:  { bg: '#fce7f3', text: '#9d174d', strip: '#ec4899' },
    Friday:    { bg: '#ede9fe', text: '#5b21b6', strip: '#8b5cf6' },
};

const TYPE_COLORS = {
    lecture:    { bg: '#ede9fe', text: '#5b21b6' },
    practical:  { bg: '#d1fae5', text: '#065f46' },
    tutorial:   { bg: '#dbeafe', text: '#1e40af' },
    lab:        { bg: '#ffedd5', text: '#9a3412' },
};

function fmtTime(val) {
    const h = Math.floor(val);
    const m = Math.round((val - h) * 60);
    return `${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}`;
}

class TimetableCalendarView extends Component {
    static template = xml`
        <div class="ttcv-root">
            <style t-raw="this.css"/>

            <!-- HEADER -->
            <div class="ttcv-header">
                <div class="ttcv-header-left">
                    <div class="ttcv-header-icon">
                        <svg viewBox="0 0 24 24" fill="none" stroke="#6366f1" stroke-width="2">
                            <rect x="3" y="4" width="18" height="18" rx="2"/>
                            <line x1="16" y1="2" x2="16" y2="6"/>
                            <line x1="8" y1="2" x2="8" y2="6"/>
                            <line x1="3" y1="10" x2="21" y2="10"/>
                        </svg>
                    </div>
                    <div>
                        <div class="ttcv-title">Timetable</div>
                        <div class="ttcv-sub"><t t-esc="state.total"/> entries · AY 2024-25</div>
                    </div>
                </div>
                <div class="ttcv-header-right">
                    <button class="ttcv-btn-new" t-on-click="openNew">+ New Entry</button>
                </div>
            </div>

            <!-- STATS -->
            <div class="ttcv-stats">
                <div class="ttcv-stat">
                    <div class="ttcv-stat-val"><t t-esc="state.total"/></div>
                    <div class="ttcv-stat-lbl">Total Slots</div>
                </div>
                <div class="ttcv-stat">
                    <div class="ttcv-stat-val"><t t-esc="state.classCount"/></div>
                    <div class="ttcv-stat-lbl">Classes</div>
                </div>
                <div class="ttcv-stat">
                    <div class="ttcv-stat-val"><t t-esc="state.facultyCount"/></div>
                    <div class="ttcv-stat-lbl">Faculty</div>
                </div>
                <div class="ttcv-stat">
                    <div class="ttcv-stat-val">5</div>
                    <div class="ttcv-stat-lbl">Days/Week</div>
                </div>
            </div>

            <!-- CONTROLS -->
            <div class="ttcv-controls">
                <input class="ttcv-search" placeholder="Search subject or faculty..."
                       t-on-input="onSearch"/>
                <div class="ttcv-class-filter">
                    <span class="ttcv-filter-lbl">Class:</span>
                    <select class="ttcv-select" t-on-change="onClassChange">
                        <option value="">All Classes</option>
                        <t t-foreach="state.classes" t-as="cls" t-key="cls.id">
                            <option t-att-value="cls.id" t-esc="cls.name"/>
                        </t>
                    </select>
                </div>
                <div class="ttcv-dept-filter">
                    <span class="ttcv-filter-lbl">Dept:</span>
                    <select class="ttcv-select" t-on-change="onDeptChange">
                        <option value="">All Departments</option>
                        <t t-foreach="state.departments" t-as="dept" t-key="dept.id">
                            <option t-att-value="dept.id" t-esc="dept.name"/>
                        </t>
                    </select>
                </div>
            </div>

            <!-- LOADING -->
            <t t-if="state.loading">
                <div class="ttcv-loading">Loading timetable…</div>
            </t>

            <!-- CALENDAR GRID (per class) -->
            <t t-if="!state.loading">
                <t t-if="filteredGroups.length === 0">
                    <div class="ttcv-empty">No timetable entries found.</div>
                </t>
                <t t-foreach="filteredGroups" t-as="grp" t-key="grp.classId">
                    <div class="ttcv-class-block">
                        <!-- Class Header -->
                        <div class="ttcv-class-header">
                            <div class="ttcv-class-badge"><t t-esc="grp.className"/></div>
                            <div class="ttcv-class-meta">
                                <span t-esc="grp.dept"/>
                                <span class="ttcv-dot">·</span>
                                <span>Sem <t t-esc="grp.semester"/></span>
                                <span class="ttcv-dot">·</span>
                                <span><t t-esc="grp.slots"/> slots/week</span>
                            </div>
                        </div>

                        <!-- Weekly Grid -->
                        <div class="ttcv-grid-wrap">
                            <table class="ttcv-cal-table">
                                <thead>
                                    <tr>
                                        <th class="ttcv-time-col">Time</th>
                                        <t t-foreach="days" t-as="day" t-key="day">
                                            <th t-attf-class="ttcv-day-th ttcv-day-th--#{day}">
                                                <t t-esc="day"/>
                                            </th>
                                        </t>
                                    </tr>
                                </thead>
                                <tbody>
                                    <t t-foreach="timeSlots" t-as="slot" t-key="slot">
                                        <tr>
                                            <td class="ttcv-time-cell"><t t-esc="slot"/></td>
                                            <t t-foreach="days" t-as="day" t-key="day">
                                                <td class="ttcv-cell">
                                                    <t t-foreach="getSlots(grp, day, slot)" t-as="entry" t-key="entry.id">
                                                        <div class="ttcv-entry"
                                                             t-attf-style="background:#{getTypeColor(entry.lecture_type).bg};border-left:3px solid #{getDayColor(entry.day).strip};"
                                                             t-on-click="() => this.openEntry(entry.id)">
                                                            <div class="ttcv-entry-subj"
                                                                 t-attf-style="color:#{getTypeColor(entry.lecture_type).text};"
                                                                 t-esc="entry.subject"/>
                                                            <div class="ttcv-entry-meta">
                                                                <span class="ttcv-entry-time">
                                                                    <t t-esc="fmtTime(entry.start_time)"/>–<t t-esc="fmtTime(entry.end_time)"/>
                                                                </span>
                                                            </div>
                                                            <div class="ttcv-entry-fac" t-esc="entry.faculty"/>
                                                            <t t-if="entry.room">
                                                                <div class="ttcv-entry-room">&#128205; <t t-esc="entry.room"/></div>
                                                            </t>
                                                            <t t-if="entry.lecture_type and entry.lecture_type !== 'lecture'">
                                                                <span class="ttcv-type-pill"
                                                                      t-attf-style="background:#{getTypeColor(entry.lecture_type).bg};color:#{getTypeColor(entry.lecture_type).text};">
                                                                    <t t-esc="entry.lecture_type"/>
                                                                </span>
                                                            </t>
                                                        </div>
                                                    </t>
                                                </td>
                                            </t>
                                        </tr>
                                    </t>
                                </tbody>
                            </table>
                        </div>
                    </div>
                </t>
            </t>
        </div>`;

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.days = DAYS;
        this.timeSlots = TIME_SLOTS;
        this.state = useState({
            loading: true,
            records: [],
            classes: [],
            departments: [],
            total: 0,
            classCount: 0,
            facultyCount: 0,
            selectedClass: '',
            selectedDept: '',
            searchQ: '',
        });
        onWillStart(() => this.load());
    }

    async load() {
        const records = await this.orm.searchRead(
            'school.timetable', [],
            ['class_id', 'faculty_id', 'subject_id', 'day',
             'start_time', 'end_time', 'lecture_type', 'room',
             'department_id', 'semester'],
            { limit: 2000, order: 'class_id,day,start_time' }
        );

        const classMap = {};
        const deptMap = {};
        const facultySet = new Set();

        for (const r of records) {
            if (r.class_id) classMap[r.class_id[0]] = r.class_id[1];
            if (r.department_id) deptMap[r.department_id[0]] = r.department_id[1];
            if (r.faculty_id) facultySet.add(r.faculty_id[0]);
        }

        this.state.records = records.map(r => ({
            id: r.id,
            classId: r.class_id ? r.class_id[0] : null,
            className: r.class_id ? r.class_id[1] : '',
            faculty: r.faculty_id ? r.faculty_id[1] : '',
            subject: r.subject_id ? r.subject_id[1] : '',
            day: r.day,
            start_time: r.start_time,
            end_time: r.end_time,
            lecture_type: r.lecture_type || 'lecture',
            room: r.room || '',
            deptId: r.department_id ? r.department_id[0] : null,
            deptName: r.department_id ? r.department_id[1] : '',
            semester: r.semester || '',
        }));

        this.state.classes = Object.entries(classMap)
            .map(([id, name]) => ({ id: parseInt(id), name }))
            .sort((a, b) => a.name.localeCompare(b.name));

        this.state.departments = Object.entries(deptMap)
            .map(([id, name]) => ({ id: parseInt(id), name }))
            .sort((a, b) => a.name.localeCompare(b.name));

        this.state.total = records.length;
        this.state.classCount = Object.keys(classMap).length;
        this.state.facultyCount = facultySet.size;
        this.state.loading = false;
    }

    get filteredGroups() {
        let recs = this.state.records;
        const q = this.state.searchQ.toLowerCase();
        if (q) recs = recs.filter(r =>
            r.subject.toLowerCase().includes(q) ||
            r.faculty.toLowerCase().includes(q) ||
            r.className.toLowerCase().includes(q)
        );
        if (this.state.selectedClass)
            recs = recs.filter(r => r.classId === parseInt(this.state.selectedClass));
        if (this.state.selectedDept)
            recs = recs.filter(r => r.deptId === parseInt(this.state.selectedDept));

        const groups = {};
        for (const r of recs) {
            if (!r.classId) continue;
            if (!groups[r.classId]) {
                groups[r.classId] = {
                    classId: r.classId,
                    className: r.className,
                    dept: r.deptName,
                    semester: r.semester,
                    slots: 0,
                    records: [],
                };
            }
            groups[r.classId].records.push(r);
            groups[r.classId].slots++;
        }
        return Object.values(groups).sort((a, b) => a.className.localeCompare(b.className));
    }

    getSlots(grp, day, timeSlot) {
        const h = parseInt(timeSlot.split(':')[0]);
        return grp.records.filter(r => r.day === day && Math.floor(r.start_time) === h);
    }

    getDayColor(day) { return DAY_COLORS[day] || { bg: '#f1f5f9', text: '#475569', strip: '#94a3b8' }; }
    getTypeColor(type) { return TYPE_COLORS[type] || TYPE_COLORS.lecture; }
    fmtTime(val) { return fmtTime(val); }

    onSearch(ev) { this.state.searchQ = ev.target.value; }
    onClassChange(ev) { this.state.selectedClass = ev.target.value; }
    onDeptChange(ev) { this.state.selectedDept = ev.target.value; }

    openEntry(id) {
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            res_model: 'school.timetable',
            res_id: id,
            views: [[false, 'form']],
            target: 'current',
        });
    }

    openNew() {
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            res_model: 'school.timetable',
            views: [[false, 'form']],
            target: 'current',
        });
    }

    get css() {
        return `
.ttcv-root {
    font-family: 'Segoe UI', system-ui, sans-serif;
    padding: 20px 24px;
    background: #f8fafc;
    min-height: 100vh;
    max-height: calc(100vh - 60px);
    overflow-y: auto;
}
.ttcv-header {
    display: flex; align-items: center;
    justify-content: space-between;
    margin-bottom: 16px; flex-wrap: wrap; gap: 10px;
}
.ttcv-header-left { display: flex; align-items: center; gap: 12px; }
.ttcv-header-icon {
    width: 40px; height: 40px; background: #eef2ff;
    border-radius: 10px; display: flex;
    align-items: center; justify-content: center;
}
.ttcv-header-icon svg { width: 20px; height: 20px; }
.ttcv-title { font-size: 20px; font-weight: 700; color: #1e293b; }
.ttcv-sub { font-size: 12px; color: #64748b; margin-top: 2px; }
.ttcv-btn-new {
    background: #6366f1; color: #fff; border: none;
    border-radius: 8px; padding: 9px 18px;
    font-size: 13px; font-weight: 600; cursor: pointer;
}
.ttcv-btn-new:hover { background: #4f46e5; }
.ttcv-stats {
    display: grid; grid-template-columns: repeat(4, minmax(0,1fr));
    gap: 10px; margin-bottom: 16px;
}
.ttcv-stat {
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 10px; padding: 12px 16px;
}
.ttcv-stat-val { font-size: 22px; font-weight: 700; color: #6366f1; }
.ttcv-stat-lbl {
    font-size: 11px; color: #64748b;
    text-transform: uppercase; letter-spacing: .4px; margin-top: 2px;
}
.ttcv-controls {
    display: flex; gap: 10px; margin-bottom: 18px;
    flex-wrap: wrap; align-items: center;
}
.ttcv-search {
    flex: 1; min-width: 200px;
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 8px; padding: 8px 14px;
    font-size: 13px; color: #1e293b; outline: none;
}
.ttcv-search:focus { border-color: #6366f1; }
.ttcv-class-filter, .ttcv-dept-filter {
    display: flex; align-items: center; gap: 6px;
}
.ttcv-filter-lbl { font-size: 12px; color: #64748b; font-weight: 600; }
.ttcv-select {
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 8px; padding: 7px 12px;
    font-size: 13px; color: #1e293b; outline: none; cursor: pointer;
}
.ttcv-select:focus { border-color: #6366f1; }
.ttcv-class-block {
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 14px; margin-bottom: 20px; overflow: visible;
}
.ttcv-class-header {
    background: #1e3a5f; padding: 14px 20px;
    display: flex; align-items: center; gap: 14px; flex-wrap: wrap;
}
.ttcv-class-badge {
    background: #6366f1; color: #fff;
    border-radius: 8px; padding: 4px 14px;
    font-size: 15px; font-weight: 700; letter-spacing: .5px;
}
.ttcv-class-meta { color: #94a3b8; font-size: 13px; }
.ttcv-dot { margin: 0 6px; }
.ttcv-grid-wrap { overflow-x: auto; }
.ttcv-cal-table {
    width: 100%; border-collapse: collapse;
    min-width: 700px; font-size: 12px;
}
.ttcv-cal-table thead th {
    padding: 10px 10px; text-align: center;
    font-size: 11px; font-weight: 700;
    letter-spacing: .5px; text-transform: uppercase;
    border-bottom: 2px solid #e2e8f0;
}
.ttcv-time-col { width: 70px; background: #f8fafc; color: #64748b; }
.ttcv-day-th--Monday    { background: #dbeafe; color: #1e40af; }
.ttcv-day-th--Tuesday   { background: #d1fae5; color: #065f46; }
.ttcv-day-th--Wednesday { background: #fef3c7; color: #92400e; }
.ttcv-day-th--Thursday  { background: #fce7f3; color: #9d174d; }
.ttcv-day-th--Friday    { background: #ede9fe; color: #5b21b6; }
.ttcv-time-cell {
    background: #f8fafc; color: #64748b;
    font-size: 11px; font-weight: 600;
    text-align: center; padding: 6px 4px;
    border-right: 1px solid #e2e8f0;
    border-bottom: 1px solid #f1f5f9;
    white-space: nowrap;
}
.ttcv-cell {
    border: 0.5px solid #f1f5f9;
    padding: 4px; vertical-align: top;
    min-width: 120px; min-height: 48px;
}
.ttcv-entry {
    border-radius: 6px; padding: 6px 8px;
    margin-bottom: 3px; cursor: pointer;
    transition: opacity .15s, transform .15s;
    border-left-width: 3px !important;
    border-left-style: solid !important;
}
.ttcv-entry:hover { opacity: .85; transform: translateY(-1px); }
.ttcv-entry-subj {
    font-size: 11px; font-weight: 700;
    line-height: 1.3; margin-bottom: 2px;
}
.ttcv-entry-meta { display: flex; align-items: center; gap: 4px; }
.ttcv-entry-time {
    font-size: 10px; font-weight: 600;
    color: #475569; background: rgba(255,255,255,.7);
    border-radius: 3px; padding: 1px 4px;
}
.ttcv-entry-fac {
    font-size: 10px; color: #64748b;
    margin-top: 2px; font-style: italic;
}
.ttcv-entry-room { font-size: 10px; color: #64748b; margin-top: 1px; }
.ttcv-type-pill {
    display: inline-block; border-radius: 10px;
    padding: 1px 6px; font-size: 9px;
    font-weight: 700; margin-top: 3px;
    text-transform: capitalize;
}
.ttcv-loading, .ttcv-empty {
    text-align: center; padding: 60px;
    color: #94a3b8; font-size: 15px;
}
        `;
    }
}

registry.category("actions").add("timetable_calendar_view", TimetableCalendarView);