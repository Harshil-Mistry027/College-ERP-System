from odoo import models, fields, api
from odoo.exceptions import ValidationError


class StudentAttendanceTable(models.Model):
    _name = 'student.attendance.table'
    _description = 'Attendance Table'
    _rec_name = 'display_name'

    attendance_line_ids = fields.One2many(
        'student.attendance.line',
        'attendance_table_id',
        string='Attendance Lines'
    )

    subject_id = fields.Many2one(
        'student.subject',
        string="Subject",
        required=True
    )

    faculty_id = fields.Many2one(
        'school.faculty',
        string='Faculty',
        required=True
    )

    class_id = fields.Many2one(
        'student.class',
        string='Class',
        required=True,
        domain="[('id', 'in', available_class_ids)]"
    )

    available_class_ids = fields.Many2many(
        'student.class',
        compute='_compute_available_classes',
        store=False
    )

    date = fields.Date(
        string='Date',
        required=True,
        default=fields.Date.today
    )

    state = fields.Selection(
        [('draft', 'Draft'), ('done', 'Done')],
        default='draft'
    )

    # ── FIX: semester is now computed from subject_id first, then class_id ──
    # This ensures Sem 2/4/6/8 subjects get the correct semester stored,
    # not the class's semester (which may differ).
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
       compute='_compute_semester',
       store=True,
       readonly=False)   # readonly=False allows manual override & programmatic set

    @api.depends('subject_id', 'subject_id.semester', 'class_id', 'class_id.semester')
    def _compute_semester(self):
        for rec in self:
            # Priority 1: subject's own semester — most reliable
            # e.g. IT201 (Data Structures) always = Semester 2
            if rec.subject_id and rec.subject_id.semester:
                rec.semester = rec.subject_id.semester
            # Priority 2: class semester — fallback
            elif rec.class_id and rec.class_id.semester:
                rec.semester = rec.class_id.semester
            else:
                rec.semester = False

    display_name = fields.Char(
        compute='_compute_display_name',
        store=True
    )

    def action_done(self):
        for rec in self:
            timetable = self.env['school.timetable'].search([
                ('class_id', '=', rec.class_id.id),
                ('faculty_id', '=', rec.faculty_id.id),
            ], limit=1)

            for line in rec.attendance_line_ids:
                status = line.status if line.status else 'absent'
                self.env['student.attendance'].create({
                    'student_id': line.student_id.id,
                    'class_id': rec.class_id.id,
                    'faculty_id': rec.faculty_id.id,
                    'date': rec.date,
                    'status': status,
                    'timetable_id': timetable.id if timetable else False,
                })

            rec.state = 'done'

    def action_reset_draft(self):
        self.state = 'draft'

    @api.depends('faculty_id')
    def _compute_available_classes(self):
        for rec in self:
            if rec.faculty_id:
                timetable = self.env['school.timetable'].search([
                    ('faculty_id', '=', rec.faculty_id.id)
                ])
                rec.available_class_ids = timetable.mapped('class_id')
            else:
                rec.available_class_ids = False

    @api.onchange('faculty_id')
    def _onchange_faculty_id(self):
        self.class_id = False
        self.attendance_line_ids = [(5, 0, 0)]

    @api.onchange('class_id')
    def _onchange_class_id(self):
        if not self.class_id:
            self.attendance_line_ids = [(5, 0, 0)]
            return

        students = self.env['student.student'].search([
            ('class_id', '=', self.class_id.id)
        ])

        lines = [(5, 0, 0)]
        for student in students:
            lines.append((0, 0, {
                'student_id': student.id,
                'status': 'absent',
            }))
        self.attendance_line_ids = lines

    @api.model
    def create(self, vals):
        record = super().create(vals)
        timetable = self.env['school.timetable'].search([
            ('faculty_id', '=', record.faculty_id.id),
            ('class_id', '=', record.class_id.id)
        ])
        if not timetable:
            raise ValidationError(
                "This faculty is not assigned to the selected class."
            )
        return record

    @api.depends('class_id', 'date', 'subject_id')
    def _compute_display_name(self):
        for rec in self:
            parts = []
            if rec.class_id:
                parts.append(rec.class_id.name)
            if rec.subject_id:
                parts.append(rec.subject_id.name)
            if rec.date:
                parts.append(str(rec.date))
            rec.display_name = ' - '.join(parts) if parts else 'Attendance'

    def action_mark_all(self):
        self.attendance_line_ids.filtered(lambda l: l.student_id).write({'status': 'present'})

    def action_unmark_all(self):
        self.attendance_line_ids.filtered(lambda l: l.student_id).write({'status': 'absent'})

    _sql_constraints = [
        (
            'unique_class_subject_date',
            'unique(class_id, subject_id, date)',
            'Attendance for this subject has already been marked for this class on this date.'
        )
    ]