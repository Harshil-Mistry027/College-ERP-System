from email.policy import default

from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import datetime, time

class StudentAttendance(models.Model):
    _name = 'student.attendance'
    _description = 'Student Attendance'
    _rec_name = 'student_id'

    student_id = fields.Many2one(
        'student.student',
        string='Student',
        required=True,
        ondelete='cascade'
    )

    class_id = fields.Many2one(
        'student.class',
        string='Class',
        related='student_id.class_id',
        store=True
    )

    year = fields.Selection(related='class_id.year', store=True)
    semester = fields.Selection(related='class_id.semester', store=True)

    faculty_id = fields.Many2one(
        'school.faculty',
        required=True
    )

    timetable_id = fields.Many2one(
        'school.timetable',
        required=True
    )

    subject_id = fields.Many2one(
        'student.subject',
        string='Subject',
        related='timetable_id.subject_id',
        store=True
    )

    date = fields.Date(
        string='Date',
        default=fields.Date.today,
        required=True
    )

    status = fields.Selection(
        [('present', 'Present'), ('absent', 'Absent')],
        string='Status',
        default='present',
        required=True
    )

    time = fields.Float()

    attendance_unit = fields.Integer(
        string="Attendance Unit",
        default=1,
        readonly=True
    )

    is_present = fields.Integer(
        string="Present Unit",
        compute="_compute_is_present",
        store=True
    )

    scan_time = fields.Datetime(
        default=fields.Datetime.now
    )

    @api.depends('status')
    def _compute_is_present(self):
        for rec in self:
            rec.is_present = 1 if rec.status == 'present' else 0


    #Prevent duplicate contents
    _sql_constraints = [
        (
            'unique_attendance',
            'unique(student_id, timetable_id, date)',
            'Attendance already marked for this student on this date!'
        )
    ]