from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import date, timedelta


class CollegeExam(models.Model):
    _name = 'college.exam'
    _description = 'College Exam'

    name = fields.Char(required=True)
    academic_year = fields.Char()
    semester = fields.Selection([
        ('1', 'Sem 1'), ('2', 'Sem 2'), ('3', 'Sem 3'),
        ('4', 'Sem 4'), ('5', 'Sem 5'), ('6', 'Sem 6'),
        ('7', 'Sem 7'), ('8', 'Sem 8'),
    ])
    exam_type = fields.Selection([
        ('internal', 'Internal'),
        ('external', 'External'),
        ('practical', 'Practical'),
    ])
    department_id = fields.Many2one('school.department', string="Department", required=True)
    exam_duration = fields.Float(string="Exam Duration (Hours)")
    state = fields.Selection([
        ('draft', 'Draft'), ('confirmed', 'Confirmed'),
        ('done', 'Done'), ('published', 'Published'),
    ], default='draft')
    exam_result_ids = fields.One2many('exam.result', 'exam_id', string="Results")
    class_ids = fields.Many2many('student.class', string="Classes")
    timetable_ids = fields.One2many('exam.timetable', 'exam_id', string="Timetable")

    @api.model
    def action_auto_generate_exams(self):
        departments = self.env['school.department'].search([])
        today = date.today()
        academic_year = f"{today.year}-{today.year + 1}"
        created = 0

        for dept in departments:
            classes = self.env['student.class'].search([('department_id', '=', dept.id)])
            students = self.env['student.student'].search([
                ('department_id', '=', dept.id),
                ('current_semester', '!=', False),
            ])
            if students:
                max_sem = max(int(s.current_semester) for s in students if s.current_semester)
            else:
                class_sems = [int(s) for s in classes.mapped('semester') if s]
                max_sem = max(class_sems) if class_sems else 0

            if not max_sem:
                continue

            for sem_int in range(1, max_sem + 1):
                sem = str(sem_int)
                sem_classes = classes.filtered(lambda c: c.semester == sem)
                if not sem_classes:
                    sem_classes = classes

                for etype in ('internal', 'external', 'practical'):
                    type_label = etype.capitalize()
                    name = f"{type_label} Exam – {dept.name} Sem {sem}"

                    existing = self.search([
                        ('name', '=', name),
                        ('department_id', '=', dept.id),
                        ('semester', '=', sem),
                        ('exam_type', '=', etype),
                    ], limit=1)
                    if existing:
                        if not existing.class_ids and sem_classes:
                            existing.class_ids = [(6, 0, sem_classes.ids)]
                        continue

                    exam = self.create({
                        'name': name,
                        'academic_year': academic_year,
                        'department_id': dept.id,
                        'semester': sem,
                        'exam_type': etype,
                        'class_ids': [(6, 0, sem_classes.ids)],
                        'exam_duration': 3.0 if etype == 'external' else 2.0,
                        'state': 'draft',
                    })
                    exam.action_confirm()
                    exam.action_done()
                    exam.action_publish()
                    created += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Exams Generated',
                'message': f'{created} exam(s) created for all semesters.',
                'type': 'success',
                'sticky': False,
            }
        }

    @api.model
    def action_auto_generate_timetable(self):
        exams = self.search([('state', 'in', ('confirmed', 'done', 'published'))])
        today = date.today()
        created = 0

        timetable_lines = self.env['school.timetable'].search([])
        subject_faculty_map = {}
        for tl in timetable_lines:
            if tl.subject_id and tl.faculty_id:
                if tl.subject_id.id not in subject_faculty_map:
                    subject_faculty_map[tl.subject_id.id] = tl.faculty_id

        for exam in exams:
            subjects = self.env['student.subject'].search([
                ('department_id', '=', exam.department_id.id),
                ('semester', '=', exam.semester),
            ])
            if not subjects:
                continue

            dept_faculty = self.env['school.faculty'].search([
                ('department_id', '=', exam.department_id.id),
                ('status', '=', 'active'),
            ])

            exam_date = today + timedelta(days=7)

            for idx, subject in enumerate(subjects):
                existing = self.env['exam.timetable'].search([
                    ('exam_id', '=', exam.id),
                    ('subject_id', '=', subject.id),
                ], limit=1)
                if existing:
                    continue

                faculty = self.env['school.faculty'].search([
                    ('assigned_subject_ids', 'in', subject.id),
                    ('department_id', '=', exam.department_id.id),
                    ('status', '=', 'active'),
                ], limit=1)

                if not faculty:
                    faculty = subject_faculty_map.get(subject.id)
                    if faculty and faculty.department_id.id != exam.department_id.id:
                        faculty = None

                if not faculty and dept_faculty:
                    faculty = dept_faculty[idx % len(dept_faculty)]

                class_list = exam.class_ids
                room = class_list[0].name if class_list else f"{exam.department_id.code or 'EXAM'}-101"

                self.env['exam.timetable'].create({
                    'exam_id': exam.id,
                    'subject_id': subject.id,
                    'faculty_id': faculty.id if faculty else False,
                    'exam_date': exam_date + timedelta(days=idx * 2),
                    'start_time': 9.0 if exam.exam_type == 'internal' else 10.0,
                    'end_time': (9.0 if exam.exam_type == 'internal' else 10.0) + (exam.exam_duration or 2.0),
                    'room_number': room,
                })
                created += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Timetable Generated',
                'message': f'{created} timetable entry/entries created.',
                'type': 'success',
                'sticky': False,
            }
        }

    def generate_final_result(self):
        Final = self.env['exam.final.result']
        ResultLine = self.env['exam.result.line']
        Exam = self.env['college.exam']

        for exam in self:
            exams = Exam.search([
                ('semester', '=', exam.semester),
                ('academic_year', '=', exam.academic_year),
                ('department_id', '=', exam.department_id.id),
            ])
            Final.search([('exam_id', 'in', exams.ids)]).unlink()
            lines = ResultLine.search([('result_id.exam_id', 'in', exams.ids)])

            results = {}
            for line in lines:
                if not line.student_id or not line.subject_id:
                    continue
                key = (line.student_id.id, line.subject_id.name)
                if key not in results:
                    results[key] = {
                        'exam_id': exam.id,
                        'student_id': line.student_id.id,
                        'subject_id': line.subject_id.id,
                        'internal_marks': 0,
                        'external_marks': 0,
                        'practical_marks': 0,
                    }
                exam_type = line.result_id.exam_id.exam_type
                marks = line.marks_obtained or 0
                if exam_type == 'internal':
                    results[key]['internal_marks'] = marks
                elif exam_type == 'external':
                    results[key]['external_marks'] = marks
                elif exam_type == 'practical':
                    results[key]['practical_marks'] = marks

            for vals in results.values():
                try:
                    Final.create(vals)
                except Exception:
                    pass

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Final Results Generated',
                'message': 'Merged Internal + External + Practical results created successfully.',
                'type': 'success',
                'sticky': False,
            }
        }

    def get_hall_ticket_students(self):
        self.ensure_one()
        Student = self.env['student.student']

        if self.class_ids:
            students = self.class_ids.mapped('student_ids')
            if students:
                return students

        if self.department_id and self.semester:
            try:
                sem_int = int(self.semester)
            except (TypeError, ValueError):
                sem_int = 0
            all_dept = Student.search([
                ('department_id', '=', self.department_id.id),
                ('current_semester', '!=', False),
            ])
            students = all_dept.filtered(
                lambda s: s.current_semester and int(s.current_semester) >= sem_int
            )
            if students:
                return students

        if self.department_id and self.semester:
            students = Student.search([
                ('department_id', '=', self.department_id.id),
                ('class_id.semester', '=', self.semester),
            ])
            if students:
                return students

        if self.department_id:
            students = Student.search([('department_id', '=', self.department_id.id)])
            if students:
                return students

        return Student.search([])

    def action_confirm(self):
        for rec in self:
            for line in rec.timetable_ids:
                existing = self.env['exam.paper'].search([
                    ('exam_id', '=', rec.id),
                    ('subject_id', '=', line.subject_id.id),
                ], limit=1)
                if not existing:
                    total = {'internal': 30, 'external': 70, 'practical': 50}.get(rec.exam_type, 30)
                    self.env['exam.paper'].create({
                        'exam_id': rec.id,
                        'subject_id': line.subject_id.id,
                        'total_marks': total,
                        'passing_marks': total * 0.4,
                    })
            rec.state = 'confirmed'

    def action_done(self):
        self.state = 'done'

    def action_publish(self):
        self.state = 'published'

    # ── VALIDATIONS ──────────────────────────────────────────────
    @api.constrains('name')
    def _check_exam_name(self):
        for rec in self:
            if not rec.name or not rec.name.strip():
                raise ValidationError("Exam Name is required.")
            if len(rec.name.strip()) < 3:
                raise ValidationError("Exam Name must be at least 3 characters.")

    @api.constrains('academic_year')
    def _check_exam_academic_year(self):
        for rec in self:
            if rec.academic_year:
                import re as _re
                if not _re.match(r'^\d{4}-\d{4}$', rec.academic_year.strip()):
                    raise ValidationError("Academic Year must be in format YYYY-YYYY (e.g. 2025-2026).")
                parts = rec.academic_year.strip().split('-')
                if int(parts[1]) != int(parts[0]) + 1:
                    raise ValidationError("Academic Year end year must be exactly one year after start year.")

    @api.constrains('exam_duration')
    def _check_exam_duration(self):
        for rec in self:
            if rec.exam_duration < 0:
                raise ValidationError("Exam Duration cannot be negative.")
            if rec.exam_duration > 8:
                raise ValidationError("Exam Duration cannot exceed 8 hours.")


class ExamTimetable(models.Model):
    _name = 'exam.timetable'
    _description = 'Exam Timetable'

    exam_id    = fields.Many2one('college.exam', ondelete='cascade')
    subject_id = fields.Many2one('student.subject')
    faculty_id = fields.Many2one('school.faculty')
    exam_date  = fields.Date()
    start_time = fields.Float()
    end_time   = fields.Float()
    room_number = fields.Char()

    def action_generate_results(self):
        import random
        ExamResult = self.env['exam.result']
        ExamPaper  = self.env['exam.paper']
        created = 0

        marks_range = {
            'internal':  (12, 30),
            'external':  (28, 70),
            'practical': (20, 50),
        }

        exam_ids = self.mapped('exam_id')

        for exam in exam_ids:
            existing_result = ExamResult.search([('exam_id', '=', exam.id)], limit=1)
            if existing_result:
                continue

            total_marks = {'internal': 30, 'external': 70, 'practical': 50}.get(exam.exam_type, 30)
            for tt_line in exam.timetable_ids:
                paper = ExamPaper.search([
                    ('exam_id', '=', exam.id),
                    ('subject_id', '=', tt_line.subject_id.id),
                ], limit=1)
                if not paper:
                    ExamPaper.create({
                        'exam_id': exam.id,
                        'subject_id': tt_line.subject_id.id,
                        'total_marks': total_marks,
                        'passing_marks': total_marks * 0.4,
                    })

            try:
                sem_int = int(exam.semester)
            except (TypeError, ValueError):
                sem_int = 0

            all_dept_students = self.env['student.student'].search([
                ('department_id', '=', exam.department_id.id),
                ('current_semester', '!=', False),
            ])
            students = all_dept_students.filtered(
                lambda s: s.current_semester and int(s.current_semester) >= sem_int
            )
            if not students:
                students = self.env['student.student'].search([
                    ('class_id', 'in', exam.class_ids.ids),
                ])

            subjects = exam.timetable_ids.mapped('subject_id')

            if not students or not subjects:
                continue

            mn, mx = marks_range.get(exam.exam_type, (12, 30))

            result_lines = []
            for student in students:
                for subject in subjects:
                    # FIX: round to 1 decimal (e.g. 15, 15.5 not 15.75)
                    marks = round(round(random.uniform(mn, mx) * 2) / 2, 1)
                    result_lines.append((0, 0, {
                        'student_id': student.id,
                        'subject_id': subject.id,
                        'marks_obtained': marks,
                    }))

            ExamResult.create({
                'exam_id': exam.id,
                'result_line_ids': result_lines,
            })
            created += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Results Generated',
                'message': f'{created} result record(s) created with all students pre-filled.',
                'type': 'success',
                'sticky': False,
            }
        }

    # ── VALIDATIONS ──────────────────────────────────────────────
    @api.constrains('exam_date')
    def _check_exam_date(self):
        from datetime import date as _date
        for rec in self:
            if rec.exam_date and rec.exam_date < _date(2000, 1, 1):
                raise ValidationError("Exam Date seems incorrect (before year 2000).")

    @api.constrains('start_time', 'end_time')
    def _check_exam_times(self):
        for rec in self:
            if rec.start_time and (rec.start_time < 0 or rec.start_time >= 24):
                raise ValidationError("Start Time must be in 24-hour format (0–23.99).")
            if rec.end_time and (rec.end_time < 0 or rec.end_time >= 24):
                raise ValidationError("End Time must be in 24-hour format (0–23.99).")
            if rec.start_time and rec.end_time and rec.end_time <= rec.start_time:
                raise ValidationError("End Time must be after Start Time.")


class ExamPaper(models.Model):
    _name = 'exam.paper'
    _description = 'Exam Paper Configuration'

    exam_id       = fields.Many2one('college.exam', required=True, ondelete='cascade')
    subject_id    = fields.Many2one('student.subject', required=True)
    total_marks   = fields.Float(default=100)
    passing_marks = fields.Float(default=40)
    theory_marks  = fields.Float()
    practical_marks = fields.Float()

    # ── VALIDATIONS ──────────────────────────────────────────────
    @api.constrains('total_marks', 'passing_marks')
    def _check_paper_marks(self):
        for rec in self:
            if rec.total_marks <= 0:
                raise ValidationError("Total Marks must be greater than 0.")
            if rec.passing_marks < 0:
                raise ValidationError("Passing Marks cannot be negative.")
            if rec.passing_marks > rec.total_marks:
                raise ValidationError("Passing Marks cannot exceed Total Marks.")

    @api.constrains('theory_marks', 'practical_marks')
    def _check_component_marks(self):
        for rec in self:
            if rec.theory_marks and rec.theory_marks < 0:
                raise ValidationError("Theory Marks cannot be negative.")
            if rec.practical_marks and rec.practical_marks < 0:
                raise ValidationError("Practical Marks cannot be negative.")


class ExamResult(models.Model):
    _name = 'exam.result'
    _description = 'Exam Result'

    exam_id    = fields.Many2one('college.exam', ondelete='cascade')
    class_id   = fields.Many2one('student.class', string="Class")

    # ── SUBJECT FILTER (stored, separate from data) ──────────────────────────
    # This is ONLY a UI filter — it does not affect what is saved.
    # Selecting a subject reloads result_line_ids from DB showing only that subject.
    # Clearing it reloads all lines from DB.
    subject_id = fields.Many2one(
        'student.subject',
        string="Filter by Subject",
        domain="[('id', 'in', available_subject_ids)]",
        store=True   # Must be stored so onchange can read it after save
    )
    available_subject_ids = fields.Many2many(
        'student.subject', compute="_compute_available_subjects"
    )

    # ALL result lines — this is what gets saved to DB
    result_line_ids = fields.One2many('exam.result.line', 'result_id', string="Result Lines")

    subject_display = fields.Char(string="Subjects", compute="_compute_subject_display")
    marks_obtained  = fields.Float()
    total_marks     = fields.Float(compute="_compute_total_marks", store=True)
    percentage      = fields.Float(compute="_compute_percentage", store=True)
    grade           = fields.Char(compute="_compute_grade", store=True)
    result_status   = fields.Selection([
        ('pass', 'Pass'), ('fail', 'Fail'),
    ], compute="_compute_result", store=True)
    rank         = fields.Integer()
    grade_points = fields.Float(compute="_compute_grade_points", store=True)
    gpa          = fields.Float(compute="_compute_gpa", store=True)
    is_backlog   = fields.Boolean(compute="_compute_backlog", store=True)

    @api.depends('exam_id')
    def _compute_subject_display(self):
        for rec in self:
            subjects = rec.exam_id.timetable_ids.mapped('subject_id.name')
            rec.subject_display = ", ".join(subjects)

    @api.onchange('subject_id')
    def _onchange_subject_filter(self):
        """
        When subject filter changes on a SAVED record:

        Case 1 — Subject selected, lines already exist in DB:
            → Show those lines for editing.

        Case 2 — Subject selected, NO lines exist yet for that subject:
            → Auto-populate all students with 0 marks for this subject.
            → User enters marks and saves.

        Case 3 — Filter cleared:
            → Reload ALL lines from DB (all subjects).

        Data is NEVER deleted. Other subjects' lines stay in DB untouched.
        """
        if not self.exam_id:
            return

        if not (self._origin and self._origin.id):
            # New unsaved record — just filter virtual cache
            if self.subject_id:
                filtered = self.result_line_ids.filtered(
                    lambda l: l.subject_id.id == self.subject_id.id
                )
                self.result_line_ids = filtered
            return

        # ── Existing saved record ────────────────────────────────────────────
        record_id = self._origin.id

        if not self.subject_id:
            # Case 3: No filter — reload ALL saved lines
            all_lines = self.env['exam.result.line'].search([
                ('result_id', '=', record_id),
            ], order='student_id, subject_id')
            self.result_line_ids = all_lines
            return

        # Case 1 or 2: subject selected
        existing = self.env['exam.result.line'].search([
            ('result_id', '=', record_id),
            ('subject_id', '=', self.subject_id.id),
        ], order='student_id')

        if existing:
            # Case 1: lines exist → show them
            self.result_line_ids = existing
        else:
            # Case 2: no lines yet for this subject → auto-populate students
            # Get students from exam's classes
            students = self.env['student.student'].search([
                ('class_id', 'in', self.exam_id.class_ids.ids)
            ], order='id')

            if not students:
                # Fallback: all students in same department + semester
                students = self.env['student.student'].search([
                    ('department_id', '=', self.exam_id.department_id.id),
                ], order='id')

            # Build new virtual lines (not yet saved)
            new_lines = [
                (0, 0, {
                    'student_id': s.id,
                    'subject_id': self.subject_id.id,
                    'marks_obtained': 0.0,
                })
                for s in students
            ]
            self.result_line_ids = new_lines

    @api.onchange('exam_id')
    def _onchange_exam(self):
        if not self.exam_id:
            return
        self.result_line_ids = [(5, 0, 0)]
        self.subject_id = False  # Reset subject filter when exam changes

        students = self.env['student.student'].search([
            ('class_id', 'in', self.exam_id.class_ids.ids)
        ])
        subjects = self.exam_id.timetable_ids.mapped('subject_id')
        lines = []
        for student in students:
            for subject in subjects:
                lines.append((0, 0, {'student_id': student.id, 'subject_id': subject.id}))
        self.result_line_ids = lines

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        exam_id = self.env.context.get('default_exam_id')
        if exam_id:
            exam = self.env['college.exam'].browse(exam_id)
            res['result_line_ids'] = [(0, 0, {'subject_id': t.subject_id.id}) for t in exam.timetable_ids]
        return res

    @api.model
    def create(self, vals):
        # Always clear subject filter on save — it's a UI-only field
        vals['subject_id'] = False
        result = super().create(vals)
        if not result.result_line_ids:
            papers = self.env['exam.paper'].search([('exam_id', '=', result.exam_id.id)])
            result.write({'result_line_ids': [(0, 0, {'subject_id': p.subject_id.id}) for p in papers]})
        return result

    def write(self, vals):
        """
        KEY FIX: When saving with subject filter active, the client sends ONLY
        the filtered subject's lines (new + updated). We must NOT delete the
        other subjects' existing lines.

        We detect the active filter from vals['subject_id'] (the stored filter field).
        If it's set: merge incoming lines with existing other-subject lines.
        If it's False/not set: normal full save.
        """
        if 'result_line_ids' not in vals:
            # No line changes — normal save, just clear filter
            vals = dict(vals)
            vals['subject_id'] = False
            return super().write(vals)

        # Get the filter subject from incoming vals or current record
        filter_subj_id = vals.get('subject_id') or None
        # If subject_id not in vals, check current stored value
        if filter_subj_id is None:
            for rec in self:
                if rec.subject_id:
                    filter_subj_id = rec.subject_id.id
                    break

        if not filter_subj_id:
            # No filter active — normal full save
            vals = dict(vals)
            vals['subject_id'] = False
            return super().write(vals)

        # Filter is active — merge lines
        for rec in self:
            incoming_cmds = list(vals.get('result_line_ids', []))

            # Separate: IDs of existing lines being explicitly deleted
            delete_ids = set()
            for cmd in incoming_cmds:
                if cmd[0] in (2, 3):  # delete/unlink
                    delete_ids.add(cmd[1])

            # Keep all existing lines for OTHER subjects (not the filtered one)
            # These were not sent by the client — we must preserve them
            other_subject_lines = self.env['exam.result.line'].search([
                ('result_id', '=', rec.id),
                ('subject_id', '!=', filter_subj_id),
            ])
            keep_cmds = [
                (4, l.id) for l in other_subject_lines
                if l.id not in delete_ids
            ]

            vals_copy = dict(vals)
            vals_copy['result_line_ids'] = incoming_cmds + keep_cmds
            vals_copy['subject_id'] = False  # clear filter after save
            super(ExamResult, rec).write(vals_copy)

        return True

    @api.depends('result_status')
    def _compute_backlog(self):
        for rec in self:
            rec.is_backlog = rec.result_status == 'fail'

    @api.model
    def action_generate_final_results_bulk(self):
        Final = self.env['exam.final.result']
        ResultLine = self.env['exam.result.line']
        Exam = self.env['college.exam']

        all_exams = Exam.search([])
        processed = set()
        total_created = 0

        for exam in all_exams:
            key = (exam.department_id.id, exam.semester, exam.academic_year or '')
            if key in processed:
                continue
            processed.add(key)

            group_exams = Exam.search([
                ('department_id', '=', exam.department_id.id),
                ('semester', '=', exam.semester),
                ('academic_year', '=', exam.academic_year),
            ])

            result_exists = self.search([('exam_id', 'in', group_exams.ids)], limit=1)
            if not result_exists:
                continue

            Final.search([('exam_id', 'in', group_exams.ids)]).unlink()

            lines = ResultLine.search([('result_id.exam_id', 'in', group_exams.ids)])

            results = {}
            for line in lines:
                if not line.student_id or not line.subject_id:
                    continue
                merge_key = (line.student_id.id, line.subject_id.name)
                if merge_key not in results:
                    ref_exam = group_exams[0]
                    results[merge_key] = {
                        'exam_id': ref_exam.id,
                        'student_id': line.student_id.id,
                        'subject_id': line.subject_id.id,
                        'internal_marks': 0,
                        'external_marks': 0,
                        'practical_marks': 0,
                    }
                etype = line.result_id.exam_id.exam_type
                marks = line.marks_obtained or 0
                if etype == 'internal':
                    results[merge_key]['internal_marks'] = marks
                elif etype == 'external':
                    results[merge_key]['external_marks'] = marks
                elif etype == 'practical':
                    results[merge_key]['practical_marks'] = marks

            for vals in results.values():
                try:
                    Final.create(vals)
                    total_created += 1
                except Exception:
                    pass

        all_final = Final.search([])
        all_final._compute_field_value(Final._fields['semester'])

        created_s, updated_s = self.env['exam.student.semester'].generate_for_all_students()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Final Results Generated',
                'message': f'{total_created} result record(s) created. {created_s} semester summaries generated.',
                'type': 'success',
                'sticky': False,
            }
        }

    @api.model
    def action_fix_fail_marks(self):
        import random
        ResultLine = self.env['exam.result.line']
        ExamPaper  = self.env['exam.paper']

        fail_lines = ResultLine.search([('status', '=', 'fail')])
        fixed = 0

        for line in fail_lines:
            exam = line.result_id.exam_id if line.result_id else False
            if not exam:
                continue
            paper = ExamPaper.search([
                ('exam_id', '=', exam.id),
                ('subject_id', '=', line.subject_id.id),
            ], limit=1)
            if paper:
                passing = paper.passing_marks
                total   = paper.total_marks
            else:
                total_map = {'internal': 30, 'external': 70, 'practical': 50}
                total     = total_map.get(exam.exam_type, 30)
                passing   = total * 0.4

            # FIX: round to 1 decimal
            new_marks = round(round(random.uniform(passing, total) * 2) / 2, 1)
            line.marks_obtained = new_marks
            fixed += 1

        Final = self.env['exam.final.result']
        Exam  = self.env['college.exam']
        total_created = 0

        Final.search([]).unlink()

        all_exams = Exam.search([])
        processed = set()

        for exam in all_exams:
            key = (exam.department_id.id, exam.semester, exam.academic_year or '')
            if key in processed:
                continue
            processed.add(key)

            group_exams = Exam.search([
                ('department_id', '=', exam.department_id.id),
                ('semester',      '=', exam.semester),
                ('academic_year', '=', exam.academic_year),
            ])

            result_exists = self.search([('exam_id', 'in', group_exams.ids)], limit=1)
            if not result_exists:
                continue

            lines = self.env['exam.result.line'].search([
                ('result_id.exam_id', 'in', group_exams.ids)
            ])

            results = {}
            for line in lines:
                if not line.student_id or not line.subject_id:
                    continue
                merge_key = (line.student_id.id, line.subject_id.name)
                if merge_key not in results:
                    results[merge_key] = {
                        'exam_id':         group_exams[0].id,
                        'student_id':      line.student_id.id,
                        'subject_id':      line.subject_id.id,
                        'internal_marks':  0,
                        'external_marks':  0,
                        'practical_marks': 0,
                    }
                etype = line.result_id.exam_id.exam_type
                marks = line.marks_obtained or 0
                if etype == 'internal':
                    results[merge_key]['internal_marks'] = marks
                elif etype == 'external':
                    results[merge_key]['external_marks'] = marks
                elif etype == 'practical':
                    results[merge_key]['practical_marks'] = marks

            for vals in results.values():
                try:
                    Final.create(vals)
                    total_created += 1
                except Exception:
                    pass

        all_final = Final.search([])
        all_final._compute_field_value(Final._fields['semester'])

        self.env['exam.student.semester'].search([]).unlink()
        created_s, updated_s = self.env['exam.student.semester'].generate_for_all_students()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Fix Complete',
                'message': f'Fixed {fixed} failing mark(s). Regenerated {total_created} final results and {created_s} semester summaries.',
                'type': 'success',
                'sticky': True,
            }
        }

    def generate_rank(self):
        results = self.search([('exam_id', '=', self.exam_id.id)], order="percentage desc")
        for rank, rec in enumerate(results, 1):
            rec.rank = rank

    @api.model
    def action_fix_existing_marks(self):
        """
        Server action: rounds ALL existing exam.result.line marks_obtained
        to the nearest 0.5 (e.g. 14.7 → 14.5, 16.1 → 16.0, 26.9 → 27.0).
        After fixing, regenerates final results and semester summaries.
        """
        ResultLine = self.env['exam.result.line']
        all_lines = ResultLine.search([])
        fixed = 0

        for line in all_lines:
            # Round to nearest 0.5: multiply by 2, round to int, divide by 2
            rounded = round(line.marks_obtained * 2) / 2
            if rounded != line.marks_obtained:
                # Use direct SQL to bypass any constrains that could block batch updates
                self.env.cr.execute(
                    "UPDATE exam_result_line SET marks_obtained = %s WHERE id = %s",
                    (rounded, line.id)
                )
                fixed += 1

        # Invalidate cache so computed fields (status, percentage) recompute
        ResultLine.invalidate_model(['marks_obtained', 'status', 'percentage'])

        # Trigger recompute of stored computed fields
        all_lines._compute_status()
        all_lines._compute_percentage()

        # Regenerate final results from the corrected lines
        Final = self.env['exam.final.result']
        Exam  = self.env['college.exam']
        total_created = 0

        Final.search([]).unlink()

        all_exams = Exam.search([])
        processed = set()

        for exam in all_exams:
            key = (exam.department_id.id, exam.semester, exam.academic_year or '')
            if key in processed:
                continue
            processed.add(key)

            group_exams = Exam.search([
                ('department_id', '=', exam.department_id.id),
                ('semester',      '=', exam.semester),
                ('academic_year', '=', exam.academic_year),
            ])

            result_exists = self.search([('exam_id', 'in', group_exams.ids)], limit=1)
            if not result_exists:
                continue

            lines = ResultLine.search([('result_id.exam_id', 'in', group_exams.ids)])

            results = {}
            for line in lines:
                if not line.student_id or not line.subject_id:
                    continue
                merge_key = (line.student_id.id, line.subject_id.name)
                if merge_key not in results:
                    results[merge_key] = {
                        'exam_id':         group_exams[0].id,
                        'student_id':      line.student_id.id,
                        'subject_id':      line.subject_id.id,
                        'internal_marks':  0,
                        'external_marks':  0,
                        'practical_marks': 0,
                    }
                etype = line.result_id.exam_id.exam_type
                marks = line.marks_obtained or 0
                if etype == 'internal':
                    results[merge_key]['internal_marks'] = marks
                elif etype == 'external':
                    results[merge_key]['external_marks'] = marks
                elif etype == 'practical':
                    results[merge_key]['practical_marks'] = marks

            for vals in results.values():
                try:
                    Final.create(vals)
                    total_created += 1
                except Exception:
                    pass

        # Recompute semester field on final results
        all_final = Final.search([])
        if all_final:
            all_final._compute_field_value(Final._fields['semester'])

        # Regenerate semester summaries
        self.env['exam.student.semester'].search([]).unlink()
        created_s, updated_s = self.env['exam.student.semester'].generate_for_all_students()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Marks Fixed',
                'message': (
                    f'{fixed} mark(s) rounded to nearest 0.5. '
                    f'{total_created} final results regenerated. '
                    f'{created_s} semester summaries updated.'
                ),
                'type': 'success',
                'sticky': True,
            }
        }

    @api.constrains('marks_obtained')
    def _check_edit_after_publish(self):
        for rec in self:
            if rec.exam_id.state == 'published':
                raise ValidationError("Cannot modify marks after result is published.")

    @api.depends('exam_id')
    def _compute_total_marks(self):
        for rec in self:
            paper = self.env['exam.paper'].search([
                ('exam_id', '=', rec.exam_id.id), ('subject_id', '=', rec.subject_id.id)
            ], limit=1)
            rec.total_marks = paper.total_marks if paper else 0

    @api.depends('marks_obtained', 'total_marks')
    def _compute_percentage(self):
        for rec in self:
            rec.percentage = (rec.marks_obtained / rec.total_marks * 100) if rec.total_marks else 0

    @api.depends('percentage')
    def _compute_grade(self):
        for rec in self:
            p = rec.percentage
            rec.grade = 'A+' if p >= 90 else 'A' if p >= 75 else 'B' if p >= 60 else 'C' if p >= 40 else 'F'

    @api.depends('marks_obtained', 'exam_id')
    def _compute_result(self):
        for rec in self:
            paper = self.env['exam.paper'].search([
                ('exam_id', '=', rec.exam_id.id), ('subject_id', '=', rec.subject_id.id)
            ], limit=1)
            rec.result_status = 'fail' if (paper and rec.marks_obtained < paper.passing_marks) else 'pass'

    @api.depends('grade')
    def _compute_grade_points(self):
        gp_map = {'A+': 10, 'A': 9, 'B': 8, 'C': 6}
        for rec in self:
            rec.grade_points = gp_map.get(rec.grade, 0)

    @api.depends('exam_id')
    def _compute_available_subjects(self):
        for rec in self:
            if not rec.exam_id:
                rec.available_subject_ids = False
                continue
            rec.available_subject_ids = self.env['exam.timetable'].search(
                [('exam_id', '=', rec.exam_id.id)]
            ).mapped('subject_id')

    @api.depends('result_line_ids.marks_obtained')
    def _compute_gpa(self):
        for rec in self:
            total_credit = total_points = 0
            for line in rec.result_line_ids:
                if not line.subject_id:
                    continue
                credit = line.subject_id.credit_points or 0
                total_credit += credit
                total_points += credit * rec.grade_points
            rec.gpa = total_points / total_credit if total_credit else 0


class ExamResultLine(models.Model):
    _name = 'exam.result.line'
    _description = 'Exam Result Line'
    _order = "student_id, subject_id"

    result_id  = fields.Many2one('exam.result', string="Result", required=True, ondelete='cascade')
    student_id = fields.Many2one('student.student', string="Student", required=True)
    pen_number = fields.Char(related="student_id.pen_number", string="PEN Number", store=True)
    status     = fields.Selection([('pass', 'Pass'), ('fail', 'Fail')], compute="_compute_status", store=True)

    # FIX 1: subject_id as proper Many2one with domain filtered to exam's subjects only
    subject_id = fields.Many2one(
        'student.subject',
        string="Subject",
        domain="[('id', 'in', parent.available_subject_ids)]",
        options="{'no_create': True}"
    )

    # FIX 2: marks as Float with digits=(6,1) → shows 15 or 15.5, never 15.75
    marks_obtained = fields.Float(
        string="Marks Obtained",
        digits=(6, 1),
        default=0.0
    )
    total_marks = fields.Float(
        string="Total Marks",
        compute="_compute_total_marks",
        store=True,
        digits=(6, 1)
    )
    percentage = fields.Float(
        string="Percentage",
        compute="_compute_percentage",
        store=True,
        digits=(5, 1)
    )

    # FIX 3: Validation — marks must be .0 or .5 only, cannot exceed total, cannot be negative
    @api.constrains('marks_obtained', 'total_marks')
    def _validate_marks(self):
        for rec in self:
            if rec.marks_obtained < 0:
                raise ValidationError(
                    f"Marks obtained cannot be negative for {rec.student_id.name} — {rec.subject_id.name}."
                )
            if rec.total_marks > 0 and rec.marks_obtained > rec.total_marks:
                raise ValidationError(
                    f"Marks obtained ({rec.marks_obtained}) cannot exceed "
                    f"total marks ({rec.total_marks}) for {rec.student_id.name} — {rec.subject_id.name}."
                )
            # FIX: Only allow .0 or .5 decimal values (e.g. 15, 15.5 — not 15.1, 15.7)
            # Check: marks × 2 must be a whole number
            doubled = rec.marks_obtained * 2
            if abs(doubled - round(doubled)) > 0.001:
                raise ValidationError(
                    f"Marks must be in steps of 0.5 (e.g. 15, 15.5, 16, 16.5).\n"
                    f"Invalid value: {rec.marks_obtained} for {rec.student_id.name} — {rec.subject_id.name}."
                )

    @api.depends('marks_obtained', 'total_marks')
    def _compute_status(self):
        for rec in self:
            rec.status = 'pass' if rec.marks_obtained >= (rec.total_marks * 0.4) else 'fail'

    # FIX 4: Removed the broken create() that was accidentally assigning wrong subjects
    # FIX 5: Removed the broken write() that was overwriting ALL lines with same subject_id

    @api.depends('subject_id', 'result_id', 'result_id.exam_id')
    def _compute_total_marks(self):
        for rec in self:
            exam = rec.result_id.exam_id if rec.result_id else False
            if not rec.subject_id or not exam:
                rec.total_marks = 0
                continue
            paper = self.env['exam.paper'].search([
                ('exam_id', '=', exam.id), ('subject_id', '=', rec.subject_id.id)
            ], limit=1)
            if paper:
                rec.total_marks = paper.total_marks
            else:
                rec.total_marks = {'internal': 30, 'external': 70, 'practical': 50}.get(exam.exam_type, 30)

    @api.depends('marks_obtained', 'total_marks')
    def _compute_percentage(self):
        for rec in self:
            rec.percentage = (rec.marks_obtained / rec.total_marks * 100) if rec.total_marks else 0


class FinalResult(models.Model):
    _name = 'exam.final.result'
    _description = 'Final Result'
    _order = "student_id, semester, subject_id"

    exam_id       = fields.Many2one('college.exam', ondelete='cascade')
    student_id    = fields.Many2one('student.student', required=True)
    subject_id    = fields.Many2one('student.subject', required=True)
    department_id = fields.Many2one(
        'school.department',
        related='exam_id.department_id',
        store=True, string="Department"
    )
    semester = fields.Selection([
        ('1','Sem 1'),('2','Sem 2'),('3','Sem 3'),('4','Sem 4'),
        ('5','Sem 5'),('6','Sem 6'),('7','Sem 7'),('8','Sem 8'),
    ], related='exam_id.semester', store=True, string="Semester")

    internal_marks  = fields.Float(string="Internal (30)")
    external_marks  = fields.Float(string="External (70)")
    practical_marks = fields.Float(string="Practical (50)")

    final_marks  = fields.Float(compute="_compute_final", store=True, string="Total Marks")
    max_marks    = fields.Float(compute="_compute_final", store=True, string="Max Marks")
    percentage   = fields.Float(compute="_compute_percentage", store=True, string="Percentage (%)")
    grade        = fields.Char(compute="_compute_grade", store=True)
    grade_points = fields.Float(compute="_compute_grade_points", store=True, string="Grade Points")
    credits      = fields.Float(compute="_compute_credits", store=True, string="Credits")
    status       = fields.Selection(
        [('pass','Pass'),('fail','Fail')],
        compute="_compute_status", store=True
    )
    sgpa = fields.Float(compute="_compute_sgpa", store=False, string="SGPA")
    cgpa = fields.Float(compute="_compute_cgpa", store=False, string="CGPA")

    @api.constrains('internal_marks', 'external_marks', 'practical_marks')
    def _check_final_marks(self):
        for rec in self:
            if rec.internal_marks < 0:
                raise ValidationError("Internal Marks cannot be negative.")
            if rec.internal_marks > 30:
                raise ValidationError("Internal Marks cannot exceed 30.")
            if rec.external_marks < 0:
                raise ValidationError("External Marks cannot be negative.")
            if rec.external_marks > 70:
                raise ValidationError("External Marks cannot exceed 70.")
            if rec.practical_marks < 0:
                raise ValidationError("Practical Marks cannot be negative.")
            if rec.practical_marks > 50:
                raise ValidationError("Practical Marks cannot exceed 50.")

    @api.depends('internal_marks', 'external_marks', 'practical_marks')
    def _compute_final(self):
        for rec in self:
            rec.final_marks = rec.internal_marks + rec.external_marks + rec.practical_marks
            rec.max_marks = 150.0

    @api.depends('final_marks', 'max_marks')
    def _compute_percentage(self):
        for rec in self:
            rec.percentage = (rec.final_marks / rec.max_marks * 100) if rec.max_marks else 0

    @api.depends('percentage')
    def _compute_grade(self):
        for rec in self:
            p = rec.percentage
            if p >= 90:   rec.grade = 'O'
            elif p >= 75: rec.grade = 'A+'
            elif p >= 60: rec.grade = 'A'
            elif p >= 50: rec.grade = 'B+'
            elif p >= 40: rec.grade = 'B'
            else:         rec.grade = 'F'

    @api.depends('grade')
    def _compute_grade_points(self):
        gp = {'O': 10, 'A+': 9, 'A': 8, 'B+': 7, 'B': 6, 'F': 0}
        for rec in self:
            rec.grade_points = gp.get(rec.grade, 0)

    @api.depends('subject_id')
    def _compute_credits(self):
        for rec in self:
            rec.credits = rec.subject_id.credits or rec.subject_id.credit_points or 4.0

    @api.depends('percentage')
    def _compute_status(self):
        for rec in self:
            rec.status = 'pass' if rec.percentage >= 40 else 'fail'

    def _compute_sgpa(self):
        for rec in self:
            sem_records = self.search([
                ('student_id', '=', rec.student_id.id),
                ('semester', '=', rec.semester),
            ])
            total_credits = sum(r.credits for r in sem_records)
            weighted = sum(r.grade_points * r.credits for r in sem_records)
            rec.sgpa = round(weighted / total_credits, 2) if total_credits else 0.0

    def _compute_cgpa(self):
        for rec in self:
            try:
                sem_int = int(rec.semester) if rec.semester else 0
            except (TypeError, ValueError):
                sem_int = 0
            cum_sems = [str(i) for i in range(1, sem_int + 1)]
            cum_records = self.search([
                ('student_id', '=', rec.student_id.id),
                ('semester',   'in', cum_sems),
            ])
            total_credits = sum(r.credits for r in cum_records)
            weighted = sum(r.grade_points * r.credits for r in cum_records)
            rec.cgpa = round(weighted / total_credits, 2) if total_credits else 0.0

    _sql_constraints = [
        ('unique_student_subject_exam',
         'unique(student_id, subject_id, exam_id)',
         'Final result already generated for this student and subject!')
    ]

    def print_marksheet(self):
        return self.env.ref('student_management.action_gtu_marksheet').report_action(self)

    def action_print_student_result(self):
        return self.env.ref('student_management.action_student_result_report').report_action(self)

    def get_result_summary(self):
        self.ensure_one()
        sem_records = self.search([
            ('student_id', '=', self.student_id.id),
            ('semester', '=', self.semester),
        ])
        total_credits = sum(r.credits for r in sem_records)
        weighted_gp   = sum(r.grade_points * r.credits for r in sem_records)
        sgpa = round(weighted_gp / total_credits, 2) if total_credits else 0.0

        all_records  = self.search([('student_id', '=', self.student_id.id)])
        all_credits  = sum(r.credits for r in all_records)
        all_weighted = sum(r.grade_points * r.credits for r in all_records)
        cgpa = round(all_weighted / all_credits, 2) if all_credits else 0.0

        passed  = all(r.status == 'pass' for r in sem_records)
        backlog = sum(1 for r in sem_records if r.status == 'fail')

        return {
            'records': sem_records,
            'sgpa': sgpa,
            'cgpa': cgpa,
            'passed': passed,
            'backlog': backlog,
            'total_credits': total_credits,
        }


class ReportHallTicket(models.AbstractModel):
    _name = 'report.student_management.report_hall_ticket'
    _description = 'Hall Ticket Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        exams = self.env['college.exam'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'college.exam',
            'docs': exams,
            'data': data,
        }


class StudentSemesterResult(models.Model):
    _name = 'exam.student.semester'
    _description = 'Student Semester Result Summary'
    _order = 'student_id, semester'

    student_id  = fields.Many2one('student.student', required=True, ondelete='cascade')
    semester    = fields.Selection([
        ('1','Sem 1'),('2','Sem 2'),('3','Sem 3'),('4','Sem 4'),
        ('5','Sem 5'),('6','Sem 6'),('7','Sem 7'),('8','Sem 8'),
    ], required=True, string="Semester")
    department_id = fields.Many2one(
        'school.department',
        related='student_id.department_id',
        store=True
    )

    total_subjects = fields.Integer(string="Subjects", default=0)
    total_marks    = fields.Float(string="Total Marks", default=0)
    max_marks      = fields.Float(string="Max Marks", default=0)
    percentage     = fields.Float(string="Percentage (%)", default=0, digits=(6, 2))
    sgpa           = fields.Float(string="SGPA", default=0, digits=(6, 2))
    cgpa           = fields.Float(string="CGPA", default=0, digits=(6, 2))
    backlogs       = fields.Integer(string="Backlogs", default=0)
    overall_status = fields.Selection(
        [('pass','Pass'),('fail','Fail')], string="Status", default='pass'
    )

    result_line_ids = fields.Many2many(
        'exam.final.result',
        compute='_compute_result_lines',
        string="Subject Results"
    )

    @api.depends('student_id', 'semester')
    def _compute_result_lines(self):
        for rec in self:
            rec.result_line_ids = self.env['exam.final.result'].search([
                ('student_id', '=', rec.student_id.id),
                ('semester',   '=', rec.semester),
            ])

    _sql_constraints = [
        ('unique_student_semester',
         'unique(student_id, semester)',
         'Summary already exists for this student and semester!')
    ]

    def get_subject_lines(self):
        self.ensure_one()
        return self.env['exam.final.result'].search([
            ('student_id', '=', self.student_id.id),
            ('semester',   '=', self.semester),
        ], order='subject_id')

    @api.model
    def generate_for_all_students(self):
        FinalResult = self.env['exam.final.result']
        created = updated = 0

        all_lines = FinalResult.search([('semester', '!=', False)])
        seen = set()
        combos_list = []
        for line in all_lines:
            key = (line.student_id.id, line.semester)
            if key not in seen and line.student_id and line.semester:
                seen.add(key)
                combos_list.append(key)

        for student_id, semester in combos_list:
            lines = FinalResult.search([
                ('student_id', '=', student_id),
                ('semester',   '=', semester),
            ])
            if not lines:
                continue

            n_subj   = len(lines)
            t_marks  = sum(l.final_marks for l in lines)
            m_marks  = sum(l.max_marks   for l in lines)
            pct      = round(t_marks / m_marks * 100, 2) if m_marks else 0
            backlogs = sum(1 for l in lines if l.status == 'fail')
            status   = 'pass' if backlogs == 0 else 'fail'

            t_cr = sum(l.credits for l in lines)
            w_gp = sum(l.grade_points * l.credits for l in lines)
            sgpa = round(w_gp / t_cr, 2) if t_cr else 0.0

            try:
                sem_int = int(semester)
            except (TypeError, ValueError):
                sem_int = 0
            cum_sems = [str(i) for i in range(1, sem_int + 1)]
            cum_lines = FinalResult.search([
                ('student_id', '=', student_id),
                ('semester',   'in', cum_sems),
            ])
            all_cr  = sum(l.credits     for l in cum_lines)
            all_wgp = sum(l.grade_points * l.credits for l in cum_lines)
            cgpa    = round(all_wgp / all_cr, 2) if all_cr else 0.0

            vals = {
                'student_id':     student_id,
                'semester':       semester,
                'total_subjects': n_subj,
                'total_marks':    t_marks,
                'max_marks':      m_marks,
                'percentage':     pct,
                'sgpa':           sgpa,
                'cgpa':           cgpa,
                'backlogs':       backlogs,
                'overall_status': status,
            }

            existing = self.search([
                ('student_id', '=', student_id),
                ('semester',   '=', semester),
            ], limit=1)
            if existing:
                existing.write(vals)
                updated += 1
            else:
                self.create(vals)
                created += 1

        return created, updated


class ReportStudentSemesterResult(models.AbstractModel):
    _name = 'report.student_management.report_student_semester_result'
    _description = 'Student Semester Result Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['exam.student.semester'].browse(docids)
        return {
            'doc_ids': docids,
            'doc_model': 'exam.student.semester',
            'docs': docs,
            'data': data,
        }