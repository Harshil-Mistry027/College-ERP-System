from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import date, timedelta
import random


class NoticeBoard(models.Model):
    _name = 'college.notice'
    _description = 'Notice Board'
    _rec_name = 'title'
    _order = 'date_posted desc'
    # Removed mail.thread + mail.activity.mixin to prevent
    # "Related Document" tables injecting into the form view

    title = fields.Char(string="Notice Title", required=True)
    content = fields.Html(string="Notice Content", required=True)

    notice_type = fields.Selection([
        ('general',  'General'),
        ('exam',     'Examination'),
        ('fee',      'Fee'),
        ('event',    'Event'),
        ('holiday',  'Holiday'),
        ('urgent',   'Urgent'),
    ], string="Type", default='general', required=True)

    audience = fields.Selection([
        ('all',        'All (Students + Faculty)'),
        ('students',   'Students Only'),
        ('faculty',    'Faculty Only'),
        ('department', 'Specific Department'),
    ], string="Audience", default='all', required=True)

    department_id = fields.Many2one(
        'school.department', string="Department",
        help="Required if Audience = Specific Department"
    )

    date_posted = fields.Date(
        string="Posted On", default=fields.Date.today, readonly=True
    )
    expiry_date = fields.Date(string="Expiry Date")
    posted_by = fields.Many2one(
        'res.users', string="Posted By",
        default=lambda self: self.env.user, readonly=True
    )

    state = fields.Selection([
        ('draft',     'Draft'),
        ('published', 'Published'),
        ('expired',   'Expired'),
    ], string="Status", default='draft')

    is_pinned = fields.Boolean(string="Pin Notice", default=False)
    attachment_ids = fields.Many2many('ir.attachment', string="Attachments")

    is_expired = fields.Boolean(
        string="Expired", compute="_compute_is_expired", store=True
    )

    @api.depends('expiry_date')
    def _compute_is_expired(self):
        today = date.today()
        for rec in self:
            if rec.expiry_date and rec.expiry_date < today:
                rec.is_expired = True
                if rec.state == 'published':
                    rec.state = 'expired'
            else:
                rec.is_expired = False

    def action_publish(self):
        for rec in self:
            rec.state = 'published'

    def action_unpublish(self):
        for rec in self:
            rec.state = 'draft'

    def action_expire(self):
        for rec in self:
            rec.state = 'expired'

    # ── VALIDATIONS ───────────────────────────────────────────────
    @api.constrains('title')
    def _check_title(self):
        for rec in self:
            if not rec.title or not rec.title.strip():
                raise ValidationError("Notice Title is required.")
            if len(rec.title.strip()) < 5:
                raise ValidationError("Notice Title must be at least 5 characters.")
            if len(rec.title.strip()) > 200:
                raise ValidationError("Notice Title cannot exceed 200 characters.")

    @api.constrains('expiry_date')
    def _check_expiry_date(self):
        for rec in self:
            if rec.expiry_date and rec.date_posted and rec.expiry_date < rec.date_posted:
                raise ValidationError("Expiry Date cannot be before the Posted On date.")

    @api.constrains('audience', 'department_id')
    def _check_audience_department(self):
        for rec in self:
            if rec.audience == 'department' and not rec.department_id:
                raise ValidationError("Please select a Department when Audience is set to 'Specific Department'.")

    # ─────────────────────────────────────────────────────────────
    # DEMO DATA GENERATOR
    # Covers all filter types: Published, Pinned, For Students,
    # For Faculty, Urgent, Examination + Draft & Expired states
    # ─────────────────────────────────────────────────────────────
    @api.model
    def action_generate_demo_notices(self):
        """Delete existing notices and generate realistic demo records."""

        # Wipe existing
        self.search([]).unlink()

        today = date.today()

        demo_notices = [
            # Published — General (all)
            {
                'title': 'Welcome to the New Academic Session 2026',
                'notice_type': 'general',
                'audience': 'all',
                'state': 'published',
                'is_pinned': True,
                'date_posted': today - timedelta(days=5),
                'expiry_date': today + timedelta(days=30),
                'content': '<p>We welcome all students and faculty to the new academic session. Please check your timetables and report to your respective departments.</p>',
            },
            # Published — Urgent (all) + Pinned
            {
                'title': 'Urgent: Campus Maintenance on 5th April',
                'notice_type': 'urgent',
                'audience': 'all',
                'state': 'published',
                'is_pinned': True,
                'date_posted': today - timedelta(days=1),
                'expiry_date': today + timedelta(days=7),
                'content': '<p>Due to scheduled maintenance, the campus will remain closed on 5th April 2026. All classes are suspended for the day.</p>',
            },
            # Published — Examination (students)
            {
                'title': 'Mid-Semester Examination Schedule Released',
                'notice_type': 'exam',
                'audience': 'students',
                'state': 'published',
                'is_pinned': False,
                'date_posted': today - timedelta(days=3),
                'expiry_date': today + timedelta(days=20),
                'content': '<p>The mid-semester examination schedule has been released. Students are advised to check the examination portal for their individual timetables.</p>',
            },
            # Published — Examination (students)
            {
                'title': 'Hall Ticket Distribution for Final Exams',
                'notice_type': 'exam',
                'audience': 'students',
                'state': 'published',
                'is_pinned': False,
                'date_posted': today - timedelta(days=2),
                'expiry_date': today + timedelta(days=15),
                'content': '<p>Hall tickets for the final examinations are available for download from the student portal. Contact the examination cell for any discrepancies.</p>',
            },
            # Published — Fee (students)
            {
                'title': 'Last Date for Semester Fee Payment: 15th April',
                'notice_type': 'fee',
                'audience': 'students',
                'state': 'published',
                'is_pinned': True,
                'date_posted': today - timedelta(days=7),
                'expiry_date': today + timedelta(days=16),
                'content': '<p>Students are reminded that the last date for semester fee payment is 15th April 2026. Late fees will be applicable after the due date.</p>',
            },
            # Published — Fee (students)
            {
                'title': 'Scholarship Application Portal Now Open',
                'notice_type': 'fee',
                'audience': 'students',
                'state': 'published',
                'is_pinned': False,
                'date_posted': today - timedelta(days=4),
                'expiry_date': today + timedelta(days=25),
                'content': '<p>Applications for merit-based scholarships are now open. Eligible students with CGPA above 8.0 may apply through the scholarship portal before 30th April.</p>',
            },
            # Published — Faculty only
            {
                'title': 'Faculty Development Programme — April 2026',
                'notice_type': 'event',
                'audience': 'faculty',
                'state': 'published',
                'is_pinned': False,
                'date_posted': today - timedelta(days=6),
                'expiry_date': today + timedelta(days=12),
                'content': '<p>A Faculty Development Programme on "AI in Education" will be conducted from 10–12 April 2026. All faculty members are encouraged to register.</p>',
            },
            # Published — Faculty only
            {
                'title': 'Mandatory Staff Meeting on 8th April',
                'notice_type': 'general',
                'audience': 'faculty',
                'state': 'published',
                'is_pinned': False,
                'date_posted': today - timedelta(days=2),
                'expiry_date': today + timedelta(days=9),
                'content': '<p>A mandatory staff meeting will be held on 8th April 2026 at 10:00 AM in the Main Conference Hall. Attendance is compulsory for all faculty members.</p>',
            },
            # Published — Holiday (all)
            {
                'title': 'Public Holiday: Dr. Ambedkar Jayanti — 14th April',
                'notice_type': 'holiday',
                'audience': 'all',
                'state': 'published',
                'is_pinned': False,
                'date_posted': today - timedelta(days=1),
                'expiry_date': today + timedelta(days=15),
                'content': '<p>The college will remain closed on 14th April 2026 on account of Dr. Ambedkar Jayanti. Regular classes will resume on 15th April.</p>',
            },
            # Published — Event (all)
            {
                'title': 'Annual Cultural Fest "Utsav 2026" — Registrations Open',
                'notice_type': 'event',
                'audience': 'all',
                'state': 'published',
                'is_pinned': False,
                'date_posted': today - timedelta(days=8),
                'expiry_date': today + timedelta(days=20),
                'content': '<p>Registrations for the Annual Cultural Fest Utsav 2026 are now open. Students can register for dance, music, drama and technical events at the Student Affairs Office.</p>',
            },
            # Draft — General
            {
                'title': 'Upcoming Sports Week — Schedule TBA',
                'notice_type': 'event',
                'audience': 'all',
                'state': 'draft',
                'is_pinned': False,
                'date_posted': today,
                'expiry_date': today + timedelta(days=40),
                'content': '<p>The Sports Week schedule is being finalised and will be published shortly. Students interested in participating should register with the Physical Education department.</p>',
            },
            # Draft — Examination
            {
                'title': 'Practical Examination Guidelines — Draft',
                'notice_type': 'exam',
                'audience': 'students',
                'state': 'draft',
                'is_pinned': False,
                'date_posted': today,
                'expiry_date': today + timedelta(days=30),
                'content': '<p>Guidelines for the practical examinations are being prepared. Students will be notified once the final schedule is approved by the examination committee.</p>',
            },
            # Expired — Fee
            {
                'title': 'Admission Fee Payment Deadline (Closed)',
                'notice_type': 'fee',
                'audience': 'students',
                'state': 'expired',
                'is_pinned': False,
                'date_posted': today - timedelta(days=30),
                'expiry_date': today - timedelta(days=5),
                'content': '<p>The deadline for admission fee payment has passed. Students who missed the deadline should contact the accounts office immediately.</p>',
            },
            # Expired — General
            {
                'title': 'Republic Day Celebration — 26th January (Past)',
                'notice_type': 'event',
                'audience': 'all',
                'state': 'expired',
                'is_pinned': False,
                'date_posted': today - timedelta(days=60),
                'expiry_date': today - timedelta(days=55),
                'content': '<p>Republic Day celebrations were held on 26th January 2026 at the college ground. Flag hoisting ceremony was conducted at 9:00 AM.</p>',
            },
        ]

        for data in demo_notices:
            self.create(data)

        published = sum(1 for d in demo_notices if d['state'] == 'published')
        draft     = sum(1 for d in demo_notices if d['state'] == 'draft')
        expired   = sum(1 for d in demo_notices if d['state'] == 'expired')
        pinned    = sum(1 for d in demo_notices if d.get('is_pinned'))

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Demo Notices Generated',
                'message': (
                    f'{len(demo_notices)} notices created — '
                    f'{published} Published · {draft} Draft · {expired} Expired · '
                    f'{pinned} Pinned'
                ),
                'type': 'success',
                'sticky': True,
            },
        }