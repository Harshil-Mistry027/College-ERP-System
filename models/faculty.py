from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
import re
from datetime import date, datetime, timedelta
import random
import qrcode
import base64
from io import BytesIO


class Faculty(models.Model):
    _name = 'school.faculty'
    _description = 'Faculty'
    _rec_name = 'name'

    name = fields.Char(string="Faculty Name", required=True)
    faculty_id = fields.Char(string="Faculty ID", readonly=True, copy=False)
    image_1920 = fields.Image(string="Photo")
    qualification = fields.Char(string="Qualification")
    experience_years = fields.Integer(string="Experience (Years)")
    salary = fields.Float(string="Salary")

    email = fields.Char(required=True)
    phone = fields.Char()

    present_days = fields.Integer(
        string="Present Days",
        compute="_compute_attendance_summary"
    )

    absent_days = fields.Integer(
        string="Absent Days",
        compute="_compute_attendance_summary"
    )

    total_days = fields.Integer(
        string="Total Days",
        compute="_compute_attendance_summary"
    )

    barcode = fields.Char(
        string="Faculty Barcode",
        readonly=True,
        copy=False,
        index=True
    )

    # ── QR CODE: generated from barcode value ─────────────────────────────────
    # Uses the same barcode ID as content so existing scan logic works unchanged
    qr_code = fields.Binary(
        string="Faculty QR Code",
        compute="_compute_qr_code",
        store=True,
        attachment=True
    )

    faculty_type = fields.Selection([
        ('permanent', 'Permanent'),
        ('visiting', 'Visiting'),
        ('contract', 'Contract'),
    ], string="Faculty Type")

    gender = fields.Selection([
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other')
    ])

    department_id = fields.Many2one(
        'school.department',
        string="Department"
    )

    designation = fields.Selection([
        ('assistant', 'Assistant Professor'),
        ('associate', 'Associate Professor'),
        ('hod', 'Head of Department')
    ])

    joining_date = fields.Date(string="Joining Date")

    status = fields.Selection([
        ('active', 'Active'),
        ('inactive', 'Inactive')
    ], default='active')

    is_available = fields.Boolean(
        string="Available",
        default=True,
        help="Unchecked if faculty is absent"
    )

    assigned_subject_ids = fields.Many2many(
        'student.subject',
        'faculty_subject_rel',
        'faculty_id',
        'subject_id',
        string="Assigned Subjects"
    )

    subject_count = fields.Integer(
        string="Subjects",
        compute="_compute_subject_count"
    )

    lecture_count = fields.Integer(
        string="Lectures Per Week",
        compute="_compute_faculty_stats"
    )

    attendance_percentage = fields.Float(
        string="Attendance %",
        compute="_compute_faculty_stats"
    )

    user_id = fields.Many2one(
        'res.users',
        string='Related User',
        readonly=True,
        ondelete='set null'
    )

    attendance_ids = fields.One2many(
        'faculty.attendance',
        'faculty_id',
        string="Attendance"
    )

    attendance_count = fields.Integer(
        string="Attendance Count",
        compute="_compute_attendance_count",
        store=False
    )

    parent_id = fields.Many2one(
        'school.faculty',
        string="Manager / HOD"
    )

    child_ids = fields.One2many(
        'school.faculty',
        'parent_id',
        string="Subordinates"
    )

    # ── COMPUTE QR CODE from barcode value ────────────────────────────────────
    @api.depends('barcode')
    def _compute_qr_code(self):
        for rec in self:
            if not rec.barcode:
                rec.qr_code = False
                continue
            try:
                qr = qrcode.QRCode(
                    version=1,
                    error_correction=qrcode.constants.ERROR_CORRECT_H,
                    box_size=10,
                    border=4,
                )
                qr.add_data(rec.barcode)
                qr.make(fit=True)
                img = qr.make_image(fill_color="black", back_color="white")
                buffer = BytesIO()
                img.save(buffer, format='PNG')
                rec.qr_code = base64.b64encode(buffer.getvalue()).decode()
            except Exception:
                rec.qr_code = False

    @api.depends()
    def _compute_attendance_summary(self):
        today = date.today()
        start_month = today.replace(day=1)

        for faculty in self:
            attendances = self.env['faculty.attendance'].search([
                ('faculty_id', '=', faculty.id),
                ('date', '>=', start_month),
                ('date', '<=', today)
            ])
            faculty.present_days = len(attendances)
            faculty.total_days = today.day
            faculty.absent_days = faculty.total_days - faculty.present_days

    def action_view_attendance(self):
        return {
            'name': 'Faculty Attendance',
            'type': 'ir.actions.act_window',
            'res_model': 'faculty.attendance',
            'view_mode': 'list,calendar,form',
            'search_view_id': self.env.ref(
                'student_management.view_faculty_attendance_search'
            ).id,
            'domain': [('faculty_id', '=', self.id)],
            'context': {'default_faculty_id': self.id},
        }

    def _compute_attendance_count(self):
        for rec in self:
            rec.attendance_count = len(rec.attendance_ids)

    def action_generate_barcode(self):
        for rec in self:
            if not rec.barcode:
                rec.barcode = self.env['ir.sequence'].next_by_code('faculty.barcode')

    @api.model
    def create(self, vals):
        if not vals.get('faculty_id'):
            vals['faculty_id'] = self.env['ir.sequence'].next_by_code('school.faculty') or _('New')
        if not vals.get('barcode'):
            vals['barcode'] = self.env['ir.sequence'].next_by_code('faculty.barcode') or '/'
        return super(Faculty, self).create(vals)

    def action_download_nfc_card(self):
        return self.env.ref('student_management.action_faculty_nfc_card').report_action(self)

    _sql_constraints = [
        ('faculty_id_unique', 'unique(faculty_id)', 'Faculty ID must be unique!')
    ]

    @api.constrains('name')
    def _check_faculty_name(self):
        for rec in self:
            if not rec.name or not rec.name.strip():
                raise ValidationError("Faculty Name is required.")
            if len(rec.name.strip()) < 2:
                raise ValidationError("Faculty Name must be at least 2 characters.")
            if not re.match(r"^[A-Za-z\s\.\'\-]+$", rec.name.strip()):
                raise ValidationError("Faculty Name can only contain letters, spaces, dots, apostrophes, and hyphens.")

    @api.constrains('phone')
    def _check_phone_number(self):
        for rec in self:
            if rec.phone:
                digits = re.sub(r'[\s\-\+\(\)]', '', rec.phone)
                if not digits.isdigit():
                    raise ValidationError("Phone number must contain digits only.")
                if len(digits) < 10 or len(digits) > 15:
                    raise ValidationError("Phone number must be between 10 and 15 digits.")

    @api.constrains('email')
    def _check_email_format(self):
        for rec in self:
            if rec.email:
                pattern = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
                if not re.match(pattern, rec.email.strip()):
                    raise ValidationError("Please enter a valid email address (e.g. name@example.com).")

    @api.constrains('email')
    def _check_unique_email(self):
        for rec in self:
            if rec.email:
                existing = self.search([
                    ('email', '=', rec.email),
                    ('id', '!=', rec.id)
                ], limit=1)
                if existing:
                    raise ValidationError("Email must be unique. This email already exists.")

    @api.constrains('experience_years')
    def _check_experience_years(self):
        for rec in self:
            if rec.experience_years < 0:
                raise ValidationError("Experience (Years) cannot be negative.")
            if rec.experience_years > 60:
                raise ValidationError("Experience (Years) seems too high (max 60).")

    @api.constrains('salary')
    def _check_salary(self):
        for rec in self:
            if rec.salary < 0:
                raise ValidationError("Salary cannot be negative.")

    @api.constrains('qualification')
    def _check_qualification(self):
        for rec in self:
            if rec.qualification and len(rec.qualification.strip()) < 2:
                raise ValidationError("Qualification must be at least 2 characters.")

    @api.constrains('joining_date')
    def _check_joining_date(self):
        for rec in self:
            if rec.joining_date and rec.joining_date > date.today():
                raise ValidationError("Joining date cannot be in the future.")

    def _compute_subject_count(self):
        for rec in self:
            rec.subject_count = len(rec.assigned_subject_ids)

    @api.depends('assigned_subject_ids', 'present_days', 'total_days')
    def _compute_faculty_stats(self):
        for rec in self:
            rec.lecture_count = len(rec.assigned_subject_ids) * 4
            if rec.total_days:
                rec.attendance_percentage = (rec.present_days / rec.total_days) * 100
            else:
                rec.attendance_percentage = 0

    def action_view_subjects(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Assigned Subjects',
            'res_model': 'student.subject',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.assigned_subject_ids.ids)],
            'target': 'current',
        }

    def action_create_user_account(self):
        for faculty in self:
            if faculty.user_id:
                raise UserError("User already exists for this faculty")
            if not faculty.email:
                raise UserError("Faculty email is required")

            Users = self.env['res.users']
            existing_user = Users.search([('login', '=', faculty.email)], limit=1)
            if existing_user:
                faculty.user_id = existing_user.id
                raise UserError("User already exists with this email.")

            user = Users.create({
                'name': faculty.name,
                'login': faculty.email,
                'email': faculty.email,
                'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
            })
            faculty.user_id = user.id

            return {
                'type': 'ir.actions.act_window',
                'name': 'Faculty User',
                'res_model': 'res.users',
                'view_mode': 'form',
                'res_id': user.id,
                'target': 'current',
            }

    def action_auto_assign_reports_to(self):
        Faculty = self.env['school.faculty']
        assigned = 0
        skipped = 0

        for faculty in self:
            if faculty.designation == 'hod':
                faculty.parent_id = False
                continue

            if faculty.department_id:
                hod = Faculty.search([
                    ('department_id', '=', faculty.department_id.id),
                    ('designation', '=', 'hod'),
                    ('status', '=', 'active'),
                    ('id', '!=', faculty.id),
                ], limit=1)

                if hod:
                    faculty.parent_id = hod.id
                    assigned += 1
                else:
                    skipped += 1
            else:
                skipped += 1

        return {
            'effect': {
                'fadeout': 'slow',
                'message': f'Reports To assigned: {assigned}, Skipped: {skipped}',
                'type': 'rainbow_man'
            }
        }

    def action_create_users_bulk(self):
        Users = self.env['res.users']
        created = 0
        skipped = 0

        for faculty in self:
            if not faculty.email:
                skipped += 1
                continue

            existing_user = Users.search([('login', '=', faculty.email)], limit=1)
            if existing_user:
                faculty.user_id = existing_user.id
                skipped += 1
                continue

            user = Users.create({
                'name': faculty.name,
                'login': faculty.email,
                'email': faculty.email,
                'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
            })
            faculty.user_id = user.id
            created += 1

        return {
            'effect': {
                'fadeout': 'slow',
                'message': f'Users Created: {created}, Skipped: {skipped}',
                'type': 'rainbow_man'
            }
        }

    # ── REPORT HELPER ─────────────────────────────────────────────────────────
    def get_attendance_by_month(self):
        self.ensure_one()
        all_records = self.attendance_ids.sorted(key=lambda r: r.date)
        month_map = {}
        month_ids = {}

        for att in all_records:
            month_label = att.month
            if month_label not in month_map:
                month_map[month_label] = att.date
                month_ids[month_label] = []
            month_ids[month_label].append(att.id)

        sorted_months = sorted(month_map.keys(), key=lambda m: month_map[m])
        FacultyAttendance = self.env['faculty.attendance']
        result = []
        for month_label in sorted_months:
            records = FacultyAttendance.browse(month_ids[month_label])
            records_sorted = records.sorted(key=lambda r: r.date, reverse=False)
            result.append({'month': month_label, 'records': records_sorted})

        return result

    # ── AUTO GENERATE ATTENDANCE ──────────────────────────────────────────────
    def action_generate_attendance_bulk(self):
        FacultyAttendance = self.env['faculty.attendance']
        today = date.today()
        start_date = (today.replace(day=1) - timedelta(days=60)).replace(day=1)

        checkin_slots = [
            (9, 0), (9, 15), (9, 30), (9, 45),
            (10, 0), (10, 15), (10, 30),
        ]
        checkout_offsets = [4, 4, 4, 5, 5, 5, 6]
        total_created = 0
        total_deleted = 0

        for faculty in self:
            old_records = FacultyAttendance.search([('faculty_id', '=', faculty.id)])
            total_deleted += len(old_records)
            old_records.unlink()

            current = start_date
            while current <= today:
                if current.weekday() >= 5:
                    current += timedelta(days=1)
                    continue
                if random.random() < 0.15:
                    current += timedelta(days=1)
                    continue

                ci_h, ci_m = random.choice(checkin_slots)
                ci_s = random.randint(0, 59)
                checkin_dt = datetime(current.year, current.month, current.day, ci_h, ci_m, ci_s)
                co_offset_h = random.choice(checkout_offsets)
                co_offset_m = random.randint(0, 45)
                checkout_dt = checkin_dt + timedelta(hours=co_offset_h, minutes=co_offset_m)

                FacultyAttendance.create({
                    'faculty_id': faculty.id,
                    'date':       current,
                    'check_in':   checkin_dt,
                    'check_out':  checkout_dt,
                })
                total_created += 1
                current += timedelta(days=1)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Attendance Generated',
                'message': (
                    f'{total_created} attendance record(s) created for '
                    f'{len(self)} faculty member(s). '
                    f'{total_deleted} old record(s) deleted.'
                ),
                'type': 'success',
                'sticky': False,
            }
        }