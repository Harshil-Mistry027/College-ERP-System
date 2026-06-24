from num2words import num2words
from odoo import models, fields, api
from odoo.exceptions import ValidationError
import qrcode
import base64
import re
from io import BytesIO
from datetime import datetime, timedelta

class StudentFee(models.Model):
    _name = 'student.fee'
    _description = 'Student Fee Receipt'
    _rec_name = 'receipt_no'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    receipt_no = fields.Char(
        string="Receipt No",
        required=True,
        copy=False,
        default="New"
    )

    student_id = fields.Many2one(
        'student.student',
        string="Student",
        required=True
    )

    class_id = fields.Many2one(
        'student.class',
        string="Class"
    )

    receipt_date = fields.Date(
        string="Receipt Date",
        default=fields.Date.today
    )

    line_ids = fields.One2many(
        'student.fee.line',
        'fee_id',
        string="Fee Lines"
    )

    total_amount = fields.Float(
        string="Total",
        compute="_compute_total",
        store=True
    )

    amount_words = fields.Char(
        string="Amount in Words",
        compute="_compute_amount_words"
    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed')
    ], default='draft')

    payment_status = fields.Selection([
        ('unpaid', 'Unpaid'),
        ('partial', 'Partial'),
        ('paid', 'Paid')
    ], default='unpaid', string="Payment Status")

    payment_date = fields.Datetime(string="Payment Date")

    payment_mode = fields.Selection([
        ('cash', 'Cash'),
        ('upi', 'UPI'),
        ('bank', 'Bank Transfer'),
        ('cheque', 'Cheque'),
        ('card', 'Credit Card')
    ], string="Payment Mode", required=False, default='cash')

    installment = fields.Selection([
        ('sem1', 'Semester 1'),
        ('sem2', 'Semester 2'),
        ('sem3', 'Semester 3'),
        ('sem4', 'Semester 4'),
        ('sem5', 'Semester 5'),
        ('sem6', 'Semester 6'),
        ('sem7', 'Semester 7'),
        ('sem8', 'Semester 8'),
    ], string="Semester")

    paid_amount = fields.Float(string="Paid Amount")

    balance_amount = fields.Float(
        compute="_compute_balance",
        string="Balance"
    )

    # ---------------- UPI ----------------
    upi_id = fields.Char(string="UPI ID", default="college.erp@upi")
    upi_qr = fields.Binary(string="UPI QR")
    payment_expiry = fields.Datetime(string="Payment Expiry")

    # ---------------- BANK ----------------
    bank_name       = fields.Char(string="Bank Name",       default="State Bank of India")
    account_number  = fields.Char(string="Account Number",  default="1234567890")
    ifsc_code       = fields.Char(string="IFSC Code",       default="SBIN0001234")
    transaction_id  = fields.Char(string="Transaction ID")

    # ---------------- CHEQUE ----------------
    cheque_number = fields.Char(string="Cheque Number", default="123456")
    cheque_bank   = fields.Char(string="Cheque Bank",   default="State Bank of India")

    # ---------------- CARD ----------------
    card_holder   = fields.Char(string="Card Holder",        default="HARSHIL MISTRY")
    card_reference = fields.Char(string="Card Reference")
    card_last4    = fields.Char(string="Card Last 4 Digits", default="1234")

    # ── AUTO-GENERATE ALL SEMESTER FEES ──────────────────────────────────────
    @api.model
    def action_generate_all_fees(self):
        """
        Server action on Fee Receipts list.
        - Deletes all existing 0.00 (draft/unpaid) auto-generated fee records
        - Ensures default fee types exist with real amounts (updates if already exist)
        - Generates one PAID+CONFIRMED fee receipt per semester (1 to current_semester)
          for every student, with varied payment modes per semester
        """
        FeeType = self.env['fee.type']

        # ── Step 1: Ensure default fee types exist WITH correct amounts ───────
        # FIX: We also UPDATE existing ones to ensure amounts are not 0.00
        default_fees = [
            {'name': 'Tuition Fee',      'code': 'TUI', 'amount': 25000.0, 'category': 'academic'},
            {'name': 'Examination Fee',  'code': 'EXM', 'amount': 3000.0,  'category': 'exam'},
            {'name': 'Library Fee',      'code': 'LIB', 'amount': 1500.0,  'category': 'facility'},
            {'name': 'Laboratory Fee',   'code': 'LAB', 'amount': 2000.0,  'category': 'facility'},
            {'name': 'Development Fee',  'code': 'DEV', 'amount': 5000.0,  'category': 'other'},
        ]
        for fd in default_fees:
            existing_ft = FeeType.search([('code', '=', fd['code'])], limit=1)
            if existing_ft:
                # FIX: Always update amount to ensure it's not 0.00
                if existing_ft.amount != fd['amount']:
                    existing_ft.write({'amount': fd['amount']})
            else:
                FeeType.create(fd)

        # Reload all active fee types (now with correct amounts)
        all_fee_types = FeeType.search([('active', '=', True)])

        # ── Step 2: Delete old 0.00 auto-generated records ───────────────────
        zero_fees = self.search([
            ('total_amount', '=', 0.0),
            ('state', '=', 'draft'),
        ])
        zero_fees.unlink()

        # Also delete confirmed records with 0.00 total (bad auto-generated ones)
        zero_confirmed = self.search([
            ('total_amount', '=', 0.0),
            ('state', '=', 'confirmed'),
        ])
        zero_confirmed.unlink()

        # ── Step 3: Reset sequence to FEE/00001 if no records exist ──────────
        remaining_count = self.search_count([])
        if remaining_count == 0:
            seq = self.env['ir.sequence'].search([('code', '=', 'student.fee')], limit=1)
            if seq:
                seq.number_next_actual = 1

        # ── Step 4: Payment mode rotation per semester ────────────────────────
        # FIX: Each semester gets a different payment mode (cycles through all 5)
        payment_modes = ['cash', 'upi', 'bank', 'cheque', 'card']
        # sem1→cash, sem2→upi, sem3→bank, sem4→cheque, sem5→card,
        # sem6→cash, sem7→upi, sem8→bank

        # ── Step 5: Generate fees for all students ───────────────────────────
        students = self.env['student.student'].search([
            ('current_semester', '!=', False)
        ])
        created = skipped = 0

        for student in students:
            try:
                max_sem = int(student.current_semester)
            except (TypeError, ValueError):
                continue

            # Get fee types for this student's class, fallback to all
            if student.class_id:
                fee_types = FeeType.search([
                    ('active', '=', True),
                    ('class_ids', 'in', student.class_id.id),
                ])
            else:
                fee_types = FeeType.browse()

            # If no class-specific fees, use all default fee types
            if not fee_types:
                fee_types = all_fee_types

            for sem_int in range(1, max_sem + 1):
                sem_key = f'sem{sem_int}'

                # Skip if confirmed fee already exists for this student+semester
                existing = self.search([
                    ('student_id', '=', student.id),
                    ('installment', '=', sem_key),
                    ('state', '=', 'confirmed'),
                ], limit=1)
                if existing:
                    skipped += 1
                    continue

                # FIX: Vary payment mode by semester index (0-based cycle)
                mode = payment_modes[(sem_int - 1) % len(payment_modes)]

                # Build fee lines — use ft.amount which is now guaranteed non-zero
                fee_lines = [(0, 0, {
                    'fee_type_id': ft.id,
                    'amount': ft.amount,
                }) for ft in fee_types]

                total = sum(ft.amount for ft in fee_types)

                rec = self.create({
                    'student_id':     student.id,
                    'class_id':       student.class_id.id if student.class_id else False,
                    'installment':    sem_key,
                    'receipt_date':   fields.Date.today(),
                    'payment_mode':   mode,          # FIX: varied per semester
                    'state':          'confirmed',
                    'payment_status': 'paid',
                    'paid_amount':    total,
                    'line_ids':       fee_lines,
                })
                created += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Fee Generation Complete',
                'message': f'{created} fee receipt(s) created (Paid & Confirmed). {skipped} already existed.',
                'type': 'success',
                'sticky': False,
            }
        }

    # ── EXISTING METHODS ─────────────────────────────────────────────────────

    @api.depends('line_ids.subtotal')
    def _compute_total(self):
        for rec in self:
            rec.total_amount = sum(rec.line_ids.mapped('subtotal'))

    @api.model
    def create(self, vals):
        if vals.get('receipt_no', 'New') == 'New':
            vals['receipt_no'] = self.env['ir.sequence'].next_by_code('student.fee') or 'New'
        return super(StudentFee, self).create(vals)

    @api.depends('total_amount', 'paid_amount')
    def _compute_balance(self):
        for rec in self:
            rec.balance_amount = rec.total_amount - rec.paid_amount

    @api.onchange('class_id')
    def _onchange_class(self):
        if self.class_id:
            fee_types = self.env['fee.type'].search([
                ('class_ids', 'in', self.class_id.id)
            ])
            self.line_ids = [(0, 0, {
                'fee_type_id': fee.id,
                'amount': fee.amount
            }) for fee in fee_types]

    def action_print_receipt(self):
        return self.env.ref(
            'student_management.report_fee_receipt'
        ).report_action(self)

    @api.onchange('payment_mode')
    def generate_payment_qr(self):
        for rec in self:
            if rec.payment_mode == 'upi' and rec.total_amount:
                upi_link = f"upi://pay?pa=college.erp@upi&pn=CollegeERP&am={rec.total_amount}&cu=INR"
                qr = qrcode.make(upi_link)
                buffer = BytesIO()
                qr.save(buffer, format="PNG")
                rec.upi_qr = base64.b64encode(buffer.getvalue())
                rec.payment_expiry = datetime.now() + timedelta(minutes=5)
            else:
                rec.upi_qr = False
                rec.payment_expiry = False

    def action_pay(self):
        for rec in self:
            if rec.payment_status == 'paid':
                raise ValidationError("Amount already paid.")
            if rec.payment_mode == 'bank' and not rec.transaction_id:
                raise ValidationError("Please enter Transaction ID.")
            if rec.payment_mode == 'cheque' and not rec.cheque_number:
                raise ValidationError("Please enter Cheque Number.")
            if rec.payment_mode == 'card' and not rec.card_reference:
                raise ValidationError("Please enter Card Reference.")
            rec.write({
                'payment_status': 'paid',
                'payment_date':   fields.Datetime.now(),
                'paid_amount':    rec.total_amount
            })
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Success',
                    'message': 'Amount Paid Successfully!',
                    'type': 'success',
                    'sticky': False,
                }
            }

    # ── VALIDATIONS ───────────────────────────────────────────────
    @api.constrains('transaction_id')
    def _check_transaction_id(self):
        for rec in self:
            if rec.transaction_id and len(rec.transaction_id.strip()) < 4:
                raise ValidationError("Transaction ID must be at least 4 characters.")

    @api.constrains('cheque_number')
    def _check_cheque_number(self):
        for rec in self:
            if rec.cheque_number:
                if not re.match(r'^\d{6}$', rec.cheque_number.strip()):
                    raise ValidationError("Cheque Number must be exactly 6 digits.")

    @api.constrains('ifsc_code')
    def _check_ifsc_code(self):
        for rec in self:
            if rec.ifsc_code:
                if not re.match(r'^[A-Z]{4}0[A-Z0-9]{6}$', rec.ifsc_code.strip().upper()):
                    raise ValidationError("IFSC Code format is invalid. Example: SBIN0001234")

    @api.constrains('card_last4')
    def _check_card_last4(self):
        for rec in self:
            if rec.card_last4:
                if not re.match(r'^\d{4}$', rec.card_last4.strip()):
                    raise ValidationError("Card Last 4 Digits must be exactly 4 digits.")

    @api.constrains('receipt_date')
    def _check_receipt_date(self):
        from datetime import date
        for rec in self:
            if rec.receipt_date and rec.receipt_date > date.today():
                raise ValidationError("Receipt Date cannot be in the future.")

    def action_confirm(self):
        for rec in self:
            if rec.payment_status != 'paid':
                raise ValidationError("Please pay amount before confirming.")
            rec.state = 'confirmed'

    def _compute_amount_words(self):
        for rec in self:
            if rec.total_amount:
                rec.amount_words = num2words(rec.total_amount, lang='en_IN').title() + " Rupees Only"
            else:
                rec.amount_words = ""