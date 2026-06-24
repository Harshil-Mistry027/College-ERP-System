import re
import uuid
import qrcode
import base64
from io import BytesIO
from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError
from datetime import date
from collections import defaultdict


class StudentSubject(models.Model):
    _name = 'student.subject'
    _description = 'Student Subject'
    _rec_name = 'name'

    name          = fields.Char(string='Subject Name', required=True)
    code          = fields.Char(string='Subject Code', required=True)
    credit_points = fields.Float(string="Credit Points", default=3)
    department_id = fields.Many2one('school.department', string='Department', required=True)
    semester      = fields.Selection([
        ('1','Semester 1'),('2','Semester 2'),('3','Semester 3'),('4','Semester 4'),
        ('5','Semester 5'),('6','Semester 6'),('7','Semester 7'),('8','Semester 8'),
    ], string='Semester', required=True)
    credits        = fields.Integer(string="Credits", default=4)
    subject_type   = fields.Selection([
        ('theory','Theory'),('practical','Practical'),('lab','Lab'),('elective','Elective')
    ], string="Subject Type", default='theory')
    academic_year  = fields.Char(string="Academic Year", required=True, help="Example: 2025-2026")
    class_ids      = fields.Many2many('student.class','class_subject_rel','subject_id','class_id', string="Assigned Classes")
    faculty_ids    = fields.Many2many('school.faculty','faculty_subject_rel2','subject_id','faculty_id', string="Assigned Faculty")
    hours_per_week = fields.Integer(string="Hours Per Week", default=4)
    internal_marks = fields.Integer(string="Internal Marks", default=30)
    external_marks = fields.Integer(string="External Marks", default=70)
    status         = fields.Selection([('active','Active'),('inactive','Inactive')], default='active')
    prerequisite_ids = fields.Many2many('student.subject','subject_prerequisite_rel','subject_id','prerequisite_id', string="Prerequisite Subjects")
    student_count  = fields.Integer(string="Students", compute="_compute_counts")
    faculty_count  = fields.Integer(string="Faculty",  compute="_compute_counts")
    class_count    = fields.Integer(string="Classes",  compute="_compute_counts")

    _sql_constraints = [('unique_subject_code', 'unique(code)', 'Subject Code must be unique!')]

    @api.constrains('name')
    def _check_subject_name(self):
        for rec in self:
            if not rec.name or not rec.name.strip():
                raise ValidationError("Subject Name is required.")
            if len(rec.name.strip()) < 2:
                raise ValidationError("Subject Name must be at least 2 characters.")

    @api.constrains('code')
    def _check_subject_code(self):
        for rec in self:
            if not rec.code or not rec.code.strip():
                raise ValidationError("Subject Code is required.")
            if not re.match(r'^[A-Za-z0-9\-\_]+$', rec.code.strip()):
                raise ValidationError("Subject Code can only contain letters, digits, hyphens, and underscores.")

    @api.constrains('credit_points')
    def _check_credit_points(self):
        for rec in self:
            if rec.credit_points < 0:
                raise ValidationError("Credit Points cannot be negative.")
            if rec.credit_points > 10:
                raise ValidationError("Credit Points cannot exceed 10.")

    @api.constrains('hours_per_week')
    def _check_hours_per_week(self):
        for rec in self:
            if rec.hours_per_week < 0:
                raise ValidationError("Hours Per Week cannot be negative.")
            if rec.hours_per_week > 40:
                raise ValidationError("Hours Per Week cannot exceed 40.")

    @api.constrains('internal_marks', 'external_marks')
    def _check_subject_marks(self):
        for rec in self:
            if rec.internal_marks < 0:
                raise ValidationError("Internal Marks cannot be negative.")
            if rec.external_marks < 0:
                raise ValidationError("External Marks cannot be negative.")
            if rec.internal_marks + rec.external_marks <= 0:
                raise ValidationError("Total of Internal and External Marks must be greater than 0.")

    @api.constrains('academic_year')
    def _check_subject_academic_year(self):
        for rec in self:
            if rec.academic_year:
                if not re.match(r'^\d{4}-\d{4}$', rec.academic_year.strip()):
                    raise ValidationError("Academic Year must be in format YYYY-YYYY (e.g. 2025-2026).")
                parts = rec.academic_year.strip().split('-')
                if int(parts[1]) != int(parts[0]) + 1:
                    raise ValidationError("Academic Year end year must be exactly one year after start year.")

    def _compute_counts(self):
        for rec in self:
            rec.student_count = self.env['student.student'].search_count([
                ('class_id.department_id','=',rec.department_id.id),
                ('class_id.semester','=',rec.semester)
            ])
            rec.faculty_count = len(rec.faculty_ids)
            rec.class_count   = len(rec.class_ids)

    def action_view_students(self):
        return {'type':'ir.actions.act_window','name':'Students','res_model':'student.student',
                'view_mode':'list,form','domain':[('student_ids','in',self.id)]}
    def action_view_faculty(self):
        return {'type':'ir.actions.act_window','name':'Faculty','res_model':'school.faculty',
                'view_mode':'list,form','domain':[('id','in',self.faculty_ids.ids)]}
    def action_view_classes(self):
        return {'type':'ir.actions.act_window','name':'Classes','res_model':'student.class',
                'view_mode':'list,form','domain':[('id','in',self.class_ids.ids)]}

    # ── GENERATE TIMETABLE FROM SUBJECTS ─────────────────────────────────────
    @api.model
    def action_generate_timetable_from_subjects(self):
        import random

        DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
        TIME_SLOTS = [
            (9, 10), (10, 11), (11, 12),
            (12, 13), (13, 14), (14, 15),
            (15, 16), (16, 17),
        ]

        active_ids = self.env.context.get('active_ids', [])
        if active_ids:
            selected = self.browse(active_ids)
        else:
            selected = self.search([])

        active_subjects = selected.filtered(lambda s: s.status == 'active')
        skipped_inactive = len(selected) - len(active_subjects)

        if not active_subjects:
            raise UserError(
                "No active subjects found in your selection.\n"
                "Please select at least one Active subject to generate a timetable."
            )

        from collections import defaultdict
        dept_sem_subjects = defaultdict(list)
        for subj in active_subjects:
            key = (subj.department_id.id, subj.semester)
            dept_sem_subjects[key].append(subj)

        Timetable = self.env['school.timetable']
        total_created = 0
        total_deleted = 0
        classes_processed = set()

        for (dept_id, semester), subjects in dept_sem_subjects.items():

            classes = self.env['student.class'].search([
                ('department_id', '=', dept_id),
                ('semester',      '=', semester),
            ])
            if not classes:
                continue

            dept_faculty = self.env['school.faculty'].search([
                ('department_id', '=', dept_id),
                ('status',        '=', 'active'),
            ])
            if not dept_faculty:
                dept_faculty = self.env['school.faculty'].search(
                    [('status', '=', 'active')], limit=10
                )
            if not dept_faculty:
                continue

            faculty_list = list(dept_faculty)

            for cls in classes:
                if cls.id in classes_processed:
                    continue
                classes_processed.add(cls.id)

                old_tt = Timetable.search([('class_id', '=', cls.id)])
                if old_tt:
                    self.env.cr.execute(
                        "UPDATE student_attendance SET timetable_id = NULL "
                        "WHERE timetable_id IN %s",
                        (tuple(old_tt.ids),)
                    )
                total_deleted += len(old_tt)
                old_tt.unlink()

                slot_idx = 0
                for day in DAYS:
                    daily = subjects[:]
                    random.shuffle(daily)
                    daily = daily[:3]

                    for subj in daily:
                        if slot_idx >= len(TIME_SLOTS):
                            slot_idx = 0
                        start_h, end_h = TIME_SLOTS[slot_idx]
                        slot_idx += 1

                        if subj.faculty_ids:
                            faculty = random.choice(list(subj.faculty_ids))
                        else:
                            faculty = random.choice(faculty_list)

                        Timetable.create({
                            'class_id':   cls.id,
                            'faculty_id': faculty.id,
                            'subject_id': subj.id,
                            'day':        day,
                            'start_time': float(start_h),
                            'end_time':   float(end_h),
                        })
                        total_created += 1

        lines = [
            f"✅ {total_created} timetable entries created.",
            f"🗑️  {total_deleted} old entries deleted.",
            f"📚 {len(active_subjects)} active subject(s) used.",
        ]
        if skipped_inactive:
            lines.append(f"⚠️  {skipped_inactive} inactive subject(s) skipped.")
        if not total_created:
            lines.append("⚠️  No classes found matching the selected subjects' department & semester.")

        return {
            'type': 'ir.actions.client',
            'tag':  'display_notification',
            'params': {
                'title':   'Timetable Generated from Subjects',
                'message': '\n'.join(lines),
                'type':    'success' if total_created else 'warning',
                'sticky':  True,
            }
        }


class StudentClass(models.Model):
    _name = 'student.class'
    _description = 'Student class'

    name          = fields.Char(string='Name', required=True)
    department_id = fields.Many2one('school.department', string="Department", required=True)
    year          = fields.Selection([
        ('1','First Year'),('2','Second Year'),('3','Third Year'),('4','Fourth Year'),
    ], string='Year', required=True)
    semester      = fields.Selection([
        ('1','Semester 1'),('2','Semester 2'),('3','Semester 3'),('4','Semester 4'),
        ('5','Semester 5'),('6','Semester 6'),('7','Semester 7'),('8','Semester 8'),
    ], string='Semester', required=True)
    division      = fields.Char(string='Division', required=True)
    academic_year = fields.Char(string='Academic Year', required=True, help="Example: 2025-2026")
    student_ids   = fields.One2many('student.student','class_id', string="Students")
    student_count = fields.Integer(string="Students", compute="_compute_student_count", store=False)

    def _compute_student_count(self):
        for rec in self:
            rec.student_count = len(rec.student_ids)

    def action_view_students(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Students',
            'res_model': 'student.student',
            'view_mode': 'list,form',
            'domain': [('class_id', '=', self.id)],
            'context': {'default_class_id': self.id},
        }

    @api.constrains('year','semester')
    def _check_year_semester(self):
        for rec in self:
            year_sem_map = {'1':['1','2'],'2':['3','4'],'3':['5','6'],'4':['7','8']}
            if rec.semester not in year_sem_map.get(rec.year, []):
                raise ValidationError("Invalid Semester selected for the chosen Year.")

    @api.constrains('division')
    def _check_division(self):
        for rec in self:
            if not rec.division or not rec.division.strip():
                raise ValidationError("Division is required.")
            if not re.match(r'^[A-Za-z0-9\-\_\s]+$', rec.division.strip()):
                raise ValidationError("Division can only contain letters, digits, spaces, hyphens, and underscores.")

    @api.constrains('academic_year')
    def _check_class_academic_year(self):
        for rec in self:
            if rec.academic_year:
                if not re.match(r'^\d{4}-\d{4}$', rec.academic_year.strip()):
                    raise ValidationError("Academic Year must be in format YYYY-YYYY (e.g. 2025-2026).")
                parts = rec.academic_year.strip().split('-')
                if int(parts[1]) != int(parts[0]) + 1:
                    raise ValidationError("Academic Year end year must be exactly one year after start year.")


class Student(models.Model):
    _name = 'student.student'
    _description = 'Student Info'
    _inherit = ['image.mixin']

    # ── IDENTITY ──────────────────────────────────────────────────
    sequence        = fields.Char(string='Sequence', readonly=True, copy=False, default='New')
    name            = fields.Char(string='Name', required=True)
    student_id      = fields.Char(string='Student ID', required=True)
    pen_number      = fields.Char(string="PEN Number", required=True, copy=False)
    enrollment_no   = fields.Char(string="Enrollment No")
    portal_password = fields.Char(string="Result Password")

    # ── PERSONAL ──────────────────────────────────────────────────
    dob            = fields.Date(string='Date of birth')
    age            = fields.Integer(string='Age', compute='_compute_age')
    gender         = fields.Selection([('female','Female'),('male','Male'),('other','Other')], string='Gender')
    admission_date = fields.Date(string='Admission date')

    # ── CONTACT ───────────────────────────────────────────────────
    email          = fields.Char(string='Email')
    phone          = fields.Char(string='Phone Number')
    address        = fields.Text(string='Address')
    guardian_name  = fields.Char(string='Guardian name')
    guardian_phone = fields.Char(string='Guardian phone')

    # ── ACADEMIC ──────────────────────────────────────────────────
    class_id      = fields.Many2one('student.class', string='Class', required=True)
    department_id = fields.Many2one(
        'school.department', string="Department",
        related='class_id.department_id', store=True, readonly=True
    )
    current_semester = fields.Selection([
        ('1','Semester 1'),('2','Semester 2'),('3','Semester 3'),('4','Semester 4'),
        ('5','Semester 5'),('6','Semester 6'),('7','Semester 7'),('8','Semester 8'),
    ], string="Current Semester")

    filter_semester = fields.Selection([
        ('1','Semester 1'),('2','Semester 2'),('3','Semester 3'),('4','Semester 4'),
        ('5','Semester 5'),('6','Semester 6'),('7','Semester 7'),('8','Semester 8'),
    ], string="View Semester", store=True)

    current_semester_label = fields.Char(
        string="Current Semester Label",
        compute="_compute_current_semester_label",
        store=False
    )

    subjects = fields.Many2many(
        'student.subject', string="Subjects",
        compute="_compute_subjects", store=False
    )

    fee_ids    = fields.One2many('student.fee', 'student_id', string="Fee Records")
    result_ids = fields.One2many('exam.student.semester', 'student_id', string="Results")
    result_line_ids = fields.One2many('exam.result.line', 'student_id', string="Exam Result Lines")

    filtered_fee_ids = fields.One2many(
        'student.fee', 'student_id',
        string="Fee Records (Filtered)",
        compute='_compute_filtered_fees',
        store=False
    )
    filtered_result_ids = fields.One2many(
        'exam.student.semester', 'student_id',
        string="Result Records (Filtered)",
        compute='_compute_filtered_results',
        store=False
    )

    qr_token = fields.Char(string='QR Token', readonly=True, copy=False, index=True,
                            default=lambda self: str(uuid.uuid4()))
    qr_code  = fields.Binary(string="Student QR Code", compute="_compute_qr_code", store=True, attachment=True)
    qr_url   = fields.Char(string="QR URL", compute="_compute_qr_url", store=True)
    nfc_uid  = fields.Char(string="NFC Card UID", readonly=True, copy=False)
    user_id  = fields.Many2one('res.users', string='Related User', ondelete='set null', readonly=True)

    attendance_line_ids   = fields.One2many('student.attendance.line','student_id', string='Attendance Lines')
    attendance_count      = fields.Integer(string='Attendance Count', compute='_compute_attendance_count', store=False)
    attendance_percentage = fields.Float(string='Attendance %', compute='_compute_attendance_percentage', store=False)
    fee_count             = fields.Integer(string="Fees",    compute="_compute_fee_count")
    result_count          = fields.Integer(string="Results", compute="_compute_result_count", store=False)

    _sql_constraints = [
        ('pen_number_unique', 'unique(pen_number)', 'PEN Number must be unique!'),
        ('unique_nfc_uid',    'unique(nfc_uid)',    'NFC UID must be unique!'),
        ('student_id_unique', 'unique(student_id)', 'Student ID must be unique!'),
    ]

    # ── VALIDATIONS ───────────────────────────────────────────────

    @api.constrains('name')
    def _validate_name(self):
        for rec in self:
            if not rec.name or not rec.name.strip():
                raise ValidationError("Student name is required.")
            if len(rec.name.strip()) < 2:
                raise ValidationError("Student name must be at least 2 characters.")
            if not re.match(r"^[A-Za-z\s\.\'\-]+$", rec.name.strip()):
                raise ValidationError("Student name can only contain letters, spaces, dots, apostrophes, and hyphens.")

    @api.constrains('student_id')
    def _validate_student_id(self):
        for rec in self:
            if not rec.student_id or not rec.student_id.strip():
                raise ValidationError("Student ID is required.")

    @api.constrains('email')
    def _validate_email(self):
        email_pattern = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
        for rec in self:
            if rec.email and not re.match(email_pattern, rec.email.strip()):
                raise ValidationError(f"'{rec.email}' is not a valid email address.")

    @api.constrains('phone')
    def _validate_phone(self):
        for rec in self:
            if rec.phone:
                digits = re.sub(r'[\s\-\+\(\)]', '', rec.phone)
                if not digits.isdigit():
                    raise ValidationError("Phone number must contain only digits.")
                if len(digits) < 10 or len(digits) > 15:
                    raise ValidationError("Phone number must be between 10 and 15 digits.")

    @api.constrains('guardian_phone')
    def _validate_guardian_phone(self):
        for rec in self:
            if rec.guardian_phone:
                digits = re.sub(r'[\s\-\+\(\)]', '', rec.guardian_phone)
                if not digits.isdigit():
                    raise ValidationError("Guardian phone must contain only digits.")
                if len(digits) < 10 or len(digits) > 15:
                    raise ValidationError("Guardian phone must be between 10 and 15 digits.")

    @api.constrains('dob')
    def _validate_dob(self):
        for rec in self:
            if rec.dob:
                today = date.today()
                if rec.dob >= today:
                    raise ValidationError("Date of birth must be in the past.")
                age = today.year - rec.dob.year
                if age < 15:
                    raise ValidationError("Student must be at least 15 years old.")
                if age > 40:
                    raise ValidationError("Date of birth seems incorrect (age over 40).")

    @api.constrains('admission_date')
    def _validate_admission_date(self):
        for rec in self:
            if rec.admission_date:
                today = date.today()
                if rec.admission_date > today:
                    raise ValidationError("Admission date cannot be in the future.")
                if rec.dob and rec.admission_date <= rec.dob:
                    raise ValidationError("Admission date must be after date of birth.")

    @api.constrains('pen_number')
    def _validate_pen_number(self):
        for rec in self:
            if not rec.pen_number or not rec.pen_number.strip():
                raise ValidationError("PEN Number is required.")
            if not re.match(r'^\d{12}$', rec.pen_number.strip()):
                raise ValidationError("PEN Number must be exactly 12 digits (e.g. 220840116001).")

    @api.constrains('class_id')
    def _validate_class(self):
        for rec in self:
            if not rec.class_id:
                raise ValidationError("Class is required.")

    @api.constrains('gender')
    def _validate_gender(self):
        for rec in self:
            if not rec.gender:
                raise ValidationError("Please select a gender for the student.")

    # ── CREATE & WRITE ────────────────────────────────────────────

    @api.model
    def create(self, vals):
        if not vals.get('name', '').strip():
            raise ValidationError("Student name is required.")
        if not vals.get('student_id', '').strip():
            raise ValidationError("Student ID is required.")
        if not vals.get('class_id'):
            raise ValidationError("Class is required.")
        if not vals.get('gender'):
            raise ValidationError("Gender is required.")
        if self.env['student.student'].search([('student_id','=',vals.get('student_id'))], limit=1):
            raise ValidationError(f"A student with Student ID '{vals.get('student_id')}' already exists.")

        if vals.get('sequence','New') == 'New':
            seq = self.env['ir.sequence'].next_by_code('student.custom.sequence') or 'New'
            vals['sequence'] = seq
        else:
            seq = vals.get('sequence')

        if not vals.get('nfc_uid') and seq and seq != 'New':
            vals['nfc_uid'] = f"NFC_{seq}"

        if not vals.get('pen_number'):
            sid_num = ''.join(filter(str.isdigit, vals.get('student_id', '')))
            vals['pen_number'] = f"220840116{int(sid_num):03d}" if sid_num else "220840116000"

        return super(Student, self).create(vals)

    def write(self, vals):
        if 'student_id' in vals:
            for student in self:
                if self.env['student.student'].search([
                    ('student_id','=',vals['student_id']),('id','!=',student.id)
                ], limit=1):
                    raise ValidationError(f"A student with Student ID '{vals['student_id']}' already exists.")
        if 'email' in vals and vals['email']:
            for student in self:
                if self.env['student.student'].search([
                    ('email','=',vals['email']),('id','!=',student.id)
                ], limit=1):
                    raise ValidationError(f"A student with email '{vals['email']}' already exists.")
        return super().write(vals)

    # ── COMPUTED ──────────────────────────────────────────────────

    @api.depends('dob')
    def _compute_age(self):
        for rec in self:
            rec.age = (date.today().year - rec.dob.year) if rec.dob else 0

    @api.depends('current_semester')
    def _compute_current_semester_label(self):
        sem_map = {'1':'Semester 1','2':'Semester 2','3':'Semester 3','4':'Semester 4',
                   '5':'Semester 5','6':'Semester 6','7':'Semester 7','8':'Semester 8'}
        for rec in self:
            rec.current_semester_label = sem_map.get(rec.current_semester, '—')

    @api.depends('class_id','filter_semester')
    def _compute_subjects(self):
        for rec in self:
            if not rec.class_id:
                rec.subjects = False
                continue
            sem = rec.filter_semester or rec.class_id.semester
            dept = rec.class_id.department_id.id

            subjects = self.env['student.subject'].search([
                ('department_id', '=', dept),
                ('semester',      '=', sem),
                ('status',        '=', 'active'),
            ])
            rec.subjects = subjects

    @api.depends('fee_ids','fee_ids.installment','filter_semester')
    def _compute_filtered_fees(self):
        for rec in self:
            rec.filtered_fee_ids = rec.fee_ids.filtered(
                lambda f: f.installment == f'sem{rec.filter_semester}'
            ) if rec.filter_semester else rec.fee_ids

    @api.depends('result_ids','result_ids.semester','filter_semester')
    def _compute_filtered_results(self):
        for rec in self:
            rec.filtered_result_ids = rec.result_ids.filtered(
                lambda r: r.semester == rec.filter_semester
            ) if rec.filter_semester else rec.result_ids

    # ── FIX 1: _compute_attendance_percentage ─────────────────────
    # BUG: filtered by l.class_id.semester which is always the student's
    #      CURRENT class semester (e.g. '7'), so Sem 2/4/6 never matched.
    # FIX: use l.semester (stored directly on the attendance line) which
    #      correctly holds the historical semester (2, 4, 6, etc.)
    @api.depends('attendance_line_ids', 'attendance_line_ids.status',
                 'attendance_line_ids.semester', 'filter_semester')
    def _compute_attendance_percentage(self):
        for student in self:
            if not student.filter_semester:
                lines = student.attendance_line_ids
            else:
                lines = student.attendance_line_ids.filtered(
                    lambda l: l.semester == student.filter_semester
                )
            total   = len(lines)
            present = len(lines.filtered(lambda l: l.status == 'present'))
            student.attendance_percentage = (present / total * 100) if total else 0

    # ── FIX 2: _compute_attendance_count ──────────────────────────
    # BUG: COALESCE(sc.semester, sal.semester) always picked sc.semester
    #      (the current class, e.g. '7') because class_id is never NULL.
    # FIX: filter directly on sal.semester which stores the correct value.
    @api.depends('attendance_line_ids', 'attendance_line_ids.semester', 'filter_semester')
    def _compute_attendance_count(self):
        for rec in self:
            if not rec.filter_semester:
                rec.attendance_count = self.env['student.attendance.line'].search_count(
                    [('student_id', '=', rec.id)]
                )
            else:
                self.env.cr.execute("""
                    SELECT COUNT(sal.id)
                    FROM student_attendance_line sal
                    WHERE sal.student_id = %s
                      AND sal.semester = %s
                """, (rec.id, rec.filter_semester))
                result = self.env.cr.fetchone()
                rec.attendance_count = result[0] if result else 0

    def _compute_fee_count(self):
        for rec in self:
            domain = [('student_id','=',rec.id)]
            if rec.filter_semester:
                domain.append(('installment','=',f'sem{rec.filter_semester}'))
            rec.fee_count = self.env['student.fee'].search_count(domain)

    def _compute_result_count(self):
        for rec in self:
            domain = [('student_id','=',rec.id)]
            if rec.filter_semester:
                domain.append(('semester','=',rec.filter_semester))
            rec.result_count = self.env['exam.student.semester'].search_count(domain)

    @api.depends('qr_token')
    def _compute_qr_url(self):
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        for record in self:
            record.qr_url = f"{base_url}/scan/student/{record.qr_token}" if record.qr_token else False

    @api.depends('nfc_uid')
    def _compute_qr_code(self):
        for rec in self:
            if not rec.nfc_uid:
                rec.qr_code = False
                continue
            qr = qrcode.make(rec.nfc_uid)
            buffer = BytesIO()
            qr.save(buffer, format='PNG')
            rec.qr_code = base64.b64encode(buffer.getvalue()).decode()

    # ── ONCHANGE ──────────────────────────────────────────────────

    # ── FIX 3: _onchange_filter_semester ──────────────────────────
    # BUG: COALESCE(sc.semester, sal.semester) always used sc.semester.
    # FIX: query sal.semester directly.
    @api.onchange('filter_semester')
    def _onchange_filter_semester(self):
        for rec in self:
            if rec.filter_semester and rec.id:
                rec.env.cr.execute("""
                    SELECT COUNT(*),
                           SUM(CASE WHEN sal.status = 'present' THEN 1 ELSE 0 END)
                    FROM student_attendance_line sal
                    WHERE sal.student_id = %s
                      AND sal.semester = %s
                """, (rec.id, rec.filter_semester))
                row = rec.env.cr.fetchone()
                total   = int(row[0] or 0)
                present = int(row[1] or 0)
            else:
                all_lines = rec.attendance_line_ids
                total     = len(all_lines)
                present   = len(all_lines.filtered(lambda l: l.status == 'present'))
            rec.attendance_count      = total
            rec.attendance_percentage = round((present / total * 100), 2) if total else 0.0

    # ── SEMESTER STEPPER ──────────────────────────────────────────

    # ── FIX 4: _set_filter_semester ───────────────────────────────
    # BUG: COALESCE(sc.semester, sal.semester) always used sc.semester.
    # FIX: query sal.semester directly.
    def _set_filter_semester(self, sem):
        self.ensure_one()
        self.filter_semester = sem
        if sem:
            self.env.cr.execute("""
                SELECT COUNT(*),
                       SUM(CASE WHEN sal.status = 'present' THEN 1 ELSE 0 END)
                FROM student_attendance_line sal
                WHERE sal.student_id = %s
                  AND sal.semester = %s
            """, (self.id, sem))
            row = self.env.cr.fetchone()
            total   = int(row[0] or 0)
            present = int(row[1] or 0)
        else:
            all_lines = self.attendance_line_ids
            total     = len(all_lines)
            present   = len(all_lines.filtered(lambda l: l.status == 'present'))
        self.attendance_count      = total
        self.attendance_percentage = round((present / total * 100), 2) if total else 0.0
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def set_filter_sem_1(self): return self._set_filter_semester('1')
    def set_filter_sem_2(self): return self._set_filter_semester('2')
    def set_filter_sem_3(self): return self._set_filter_semester('3')
    def set_filter_sem_4(self): return self._set_filter_semester('4')
    def set_filter_sem_5(self): return self._set_filter_semester('5')
    def set_filter_sem_6(self): return self._set_filter_semester('6')
    def set_filter_sem_7(self): return self._set_filter_semester('7')
    def set_filter_sem_8(self): return self._set_filter_semester('8')

    # ── SMART BUTTONS ─────────────────────────────────────────────

    # ── FIX 5: action_open_attendance ─────────────────────────────
    # BUG: COALESCE(sc.semester, sal.semester) always used sc.semester.
    # FIX: query sal.semester directly.
    def action_open_attendance(self):
        self.ensure_one()

        if not self.filter_semester:
            domain = [('student_id', '=', self.id)]
        else:
            self.env.cr.execute("""
                SELECT sal.id
                FROM student_attendance_line sal
                WHERE sal.student_id = %s
                  AND sal.semester = %s
            """, (self.id, self.filter_semester))
            line_ids = [row[0] for row in self.env.cr.fetchall()]
            domain = [('id', 'in', line_ids)]

        return {
            'type': 'ir.actions.act_window',
            'name': f'Attendance — Semester {self.filter_semester or "All"}',
            'res_model': 'student.attendance.line',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {'search_default_group_by_subject': 1},
        }

    def action_view_fees(self):
        self.ensure_one()
        action = self.env.ref('student_management.action_student_fee').read()[0]
        domain = [('student_id','=',self.id)]
        if self.filter_semester:
            domain.append(('installment','=',f'sem{self.filter_semester}'))
        action['domain'] = domain
        action['context'] = dict(self.env.context)
        return action

    def action_view_results(self):
        self.ensure_one()
        domain = [('student_id','=',self.id)]
        if self.filter_semester:
            domain.append(('semester','=',self.filter_semester))
        return {'type':'ir.actions.act_window','name':'Results',
                'res_model':'exam.student.semester','view_mode':'list,form',
                'domain':domain,'context':{'create':False}}

    def action_apply_semester_filter(self):
        for rec in self:
            lines = rec.attendance_line_ids.filtered(
                lambda l: l.semester == rec.filter_semester
            ) if rec.filter_semester else rec.attendance_line_ids
            total   = len(lines)
            present = len(lines.filtered(lambda l: l.status == 'present'))
            rec.attendance_count      = total
            rec.attendance_percentage = (present / total * 100) if total else 0
        return {'type':'ir.actions.client','tag':'reload'}

    def action_print_attendance_report(self):
        self.ensure_one()
        return self.env.ref('student_management.action_student_attendance_report').report_action(self)

    def action_print_student_nfc_card(self):
        return self.env.ref('student_management.action_student_nfc_card').report_action(self)

    def action_open_qr_scanner(self):
        return {'type':'ir.actions.act_url','url':'/attendance/scanner','target':'new'}

    def print_something(self):
        print('Clicked')
        return True

    def send_email(self):
        action_ref = self.env.ref('student_management.send_student_email_action').read()[0]
        action_ref['context'] = {'default_email_from':'testharshil07@gmail.com','default_email_to':self.email}
        return action_ref

    def show_rainbow(self):
        return {'effect':{'fadeout':'slow','message':'Congrats!','img_url':'/web/static/img/smile.svg','type':'rainbow_man'}}

    def generate_qr_token(self):
        for record in self:
            record.qr_token = str(uuid.uuid4())

    def generate_nfc_for_all_students(self):
        for rec in self.search([('nfc_uid','=',False)]):
            if rec.sequence:
                rec.nfc_uid = f"NFC_{rec.sequence}"

    def action_assign_semester(self):
        for student in self:
            if student.class_id and student.class_id.semester:
                student.current_semester = student.class_id.semester
        return {'effect':{'fadeout':'slow','message':'Semester assigned!','type':'rainbow_man'}}

    def action_reset_attendance_semesters(self):
        AttLine = self.env['student.attendance.line']

        if self:
            all_lines = AttLine.search([('student_id', 'in', self.ids)])
        else:
            all_lines = AttLine.search([])

        fixed = 0
        for line in all_lines:
            correct_sem = None

            if line.subject_id and line.subject_id.semester:
                correct_sem = line.subject_id.semester
            elif line.class_id and line.class_id.semester:
                correct_sem = line.class_id.semester
            elif line.semester:
                correct_sem = line.semester

            if correct_sem:
                self.env.cr.execute(
                    "UPDATE student_attendance_line SET subject_semester = %s WHERE id = %s",
                    (correct_sem, line.id)
                )
                fixed += 1

        AttLine.invalidate_model(['subject_semester'])

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Attendance Reset Complete',
                'message': f'subject_semester set for {fixed} attendance line(s).',
                'type': 'success',
                'sticky': False,
            }
        }

    def get_attendance_month_subject(self):
        self.ensure_one()
        attendance = self.env['student.attendance.line'].search([('student_id','=',self.id)], order='date')
        result = defaultdict(lambda: defaultdict(lambda: {'present':0,'absent':0}))
        for rec in attendance:
            month = rec.date.strftime("%B %Y")
            subject = rec.subject_id.name
            if rec.status == 'present':
                result[month][subject]['present'] += 1
            else:
                result[month][subject]['absent'] += 1
        return result

    def action_generate_pen_numbers(self):
        generated = 0
        for student in self:
            sid_num = ''.join(filter(str.isdigit, student.student_id or ''))
            if not sid_num:
                sid_num = str(student.id)
            pen = f"220840116{int(sid_num):03d}"
            existing = self.env['student.student'].search([
                ('pen_number','=',pen),('id','!=',student.id)
            ], limit=1)
            if existing:
                pen = f"220840{student.id:06d}"
            self.env.cr.execute(
                "UPDATE student_student SET pen_number = %s WHERE id = %s",
                (pen, student.id)
            )
            generated += 1
        self.env['student.student'].invalidate_model(['pen_number'])
        return {'effect':{'fadeout':'slow','message':f'PEN Numbers updated for {generated} student(s).','type':'rainbow_man'}}

    def action_create_user_account(self):
        for student in self:
            if student.user_id:
                continue
            if not student.email:
                raise UserError("Student email is required.")
            Users = self.env['res.users']
            if Users.search([('login','=',student.email)], limit=1):
                raise UserError("User already exists.")
            user = Users.create({
                'name':student.name,'login':student.email,'email':student.email,
                'groups_id':[(6,0,[
                    self.env.ref('base.group_user').id,
                    self.env.ref('student_management.group_student_user').id
                ])]
            })
            student.user_id = user.id
            return {'type':'ir.actions.act_window','name':'User Account','res_model':'res.users',
                    'view_mode':'form','res_id':user.id,'target':'current'}

    def action_create_users_bulk(self):
        Users = self.env['res.users']
        created = skipped = 0
        for student in self:
            if not student.email:
                skipped += 1
                continue
            existing = Users.search([('login','=',student.email)], limit=1)
            if existing:
                student.user_id = existing.id
                skipped += 1
                continue
            user = Users.create({
                'name':student.name,'login':student.email,'email':student.email,
                'groups_id':[(6,0,[
                    self.env.ref('base.group_user').id,
                    self.env.ref('student_management.group_student_user').id
                ])]
            })
            student.user_id = user.id
            created += 1
        return {'effect':{'fadeout':'slow','message':f'Users Created: {created}, Skipped: {skipped}','type':'rainbow_man'}}

    def action_generate_student_images(self):
        from PIL import Image, ImageDraw, ImageFont
        import random
        male_colors   = ['#5f6cff','#3498db','#2980b9','#1abc9c','#16a085']
        female_colors = ['#e91e63','#ff5722','#f06292','#ba68c8','#9c27b0']
        other_colors  = ['#607d8b','#009688','#795548','#ff5252']
        generated = 0
        for student in self:
            if student.image_1920:
                continue
            name   = student.name or 'S'
            gender = student.gender or 'other'
            bg     = random.choice(male_colors if gender=='male' else female_colors if gender=='female' else other_colors)
            parts    = name.strip().split()
            initials = (parts[0][0] + (parts[-1][0] if len(parts)>1 else '')).upper()
            img  = Image.new('RGB',(200,200),color=bg)
            draw = ImageDraw.Draw(img)
            draw.ellipse([0,0,200,200],fill=bg)
            try:
                font = ImageFont.load_default(size=80)
            except Exception:
                font = ImageFont.load_default()
            bbox = draw.textbbox((0,0),initials,font=font)
            x = (200-(bbox[2]-bbox[0]))/2-bbox[0]
            y = (200-(bbox[3]-bbox[1]))/2-bbox[1]
            draw.text((x,y),initials,fill='white',font=font)
            buf = BytesIO()
            img.save(buf,format='PNG')
            student.image_1920 = base64.b64encode(buf.getvalue())
            generated += 1
        return {'effect':{'fadeout':'slow','message':f'Generated images for {generated} students!','type':'rainbow_man'}}

    @api.model
    def action_generate_students(self):
        classes = self.env['student.class'].search([])
        if not classes:
            return
        import random
        first_names = ["Aarav","Vivaan","Aditya","Vihaan","Arjun","Reyansh","Krishna","Ishaan","Shaurya","Atharva",
                       "Diya","Ananya","Myra","Aadhya","Kiara","Riya","Saanvi","Ira","Meera","Navya"]
        last_names  = ["Patel","Shah","Mehta","Desai","Joshi","Trivedi","Mistry","Bhatt","Prajapati","Rana"]
        guardian_names = ["Ramesh","Suresh","Mahesh","Paresh","Rajesh","Naresh","Hitesh","Dinesh"]
        addresses   = ["Om Sai Society, Ahmedabad","Shivam Apartments, Surat",
                       "Green Park Residency, Vadodara","Krishna Villa, Rajkot","Shanti Nagar, Gandhinagar"]
        existing    = self.search([], order="id desc", limit=1)
        last_number = 20
        if existing and existing.student_id:
            parts = re.findall(r'\d+', existing.student_id)
            if parts:
                last_number = int(parts[0])
        for i in range(100):
            last_number += 1
            code  = f"STD{str(last_number).zfill(5)}"
            first = random.choice(first_names)
            last  = random.choice(last_names)
            self.create({
                'name':           f"{first} {last}",
                'student_id':     code,
                'pen_number':     f"220840116{last_number:03d}",
                'gender':         random.choice(['male','female']),
                'dob':            date(2004,random.randint(1,12),random.randint(1,28)),
                'admission_date': date(2024,random.randint(1,12),random.randint(1,28)),
                'email':          f"{first.lower()}.{last.lower()}{last_number}@test.com",
                'phone':          str(random.randint(9000000000,9999999999)),
                'address':        random.choice(addresses),
                'guardian_name':  random.choice(guardian_names),
                'guardian_phone': str(random.randint(9000000000,9999999999)),
                'class_id':       random.choice(classes).id,
            })
        return {'effect':{'fadeout':'slow','message':'Students Generated Successfully!','type':'rainbow_man'}}