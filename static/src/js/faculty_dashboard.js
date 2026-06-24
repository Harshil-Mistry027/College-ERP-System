/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onMounted } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { session } from "@web/session";

export class FacultyDashboard extends Component {

    setup() {
        this.orm   = useService("orm");
        this.state = useState({
            faculty:             null,
            today_status:        'Loading...',
            check_in:            '--:--',
            check_out:           '--:--',
            today_hours:         '0h 00m',
            working_days:        0,
            total_working_days:  0,
            attendance_pct:      0,
            month_present:       0,
            month_absent:        0,
            month_work_days:     0,
            month_pct:           0,
            calendar_month:      new Date(),
            calendar_days:       [],
            attendance_records:  [],
            all_faculty:         [],
            selected_faculty_id: null,
            // First attendance date — used to determine if month is "before joining"
            first_attendance_date: null,
        });

        onMounted(this.init.bind(this));
    }

    async init() {
        const uid = session.uid;

        const facultyRecs = await this.orm.searchRead(
            'school.faculty',
            [['user_id', '=', uid]],
            ['id', 'name', 'faculty_id', 'department_id', 'designation', 'image_1920', 'email', 'phone'],
            { limit: 1 }
        );

        if (facultyRecs.length) {
            this.state.faculty             = facultyRecs[0];
            this.state.selected_faculty_id = facultyRecs[0].id;
            await this.loadDashboard();
        } else {
            this.state.all_faculty = await this.orm.searchRead(
                'school.faculty', [], ['id', 'name'], { limit: 100 }
            );
            if (this.state.all_faculty.length) {
                await this.loadFaculty(this.state.all_faculty[0].id);
            } else {
                this.state.today_status = 'No Faculty Found';
            }
        }
    }

    async loadFaculty(faculty_id) {
        const recs = await this.orm.searchRead(
            'school.faculty',
            [['id', '=', faculty_id]],
            ['id', 'name', 'faculty_id', 'department_id', 'designation', 'image_1920', 'email', 'phone'],
            { limit: 1 }
        );
        if (recs.length) {
            this.state.faculty             = recs[0];
            this.state.selected_faculty_id = faculty_id;
        }
        await this.loadDashboard();
    }

    async onFacultyChange(ev) {
        await this.loadFaculty(parseInt(ev.target.value));
    }

    async loadDashboard() {
        if (!this.state.selected_faculty_id) return;
        const fid = this.state.selected_faculty_id;

        const today    = new Date();
        // FIX: Use LOCAL date string (not UTC) — toISOString() gives UTC which
        // causes wrong date in IST (UTC+5:30) and other ahead-of-UTC timezones.
        const todayStr = `${today.getFullYear()}-${String(today.getMonth()+1).padStart(2,'0')}-${String(today.getDate()).padStart(2,'0')}`;

        // Load ALL attendance records sorted ascending to find first date
        const records = await this.orm.searchRead(
            'faculty.attendance',
            [['faculty_id', '=', fid]],
            ['date', 'check_in', 'check_out', 'month'],
            { order: 'date asc', limit: 500 }
        );

        // Store records desc for recent attendance display
        this.state.attendance_records = [...records].reverse();

        // Store first attendance date
        if (records.length > 0) {
            // FIX: parse as local time (replace - with /) not UTC
            this.state.first_attendance_date = new Date(records[0].date.replace(/-/g, '/'));
            this.state.first_attendance_date.setHours(0, 0, 0, 0);
        } else {
            this.state.first_attendance_date = null;
        }

        // Today's record
        const todayRec = this.state.attendance_records.find(r => r.date === todayStr);
        const toIST = (utcStr) => {
            if (!utcStr) return '--:--';
            const d = new Date(utcStr.replace(' ', 'T') + 'Z');
            d.setMinutes(d.getMinutes() + 330); // +5:30 IST
            return d.toISOString().slice(11, 16);
        };

        if (todayRec) {
            this.state.today_status = 'Present';
            this.state.check_in     = toIST(todayRec.check_in);
            this.state.check_out    = toIST(todayRec.check_out);
            if (todayRec.check_in && todayRec.check_out) {
                const ms = new Date(todayRec.check_out) - new Date(todayRec.check_in);
                const h  = Math.floor(ms / 3600000);
                const m  = Math.floor((ms % 3600000) / 60000);
                this.state.today_hours = `${h}h ${String(m).padStart(2, '0')}m`;
            }
        } else {
            this.state.today_status = 'Absent';
            this.state.check_in     = '--:--';
            this.state.check_out    = '--:--';
            this.state.today_hours  = '0h 00m';
        }

        this.buildCalendar();
    }

    /**
     * Returns true if the given month (year+mon) is BEFORE the faculty's
     * first attendance record month. In that case, days show as blank.
     */
    _isBeforeStart(year, mon) {
        const firstDate = this.state.first_attendance_date;
        if (!firstDate) return true; // no records at all → all blank
        const firstYear  = firstDate.getFullYear();
        const firstMonth = firstDate.getMonth();
        return (year < firstYear) || (year === firstYear && mon < firstMonth);
    }

    _computeMonthStats(refDate) {
        const records    = this.state.attendance_records;
        const today      = new Date();
        const year       = refDate.getFullYear();
        const mon        = refDate.getMonth();

        // If before first attendance → no stats
        if (this._isBeforeStart(year, mon)) {
            return { presentCount: 0, absentDays: 0, workDays: 0, pct: 0, beforeStart: true };
        }

        const monthStart = new Date(year, mon, 1);
        const monthEnd   = new Date(Math.min(new Date(year, mon + 1, 0), today));

        // Use first attendance date as start if it's in this month
        const firstDate  = this.state.first_attendance_date;
        const effectiveStart = (firstDate && firstDate > monthStart) ? firstDate : monthStart;

        const presentCount = records.filter(r => {
            // FIX: parse date as local time by replacing '-' with '/'
            // (new Date("2026-03-20") = UTC midnight → wrong in IST)
            // (new Date("2026/03/20") = local midnight → correct)
            const d = new Date(r.date.replace(/-/g, '/'));
            return d >= monthStart && d <= monthEnd;
        }).length;

        // Count Mon–Fri from effectiveStart to monthEnd
        let workDays = 0;
        const d = new Date(effectiveStart);
        while (d <= monthEnd) {
            if (d.getDay() !== 0 && d.getDay() !== 6) workDays++;
            d.setDate(d.getDate() + 1);
        }

        const absentDays = Math.max(0, workDays - presentCount);
        const pct        = workDays ? Math.round((presentCount / workDays) * 100) : 0;
        return { presentCount, absentDays, workDays, pct, beforeStart: false };
    }

    buildCalendar() {
        const calMonth = this.state.calendar_month;
        const year     = calMonth.getFullYear();
        const mon      = calMonth.getMonth();
        const today    = new Date();
        today.setHours(0, 0, 0, 0);

        const firstDay = new Date(year, mon, 1);
        const lastDay  = new Date(year, mon + 1, 0);

        let startOffset = firstDay.getDay() - 1;
        if (startOffset < 0) startOffset = 6;

        const presentDates   = new Set(this.state.attendance_records.map(r => r.date));
        const beforeStart    = this._isBeforeStart(year, mon);
        const firstAttDate   = this.state.first_attendance_date;
        const days = [];

        // Padding before
        for (let i = 0; i < startOffset; i++) {
            days.push({ day: null, current_month: false, status: 'off', isToday: false, is_weekend: false });
        }

        for (let d = 1; d <= lastDay.getDate(); d++) {
            const dt        = new Date(year, mon, d);
            // FIX: Use local date string (not UTC ISO) to avoid timezone mismatch
            const dtStr     = `${year}-${String(mon+1).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
            const isWeekend = dt.getDay() === 0 || dt.getDay() === 6;
            const isFuture  = dt > today;
            const isToday   = dt.getTime() === today.getTime();

            // Before faculty's first attendance month → all days blank (no-record)
            const isBeforeJoining = beforeStart ||
                (firstAttDate && dt < firstAttDate && !presentDates.has(dtStr));

            let status = 'absent';
            if (isWeekend)                      status = 'off';
            else if (isFuture)                  status = 'future';
            else if (isBeforeJoining)           status = 'no_record';  // blank grey
            else if (presentDates.has(dtStr))   status = 'present';
            // else remains 'absent'

            days.push({ day: d, current_month: true, status, isToday, is_weekend: isWeekend });
        }

        // Padding after
        while (days.length < 42) {
            days.push({ day: null, current_month: false, status: 'off', isToday: false, is_weekend: false });
        }

        this.state.calendar_days = days;

        // Update stats for selected month
        const stats = this._computeMonthStats(calMonth);
        this.state.month_present   = stats.presentCount;
        this.state.month_absent    = stats.beforeStart ? 0 : stats.absentDays;
        this.state.month_work_days = stats.beforeStart ? 0 : stats.workDays;
        this.state.month_pct       = stats.pct;
        this.state.working_days       = stats.presentCount;
        this.state.total_working_days = stats.beforeStart ? 0 : stats.workDays;
        this.state.attendance_pct     = stats.pct;
    }

    prevMonth() {
        const d = new Date(this.state.calendar_month);
        d.setMonth(d.getMonth() - 1);
        this.state.calendar_month = d;
        this.buildCalendar();
    }

    nextMonth() {
        const d = new Date(this.state.calendar_month);
        d.setMonth(d.getMonth() + 1);
        this.state.calendar_month = d;
        this.buildCalendar();
    }

    get monthLabel() {
        return this.state.calendar_month.toLocaleString('default', { month: 'long', year: 'numeric' });
    }

    get designationLabel() {
        const map = {
            assistant: 'Assistant Professor',
            associate: 'Associate Professor',
            hod:       'Head of Department'
        };
        return map[this.state.faculty?.designation] || '';
    }

    get statusColor() {
        return this.state.today_status === 'Present' ? '#10b981' : '#ef4444';
    }
}

FacultyDashboard.template = "faculty_dashboard_template";
registry.category("actions").add("faculty_dashboard", FacultyDashboard);