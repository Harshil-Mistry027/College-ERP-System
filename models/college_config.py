from odoo import models, fields, api
from odoo.exceptions import ValidationError
import re


class CollegeConfiguration(models.TransientModel):
    """
    College ERP System-wide configuration.
    Uses res.config.settings pattern (TransientModel) so settings
    are stored as ir.config_parameter values and can be read anywhere.
    """
    _name = 'college.config.settings'
    _description = 'College ERP Configuration'
    _rec_name = 'academic_year'

    # ── ACADEMIC SETTINGS ────────────────────────────────────────
    academic_year = fields.Char(
        string="Current Academic Year",
        default="2025-2026",
        help="e.g. 2025-2026"
    )

    current_semester = fields.Selection([
        ('1', 'Semester 1'), ('2', 'Semester 2'),
        ('3', 'Semester 3'), ('4', 'Semester 4'),
        ('5', 'Semester 5'), ('6', 'Semester 6'),
        ('7', 'Semester 7'), ('8', 'Semester 8'),
    ], string="Current Active Semester", default='4')

    max_semesters = fields.Integer(
        string="Total Semesters",
        default=8,
        help="Maximum number of semesters in the program"
    )

    program_duration_years = fields.Integer(
        string="Program Duration (Years)",
        default=4
    )

    institution_name = fields.Char(
        string="Institution Name",
        default="My College"
    )

    institution_phone = fields.Char(
        string="Institution Phone",
        default="9512900457"
    )

    institution_email = fields.Char(
        string="Institution Email",
        default="info@collegeerp.ac.in"
    )

    # ── FEE CONFIGURATION ────────────────────────────────────────
    tuition_fee = fields.Float(
        string="Tuition Fee (per semester)",
        default=25000.0
    )

    exam_fee = fields.Float(
        string="Examination Fee (per semester)",
        default=3000.0
    )

    library_fee = fields.Float(
        string="Library Fee (per semester)",
        default=1500.0
    )

    lab_fee = fields.Float(
        string="Laboratory Fee (per semester)",
        default=2000.0
    )

    development_fee = fields.Float(
        string="Development Fee (per semester)",
        default=5000.0
    )

    late_fee_per_day = fields.Float(
        string="Late Fee (per day)",
        default=50.0
    )

    fee_due_days = fields.Integer(
        string="Fee Due Days (after semester start)",
        default=30,
        help="Number of days after semester start by which fees must be paid"
    )

    default_payment_mode = fields.Selection([
        ('cash', 'Cash'),
        ('upi', 'UPI'),
        ('bank', 'Bank Transfer'),
        ('cheque', 'Cheque'),
        ('card', 'Credit Card'),
    ], string="Default Payment Mode", default='cash')

    # ── ATTENDANCE SETTINGS ───────────────────────────────────────
    min_attendance_pct = fields.Float(
        string="Minimum Attendance Required (%)",
        default=75.0,
        help="Students below this percentage are flagged"
    )

    attendance_warning_pct = fields.Float(
        string="Attendance Warning Threshold (%)",
        default=80.0,
        help="Students below this percentage receive a warning"
    )

    working_days_per_week = fields.Integer(
        string="Working Days per Week",
        default=5,
        help="Typically 5 (Mon–Fri)"
    )

    working_hours_per_day = fields.Float(
        string="Working Hours per Day",
        default=8.0
    )

    faculty_checkin_time = fields.Float(
        string="Faculty Check-in Time (hour)",
        default=9.0,
        help="Expected check-in hour, e.g. 9.0 = 9:00 AM"
    )

    faculty_checkout_time = fields.Float(
        string="Faculty Check-out Time (hour)",
        default=17.0,
        help="Expected check-out hour, e.g. 17.0 = 5:00 PM"
    )

    auto_mark_absent = fields.Boolean(
        string="Auto-mark Absent",
        default=True,
        help="Automatically mark students/faculty absent if no attendance record"
    )

    # ── EXAM SETTINGS ─────────────────────────────────────────────
    internal_max_marks = fields.Integer(
        string="Internal Exam Max Marks",
        default=30
    )

    external_max_marks = fields.Integer(
        string="External Exam Max Marks",
        default=70
    )

    practical_max_marks = fields.Integer(
        string="Practical Exam Max Marks",
        default=50
    )

    passing_percentage = fields.Float(
        string="Passing Percentage (%)",
        default=40.0,
        help="Minimum percentage to pass an exam"
    )

    internal_passing_marks = fields.Integer(
        string="Internal Passing Marks",
        default=12
    )

    external_passing_marks = fields.Integer(
        string="External Passing Marks",
        default=28
    )

    credit_points_theory = fields.Integer(
        string="Default Credits (Theory)",
        default=4
    )

    credit_points_practical = fields.Integer(
        string="Default Credits (Practical)",
        default=2
    )

    # GTU Grade Scale
    grade_o_min = fields.Float(string="Grade O Minimum (%)", default=85.0)
    grade_a_plus_min = fields.Float(string="Grade A+ Minimum (%)", default=75.0)
    grade_a_min = fields.Float(string="Grade A Minimum (%)", default=65.0)
    grade_b_plus_min = fields.Float(string="Grade B+ Minimum (%)", default=55.0)
    grade_b_min = fields.Float(string="Grade B Minimum (%)", default=45.0)
    # Below grade_b_min = F

    sgpa_scale = fields.Float(
        string="SGPA Scale",
        default=10.0,
        help="Maximum SGPA (typically 10)"
    )

    allow_result_publish = fields.Boolean(
        string="Allow Students to View Results",
        default=True
    )

    allow_hall_ticket_download = fields.Boolean(
        string="Allow Hall Ticket Download",
        default=True
    )

    # ── CONSTRAINTS ───────────────────────────────────────────────
    @api.constrains('institution_name')
    def _check_institution_name(self):
        for rec in self:
            if not rec.institution_name or not rec.institution_name.strip():
                raise ValidationError("Institution Name is required.")
            if len(rec.institution_name.strip()) < 3:
                raise ValidationError("Institution Name must be at least 3 characters.")

    @api.constrains('institution_phone')
    def _check_institution_phone(self):
        for rec in self:
            if rec.institution_phone:
                digits = re.sub(r'[\s\-\+\(\)]', '', rec.institution_phone)
                if not digits.isdigit():
                    raise ValidationError("Institution Phone must contain only digits.")
                if len(digits) < 10 or len(digits) > 15:
                    raise ValidationError("Institution Phone must be between 10 and 15 digits.")

    @api.constrains('institution_email')
    def _check_institution_email(self):
        for rec in self:
            if rec.institution_email:
                if not re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', rec.institution_email.strip()):
                    raise ValidationError("Institution Email is not valid. Example: info@college.ac.in")

    @api.constrains('academic_year')
    def _check_academic_year(self):
        for rec in self:
            if rec.academic_year:
                if not re.match(r'^\d{4}-\d{4}$', rec.academic_year.strip()):
                    raise ValidationError("Academic Year must be in format YYYY-YYYY (e.g. 2025-2026).")
                parts = rec.academic_year.strip().split('-')
                if int(parts[1]) != int(parts[0]) + 1:
                    raise ValidationError("Academic Year end year must be exactly one year after start year.")

    @api.constrains('tuition_fee', 'exam_fee', 'library_fee', 'lab_fee', 'development_fee')
    def _check_fees(self):
        for rec in self:
            for fname, label in [
                ('tuition_fee', 'Tuition Fee'),
                ('exam_fee', 'Exam Fee'),
                ('library_fee', 'Library Fee'),
                ('lab_fee', 'Lab Fee'),
                ('development_fee', 'Development Fee'),
            ]:
                val = getattr(rec, fname)
                if val < 0:
                    raise ValidationError(f"{label} cannot be negative.")

    @api.constrains('max_semesters')
    def _check_max_semesters(self):
        for rec in self:
            if rec.max_semesters < 1 or rec.max_semesters > 12:
                raise ValidationError("Max Semesters must be between 1 and 12.")

    @api.constrains('program_duration_years')
    def _check_program_duration(self):
        for rec in self:
            if rec.program_duration_years < 1 or rec.program_duration_years > 6:
                raise ValidationError("Program Duration must be between 1 and 6 years.")

    @api.constrains('passing_percentage')
    def _check_passing_percentage(self):
        for rec in self:
            if not (0 < rec.passing_percentage <= 100):
                raise ValidationError("Passing Percentage must be between 1 and 100.")

    @api.constrains('min_attendance_pct', 'attendance_warning_pct')
    def _check_attendance_pct(self):
        for rec in self:
            if not (0 <= rec.min_attendance_pct <= 100):
                raise ValidationError("Minimum attendance % must be between 0 and 100.")
            if not (0 <= rec.attendance_warning_pct <= 100):
                raise ValidationError("Warning threshold % must be between 0 and 100.")
            if rec.attendance_warning_pct < rec.min_attendance_pct:
                raise ValidationError("Warning threshold must be >= minimum attendance %.")

    @api.constrains('internal_max_marks', 'external_max_marks')
    def _check_marks(self):
        for rec in self:
            if rec.internal_max_marks <= 0 or rec.external_max_marks <= 0:
                raise ValidationError("Max marks must be greater than 0.")

    # ── ACTIONS ───────────────────────────────────────────────────
    def action_apply_fee_types(self):
        """Update fee.type records with configured amounts."""
        FeeType = self.env['fee.type']
        updates = [
            ('TUI', self.tuition_fee,    'Tuition Fee'),
            ('EXM', self.exam_fee,       'Examination Fee'),
            ('LIB', self.library_fee,    'Library Fee'),
            ('LAB', self.lab_fee,        'Laboratory Fee'),
            ('DEV', self.development_fee,'Development Fee'),
        ]
        updated = 0
        for code, amount, name in updates:
            ft = FeeType.search([('code', '=', code)], limit=1)
            if ft:
                ft.write({'amount': amount})
                updated += 1
            else:
                FeeType.create({'code': code, 'name': name, 'amount': amount, 'category': 'academic'})
                updated += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Fee Types Updated',
                'message': f'{updated} fee type(s) updated with new amounts.',
                'type': 'success',
                'sticky': False,
            }
        }

    def action_apply_to_students(self):
        """Apply current_semester to all students who don't have one set."""
        students = self.env['student.student'].search([
            ('current_semester', '=', False)
        ])
        students.write({'current_semester': self.current_semester})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Applied',
                'message': f'Current semester applied to {len(students)} student(s).',
                'type': 'success',
                'sticky': False,
            }
        }

    @api.model
    def get_config(self):
        """Helper: get the latest config record, or create default."""
        config = self.search([], order='id desc', limit=1)
        if not config:
            config = self.create({})
        return config