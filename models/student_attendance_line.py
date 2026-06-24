from odoo import models, fields, api
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
from collections import Counter


class StudentAttendanceLine(models.Model):
    _name = 'student.attendance.line'
    _description = 'Attendance Line'
    _order = "date desc"

    attendance_table_id = fields.Many2one(
        'student.attendance.table',
        string='Attendance Table',
        ondelete='cascade',
        required=True
    )

    date = fields.Date(
        string='Date',
        related='attendance_table_id.date',
        store=True
    )

    class_id = fields.Many2one(
        'student.class',
        string='Class',
        related='attendance_table_id.class_id',
        store=True
    )

    subject_id = fields.Many2one(
        'student.subject',
        related='attendance_table_id.subject_id',
        string="Subject",
        store=True
    )

    department_id = fields.Many2one(
        'school.department',
        related='class_id.department_id',
        store=True
    )

    student_id = fields.Many2one(
        'student.student',
        string='Student',
        required=True,
        ondelete='cascade'
    )

    pen_number = fields.Char(
        related='student_id.pen_number',
        string='PEN Number',
        store=True
    )

    semester = fields.Selection([
        ('1', 'Semester 1'),
        ('2', 'Semester 2'),
        ('3', 'Semester 3'),
        ('4', 'Semester 4'),
        ('5', 'Semester 5'),
        ('6', 'Semester 6'),
        ('7', 'Semester 7'),
        ('8', 'Semester 8'),
    ], string="Semester",
       related='attendance_table_id.semester',
       store=True)

    # ── SUBJECT SEMESTER: semester taken from the SUBJECT itself ──────────────
    # This is the correct semester for filtering — the subject's own semester
    # is reliable even when the class changes over time.
    # Example: "Database Management Systems" always belongs to Sem 3 regardless
    # of which class/table the attendance was recorded in.
    subject_semester = fields.Selection([
        ('1', 'Semester 1'), ('2', 'Semester 2'), ('3', 'Semester 3'),
        ('4', 'Semester 4'), ('5', 'Semester 5'), ('6', 'Semester 6'),
        ('7', 'Semester 7'), ('8', 'Semester 8'),
    ], string="Subject Semester",
       compute='_compute_subject_semester',
       store=True)

    @api.depends('subject_id', 'subject_id.semester', 'semester', 'class_id', 'class_id.semester')
    def _compute_subject_semester(self):
        for rec in self:
            # Priority 1: subject's own semester field (most correct)
            if rec.subject_id and rec.subject_id.semester:
                rec.subject_semester = rec.subject_id.semester
            # Priority 2: class semester (the class that had this timetable slot)
            elif rec.class_id and rec.class_id.semester:
                rec.subject_semester = rec.class_id.semester
            # Priority 3: attendance table semester (related from timetable)
            elif rec.semester:
                rec.subject_semester = rec.semester
            else:
                rec.subject_semester = False

    status = fields.Selection([
        ('present', 'Present'),
        ('absent', 'Absent'),
    ], string="Status", default='present', required=True)

    attendance_value = fields.Integer(
        string="Attendance Value",
        compute="_compute_attendance_value",
        store=True
    )

    @api.depends('status')
    def _compute_attendance_value(self):
        for rec in self:
            rec.attendance_value = 1 if rec.status == 'present' else 0

    _sql_constraints = [
        ('unique_student_attendance',
         'unique(attendance_table_id, student_id)',
         'Attendance already exists for this student!')
    ]

    @api.model
    def get_dashboard_data(self, department_id=None, class_id=None,
                           subject_id=None, student_name=None, semester=None):

        # ── If logged-in user is a student, restrict to their own data ────────
        student_group = self.env.ref('student_management.group_student_user')
        is_portal = self.env.user.has_group('base.group_portal')
        is_student = (student_group in self.env.user.groups_id) or is_portal
        own_student = self.env['student.student'].sudo().search(
            [('user_id', '=', self.env.uid)], limit=1
        ) if is_student else None

        # ── Resolve student_name → list of matching student IDs ───────────────
        student_ids_from_name = None
        if student_name:
            matched = self.env['student.student'].sudo().search(
                [('name', 'ilike', student_name)]
            )
            student_ids_from_name = matched.ids  # may be empty list

        # ── Build base attendance-line domain ─────────────────────────────────
        domain = []
        # Force student to see only their own data
        if is_student and own_student:
            domain.append(('student_id', '=', own_student.id))
        if department_id:
            domain.append(('department_id', '=', int(department_id)))
        if class_id:
            domain.append(('class_id', '=', int(class_id)))
        if subject_id:
            domain.append(('subject_id', '=', int(subject_id)))
        if semester:
            domain.append(('semester', '=', str(semester)))
        if student_ids_from_name is not None:
            domain.append(('student_id', 'in', student_ids_from_name))

        # ── KPI: Total Students (distinct, filtered) ──────────────────────────
        if domain:
            filtered_lines = self.search(domain)
            unique_student_ids = list(set(filtered_lines.mapped('student_id.id')))
            total_students = len(unique_student_ids)
        else:
            total_students = self.env['student.student'].sudo().search_count([])

        # ── KPI: Present / Lectures / Percent ────────────────────────────────
        total_present_raw  = self.search_count(domain + [('status', '=', 'present')])
        total_absent_raw   = self.search_count(domain + [('status', '=', 'absent')])
        total_lectures_raw = total_present_raw + total_absent_raw

        percent = 0
        if total_lectures_raw:
            percent = round((total_present_raw / total_lectures_raw) * 100, 2)

        # ── KPI DISPLAY: Smart switching ──────────────────────────────────────
        # Single student  → show RAW COUNT   (label: "Total Present" / "Total Lectures")
        # Multiple students → show AVERAGE   (label: "Avg Present / Stud." / "Avg Lectures / Stud.")
        # All averages are rounded to integer — no decimals like 261.4
        if total_students == 1:
            total_present  = total_present_raw
            total_lectures = total_lectures_raw
            kpi_mode       = "count"
        elif total_students > 1:
            total_present  = int(round(total_present_raw  / total_students))
            total_lectures = int(round(total_lectures_raw / total_students))
            kpi_mode       = "average"
        else:
            total_present  = 0
            total_lectures = 0
            kpi_mode       = "average"

        # ── KPI: Faculty (filtered by department) ─────────────────────────────
        faculty_domain = []
        if department_id:
            faculty_domain.append(('department_id', '=', int(department_id)))
        total_faculty = self.env['school.faculty'].search_count(faculty_domain)

        # ── KPI: Classes (filtered by department + semester) ──────────────────
        class_domain = []
        if department_id:
            class_domain.append(('department_id', '=', int(department_id)))
        if semester:
            class_domain.append(('semester', '=', str(semester)))
        total_classes = self.env['student.class'].search_count(class_domain)

        # ── KPI: Subjects (filtered by department + semester) ─────────────────
        subject_domain = []
        if department_id:
            subject_domain.append(('department_id', '=', int(department_id)))
        if semester:
            subject_domain.append(('semester', '=', str(semester)))
        subject_domain.append(('status', '=', 'active'))
        total_subjects = self.env['student.subject'].search_count(subject_domain)

        # ── KPI: Departments ──────────────────────────────────────────────────
        total_departments = 1 if department_id else \
            self.env['school.department'].search_count([])

        # ── REAL MONTHLY CHART (last 6 months) ────────────────────────────────
        today = date.today()
        real_months = []
        real_month_data = []
        for i in range(5, -1, -1):
            d = today - relativedelta(months=i)
            label = d.strftime('%b %Y')
            month_str = d.strftime('%Y-%m')
            count = self.search_count(
                domain + [('date', 'like', month_str), ('status', '=', 'present')]
            )
            real_months.append(label)
            real_month_data.append(count)

        month_chart = {
            "labels": real_months,
            "datasets": [{
                "label": "Present",
                "data": real_month_data,
                "borderColor": "#4f46e5",
                "backgroundColor": "rgba(79,70,229,0.15)",
                "fill": True,
                "tension": 0.4,
            }]
        }

        # ── DEPARTMENT CHART ──────────────────────────────────────────────────
        dept_filter = [('id', '=', int(department_id))] if department_id else []
        departments = self.env['school.department'].search(dept_filter)
        dept_labels, dept_data = [], []
        for d in departments:
            count = self.search_count(
                domain + [('department_id', '=', d.id), ('status', '=', 'present')]
            )
            dept_labels.append(d.name)
            dept_data.append(count)

        department_chart = {
            "labels": dept_labels,
            "datasets": [{"label": "Attendance", "data": dept_data}]
        }

        # ── TOP STUDENTS CHART — SGPA / Result Rankings ───────────────────────
        # Build domain for exam.student.semester filtered by department/semester
        result_domain = [('sgpa', '>', 0)]
        if department_id:
            result_domain.append(('student_id.department_id', '=', int(department_id)))
        if class_id:
            result_domain.append(('student_id.class_id', '=', int(class_id)))
        if semester:
            result_domain.append(('semester', '=', str(semester)))
        if student_ids_from_name is not None:
            result_domain.append(('student_id', 'in', student_ids_from_name))

        # Try exam.student.semester first (SGPA per semester)
        SemResult = self.env.get('exam.student.semester')
        student_chart = {"labels": [], "datasets": []}

        if SemResult is not None:
            # Get top 10 by SGPA (if semester filter: that semester; else latest)
            sem_records = SemResult.search(result_domain, order='sgpa desc', limit=4)

            if sem_records:
                student_labels = []
                student_sgpa   = []
                student_cgpa   = []

                for rec in sem_records:
                    name = rec.student_id.name or 'Unknown'
                    sem_label = f"Sem {rec.semester}" if rec.semester else ''
                    student_labels.append(f"{name} ({sem_label})")
                    student_sgpa.append(round(rec.sgpa or 0, 2))
                    student_cgpa.append(round(rec.cgpa or 0, 2))

                student_chart = {
                    "labels": student_labels,
                    "datasets": [
                        {
                            "label": "SGPA",
                            "data": student_sgpa,
                            # Single solid color — JS will apply this to all bars
                            "backgroundColor": "#4f46e5",
                        },
                        {
                            "label": "CGPA",
                            "data": student_cgpa,
                            "backgroundColor": "rgba(16,185,129,0.85)",
                        }
                    ],
                    "chart_type": "result",
                }
            else:
                # Fallback: try exam.final.result → group by student, avg percentage
                FinalResult = self.env.get('exam.final.result')
                if FinalResult is not None:
                    fr_domain = [('percentage', '>', 0)]
                    if department_id:
                        fr_domain.append(('department_id', '=', int(department_id)))
                    if semester:
                        fr_domain.append(('semester', '=', str(semester)))
                    if student_ids_from_name is not None:
                        fr_domain.append(('student_id', 'in', student_ids_from_name))

                    final_records = FinalResult.search(fr_domain)
                    student_pct = {}
                    for fr in final_records:
                        sid = fr.student_id.id
                        sname = fr.student_id.name
                        if sid not in student_pct:
                            student_pct[sid] = {'name': sname, 'total': 0, 'count': 0}
                        student_pct[sid]['total'] += fr.percentage
                        student_pct[sid]['count'] += 1

                    ranked = sorted(
                        student_pct.values(),
                        key=lambda x: x['total'] / x['count'] if x['count'] else 0,
                        reverse=True
                    )[:10]

                    student_chart = {
                        "labels": [r['name'] for r in ranked],
                        "datasets": [{
                            "label": "Avg %",
                            "data": [round(r['total'] / r['count'], 1) if r['count'] else 0 for r in ranked],
                            # Single solid color for percentage fallback
                            "backgroundColor": "#4f46e5",
                        }],
                        "chart_type": "percent",
                    }

        # ── SUBJECT DOUGHNUT ──────────────────────────────────────────────────
        subj_filter = []
        if department_id:
            subj_filter.append(('department_id', '=', int(department_id)))
        if semester:
            subj_filter.append(('semester', '=', str(semester)))
        subj_filter.append(('status', '=', 'active'))
        subjects = self.env['student.subject'].search(subj_filter, limit=8)

        subj_labels, subj_data = [], []
        for sub in subjects:
            count = self.search_count(
                domain + [('subject_id', '=', sub.id), ('status', '=', 'present')]
            )
            subj_labels.append(sub.name)
            subj_data.append(count)

        subject_chart = {
            "labels": subj_labels,
            "datasets": [{
                "data": subj_data,
                "backgroundColor": [
                    "#4f46e5","#7c3aed","#db2777","#ea580c",
                    "#16a34a","#0891b2","#f59e0b","#6366f1"
                ],
            }]
        }

        # ── CLASS PIE ─────────────────────────────────────────────────────────
        cls_filter = []
        if department_id:
            cls_filter.append(('department_id', '=', int(department_id)))
        if semester:
            cls_filter.append(('semester', '=', str(semester)))
        classes = self.env['student.class'].search(cls_filter, limit=8)

        class_labels, class_data = [], []
        for cls in classes:
            count = self.search_count(
                domain + [('class_id', '=', cls.id), ('status', '=', 'present')]
            )
            class_labels.append(cls.name)
            class_data.append(count)

        class_chart = {
            "labels": class_labels,
            "datasets": [{
                "data": class_data,
                "backgroundColor": [
                    "#4f46e5","#06b6d4","#10b981","#f59e0b",
                    "#ef4444","#8b5cf6","#ec4899","#84cc16"
                ],
            }]
        }

        # ── WEEKLY PATTERN (real data, filtered) ──────────────────────────────
        day_counts = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}
        weekly_lines = self.search(domain + [('status', '=', 'present')])
        for line in weekly_lines:
            if line.date:
                dow = line.date.weekday()
                if dow in day_counts:
                    day_counts[dow] += 1

        heatmap = {
            "labels": ["Mon", "Tue", "Wed", "Thu", "Fri"],
            "datasets": [{
                "label": "Attendance",
                "data": [day_counts[i] for i in range(5)],
                "backgroundColor": [
                    "#2ecc71","#27ae60","#f1c40f","#e74c3c","#3498db"
                ]
            }]
        }

        return {
            "total_students":     total_students,
            "total_present":      total_present,
            "total_lectures":     total_lectures,
            "attendance_percent": percent,
            "kpi_mode":           kpi_mode,       # "count" for single student, "average" for multiple
            "total_faculty":      total_faculty,
            "total_classes":      total_classes,
            "total_subjects":     total_subjects,
            "total_departments":  total_departments,
            "month_chart":        month_chart,
            "department_chart":   department_chart,
            "student_chart":      student_chart,
            "subject_chart":      subject_chart,
            "class_chart":        class_chart,
            "heatmap":            heatmap,
        }