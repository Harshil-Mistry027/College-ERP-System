from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError
from datetime import date
import random
import re


class FacultyPayroll(models.Model):
    _name = 'faculty.payroll'
    _description = 'Faculty Monthly Payroll'
    _rec_name = 'display_name'
    _inherit = []
    _order = 'year desc, month desc'

    display_name = fields.Char(
        string="Payroll Ref", compute="_compute_display_name", store=True
    )

    faculty_id = fields.Many2one(
        'school.faculty', string="Faculty", required=True
    )
    department_id = fields.Many2one(
        'school.department', string="Department",
        related='faculty_id.department_id', store=True
    )

    month = fields.Selection([
        ('1', 'January'), ('2', 'February'), ('3', 'March'),
        ('4', 'April'), ('5', 'May'), ('6', 'June'),
        ('7', 'July'), ('8', 'August'), ('9', 'September'),
        ('10', 'October'), ('11', 'November'), ('12', 'December'),
    ], string="Month", required=True)
    year = fields.Char(
        string="Year", required=True,
        default=lambda self: str(date.today().year)
    )

    # ── EARNINGS ──────────────────────────────────────────────────
    # FIX: Use compute instead of related so we can gracefully fallback
    # to common salary field names on school.faculty
    basic_salary = fields.Float(
        string="Basic Salary",
        compute="_compute_basic_salary",
        store=True,
    )
    hra = fields.Float(string="HRA", default=0.0)
    transport_allowance = fields.Float(string="Transport Allowance", default=0.0)
    other_allowance = fields.Float(string="Other Allowance", default=0.0)
    gross_salary = fields.Float(
        string="Gross Salary", compute="_compute_gross", store=True
    )

    # ── DEDUCTIONS ────────────────────────────────────────────────
    pf_deduction = fields.Float(string="PF Deduction", default=0.0)
    tax_deduction = fields.Float(string="Tax / TDS", default=0.0)
    other_deduction = fields.Float(string="Other Deduction", default=0.0)
    total_deduction = fields.Float(
        string="Total Deduction", compute="_compute_deductions", store=True
    )

    # ── NET PAY ───────────────────────────────────────────────────
    net_salary = fields.Float(
        string="Net Salary", compute="_compute_net", store=True
    )

    # ── ATTENDANCE ADJUSTMENT ─────────────────────────────────────
    working_days = fields.Integer(string="Working Days", default=26)
    present_days = fields.Integer(
        string="Present Days", compute="_compute_present_days", store=True
    )
    lop_days = fields.Integer(
        string="LOP Days", compute="_compute_lop", store=True
    )
    lop_amount = fields.Float(
        string="LOP Deduction", compute="_compute_lop", store=True
    )

    # ── STATUS ────────────────────────────────────────────────────
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('paid', 'Paid'),
    ], string="Status", default='draft')

    payment_date = fields.Date(string="Payment Date")
    payment_mode = fields.Selection([
        ('bank', 'Bank Transfer'),
        ('cash', 'Cash'),
        ('cheque', 'Cheque'),
    ], string="Payment Mode", default='bank')

    slip_no = fields.Char(
        string="Slip No", readonly=True, copy=False, default="New"
    )

    # ─────────────────────────────────────────────────────────────
    # CRUD
    # ─────────────────────────────────────────────────────────────

    @api.model
    def create(self, vals):
        if vals.get('slip_no', 'New') == 'New':
            vals['slip_no'] = (
                self.env['ir.sequence'].next_by_code('faculty.payroll') or 'New'
            )
        return super().create(vals)

    # ─────────────────────────────────────────────────────────────
    # COMPUTE METHODS
    # ─────────────────────────────────────────────────────────────

    @api.depends('faculty_id', 'month', 'year')
    def _compute_display_name(self):
        months = {
            '1': 'Jan', '2': 'Feb', '3': 'Mar', '4': 'Apr',
            '5': 'May', '6': 'Jun', '7': 'Jul', '8': 'Aug',
            '9': 'Sep', '10': 'Oct', '11': 'Nov', '12': 'Dec',
        }
        for rec in self:
            m = months.get(rec.month, '')
            rec.display_name = (
                f"{rec.faculty_id.name or ''} - {m} {rec.year or ''}"
            )

    @api.depends('faculty_id')
    def _compute_basic_salary(self):
        """
        FIX: Safely read salary from school.faculty.
        Tries common field names: salary, basic_salary, wage, basic_pay.
        Falls back to 0.0 if none exist so existing records are not broken.
        """
        # Discover which salary field the faculty model actually exposes
        faculty_model = self.env['school.faculty']
        salary_field = None
        for fname in ('salary', 'basic_salary', 'wage', 'basic_pay', 'gross_salary'):
            if fname in faculty_model._fields:
                salary_field = fname
                break

        for rec in self:
            if rec.faculty_id and salary_field:
                rec.basic_salary = rec.faculty_id[salary_field] or 0.0
            else:
                rec.basic_salary = 0.0

    @api.depends('basic_salary', 'hra', 'transport_allowance', 'other_allowance')
    def _compute_gross(self):
        for rec in self:
            rec.gross_salary = (
                rec.basic_salary
                + rec.hra
                + rec.transport_allowance
                + rec.other_allowance
            )

    @api.depends('pf_deduction', 'tax_deduction', 'other_deduction', 'lop_amount')
    def _compute_deductions(self):
        for rec in self:
            rec.total_deduction = (
                rec.pf_deduction
                + rec.tax_deduction
                + rec.other_deduction
                + rec.lop_amount
            )

    @api.depends('gross_salary', 'total_deduction')
    def _compute_net(self):
        for rec in self:
            rec.net_salary = rec.gross_salary - rec.total_deduction

    @api.depends('faculty_id', 'month', 'year')
    def _compute_present_days(self):
        """
        FIX: Single search with correct domain.
        Matches attendance records for faculty + month name + year.
        """
        month_names = {
            '1': 'January', '2': 'February', '3': 'March',
            '4': 'April', '5': 'May', '6': 'June',
            '7': 'July', '8': 'August', '9': 'September',
            '10': 'October', '11': 'November', '12': 'December',
        }
        for rec in self:
            if rec.faculty_id and rec.month and rec.year:
                month_name = month_names.get(rec.month, '')
                records = self.env['faculty.attendance'].search([
                    ('faculty_id', '=', rec.faculty_id.id),
                    ('month', 'ilike', month_name),
                    ('month', 'ilike', rec.year),
                    ('state', '=', 'check_out'),
                ])
                rec.present_days = len(records)
            else:
                rec.present_days = 0

    @api.depends('working_days', 'present_days', 'basic_salary')
    def _compute_lop(self):
        for rec in self:
            absent = max(0, rec.working_days - rec.present_days)
            rec.lop_days = absent
            if rec.working_days > 0:
                rec.lop_amount = round(
                    (rec.basic_salary / rec.working_days) * absent, 2
                )
            else:
                rec.lop_amount = 0.0

    # ─────────────────────────────────────────────────────────────
    # CONSTRAINTS
    # ─────────────────────────────────────────────────────────────

    @api.constrains('faculty_id', 'month', 'year')
    def _check_duplicate(self):
        for rec in self:
            existing = self.search([
                ('faculty_id', '=', rec.faculty_id.id),
                ('month', '=', rec.month),
                ('year', '=', rec.year),
                ('id', '!=', rec.id),
            ])
            if existing:
                raise ValidationError(
                    f"Payroll for {rec.faculty_id.name} for "
                    f"{rec.month}/{rec.year} already exists!"
                )

    @api.constrains('year')
    def _check_year(self):
        for rec in self:
            if rec.year:
                if not re.match(r'^\d{4}$', rec.year.strip()):
                    raise ValidationError("Year must be a 4-digit number (e.g. 2025).")
                y = int(rec.year.strip())
                if y < 2000 or y > 2100:
                    raise ValidationError("Year must be between 2000 and 2100.")

    @api.constrains('hra', 'transport_allowance', 'other_allowance')
    def _check_allowances(self):
        for rec in self:
            if rec.hra < 0:
                raise ValidationError("HRA cannot be negative.")
            if rec.transport_allowance < 0:
                raise ValidationError("Transport Allowance cannot be negative.")
            if rec.other_allowance < 0:
                raise ValidationError("Other Allowance cannot be negative.")

    @api.constrains('pf_deduction', 'tax_deduction', 'other_deduction')
    def _check_deductions(self):
        for rec in self:
            if rec.pf_deduction < 0:
                raise ValidationError("PF Deduction cannot be negative.")
            if rec.tax_deduction < 0:
                raise ValidationError("Tax / TDS cannot be negative.")
            if rec.other_deduction < 0:
                raise ValidationError("Other Deduction cannot be negative.")

    @api.constrains('working_days')
    def _check_working_days(self):
        for rec in self:
            if rec.working_days <= 0:
                raise ValidationError("Working Days must be greater than 0.")
            if rec.working_days > 31:
                raise ValidationError("Working Days cannot exceed 31.")

    @api.constrains('present_days')
    def _check_present_days(self):
        for rec in self:
            if rec.present_days < 0:
                raise ValidationError("Present Days cannot be negative.")
            if rec.present_days > rec.working_days:
                raise ValidationError("Present Days cannot exceed Working Days.")

    # ─────────────────────────────────────────────────────────────
    # STATE TRANSITIONS (single record)
    # ─────────────────────────────────────────────────────────────

    def action_confirm(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError("Only draft payrolls can be confirmed.")
            rec.state = 'confirmed'

    def action_pay(self):
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError("Only confirmed payrolls can be marked as paid.")
            rec.state = 'paid'
            rec.payment_date = date.today()

    def action_reset_draft(self):
        for rec in self:
            if rec.state == 'confirmed':
                rec.state = 'draft'

    def action_recompute_salary(self):
        """Re-trigger all computed fields — fixes existing 0-amount records."""
        for rec in self:
            rec._compute_basic_salary()
            rec._compute_gross()
            rec._compute_present_days()
            rec._compute_lop()
            rec._compute_deductions()
            rec._compute_net()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Recomputed',
                'message': f'{len(self)} payroll(s) refreshed.',
                'type': 'success',
                'sticky': False,
            },
        }

    # ─────────────────────────────────────────────────────────────
    # BULK GENERATE  (with full demo data + state distribution)
    # ─────────────────────────────────────────────────────────────

    @api.model
    def action_generate_bulk_payroll(self):
        """
        1. Delete ALL existing payroll records for current month.
        2. Auto-populate faculty.salary with realistic demo values
           if still 0.
        3. Create one slip per faculty with realistic allowances,
           deductions, and attendance.
        4. Distribute states: first 50% → Paid, next 25% → Confirmed,
           remaining 25% → Draft  (so for 40 slips: 20/10/10).
        """
        today = date.today()
        month = str(today.month)
        year = str(today.year)

        # ── 1. Wipe existing slips for this month ─────────────────
        old = self.search([('month', '=', month), ('year', '=', year)])
        old.unlink()

        # ── 2. Ensure every faculty has a salary ──────────────────
        SALARY_RANGES = {
            'hod':       (80000, 120000),
            'associate': (60000,  90000),
            'assistant': (40000,  65000),
        }
        faculties = self.env['school.faculty'].search([])
        for fac in faculties:
            if not fac.salary or fac.salary == 0.0:
                low, high = SALARY_RANGES.get(
                    fac.designation or 'assistant', (40000, 65000)
                )
                fac.salary = round(random.uniform(low, high), -2)  # round to 100s

        # ── 3. Create slips with realistic demo values ─────────────
        created_ids = []
        for fac in faculties:
            basic = fac.salary

            # Allowances as % of basic
            hra              = round(basic * random.uniform(0.10, 0.20), 2)
            transport        = round(basic * random.uniform(0.04, 0.08), 2)
            other_allowance  = round(basic * random.uniform(0.02, 0.05), 2)

            # Deductions
            pf               = round(basic * 0.12, 2)          # standard 12%
            tax              = round(basic * random.uniform(0.05, 0.15), 2)
            other_deduction  = round(basic * random.uniform(0.0, 0.03), 2)

            # Attendance: present between 20–26 days
            working_days = 26
            present_days = random.randint(20, 26)

            slip = self.create({
                'faculty_id':         fac.id,
                'month':              month,
                'year':               year,
                'working_days':       working_days,
                'hra':                hra,
                'transport_allowance': transport,
                'other_allowance':    other_allowance,
                'pf_deduction':       pf,
                'tax_deduction':      tax,
                'other_deduction':    other_deduction,
                'payment_mode':       random.choice(['bank', 'bank', 'cheque']),
            })
            # Force present_days (computed field override for demo)
            slip.write({'present_days': present_days})
            created_ids.append(slip.id)

        # ── 4. Distribute states: 50% Paid / 25% Confirmed / 25% Draft ──
        total = len(created_ids)
        paid_count      = total // 2           # 50%  → 20 for 40 slips
        confirmed_count = total // 4           # 25%  → 10 for 40 slips
        # remainder stays Draft                # 25%  → 10 for 40 slips

        random.shuffle(created_ids)
        paid_ids      = created_ids[:paid_count]
        confirmed_ids = created_ids[paid_count:paid_count + confirmed_count]
        # draft_ids   = created_ids[paid_count + confirmed_count:]  (already draft)

        if paid_ids:
            self.browse(paid_ids).write({
                'state':        'paid',
                'payment_date': today,
            })
        if confirmed_ids:
            self.browse(confirmed_ids).write({'state': 'confirmed'})

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Payroll Generated',
                'message': (
                    f'{total} slip(s) created for {today.strftime("%B %Y")}  —  '
                    f'{paid_count} Paid · {confirmed_count} Confirmed · '
                    f'{total - paid_count - confirmed_count} Draft'
                ),
                'type': 'success',
                'sticky': True,
            },
        }