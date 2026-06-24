from odoo import models, fields, api
from datetime import datetime


class FacultyAttendance(models.Model):
    _name = 'faculty.attendance'
    _description = 'Faculty Attendance'
    _order = 'date desc'

    faculty_id = fields.Many2one('school.faculty', string="Faculty", required=True)
    date = fields.Date(default=fields.Date.today, required=True)

    check_in = fields.Datetime(string="Check In")
    check_out = fields.Datetime(string="Check Out")
    month = fields.Char(string="Month", compute="_compute_month", store=True)

    state = fields.Selection([
        ('check_in', 'Checked In'),
        ('check_out', 'Checked Out')
    ], default='check_in')

    @api.depends('date')
    def _compute_month(self):
        for rec in self:
            if rec.date:
                rec.month = rec.date.strftime("%B %Y")