from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError
from datetime import date
import re


class Admission(models.Model):
    _name = 'college.admission'
    _description = 'Student Admission Application'
    _rec_name = 'application_no'
    _order = 'application_date desc'

    application_no = fields.Char(
        string="Application No", readonly=True, copy=False, default="New"
    )

    # ── PERSONAL INFO ─────────────────────────────────────────────
    name = fields.Char(string="Full Name", required=True)
    email = fields.Char(string="Email", required=True)
    phone = fields.Char(string="Phone", required=True)
    dob = fields.Date(string="Date of Birth", required=True)
    gender = fields.Selection([
        ('male', 'Male'), ('female', 'Female'), ('other', 'Other')
    ], string="Gender", required=True)
    image_1920 = fields.Image(string="Photo")

    guardian_name = fields.Char(string="Guardian Name")
    guardian_phone = fields.Char(string="Guardian Phone")
    address = fields.Text(string="Address")

    # ── ACADEMIC INFO ─────────────────────────────────────────────
    department_id = fields.Many2one(
        'school.department', string="Department", required=True
    )
    class_id = fields.Many2one(
        'student.class', string="Desired Class",
        domain="[('department_id','=',department_id)]"
    )
    academic_year = fields.Char(string="Academic Year", default="2025-2026")
    previous_school = fields.Char(string="Previous School/College")
    previous_percentage = fields.Float(string="Previous Marks (%)")

    # ── APPLICATION META ──────────────────────────────────────────
    application_date = fields.Date(
        string="Application Date", default=fields.Date.today, readonly=True
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('under_review', 'Under Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string="Status", default='draft')

    rejection_reason = fields.Text(string="Rejection Reason")
    student_id = fields.Many2one(
        'student.student', string="Created Student", readonly=True
    )
    reviewed_by = fields.Many2one('res.users', string="Reviewed By", readonly=True)
    review_date = fields.Date(string="Review Date", readonly=True)

    # ── SEQUENCE ──────────────────────────────────────────────────
    @api.model
    def create(self, vals):
        if vals.get('application_no', 'New') == 'New':
            vals['application_no'] = self.env['ir.sequence'].next_by_code('college.admission') or 'New'
        return super().create(vals)

    # ── VALIDATIONS ───────────────────────────────────────────────
    @api.constrains('name')
    def _validate_name(self):
        for rec in self:
            if not rec.name or not rec.name.strip():
                raise ValidationError("Full Name is required.")
            if len(rec.name.strip()) < 2:
                raise ValidationError("Full Name must be at least 2 characters.")
            if not re.match(r"^[A-Za-z\s\.\'\-]+$", rec.name.strip()):
                raise ValidationError("Full Name can only contain letters, spaces, dots, apostrophes, and hyphens.")

    @api.constrains('email')
    def _validate_email(self):
        for rec in self:
            if rec.email and not re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', rec.email.strip()):
                raise ValidationError("Invalid email address. Example: name@example.com")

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

    @api.constrains('guardian_name')
    def _validate_guardian_name(self):
        for rec in self:
            if rec.guardian_name:
                if not re.match(r"^[A-Za-z\s\.\'\-]+$", rec.guardian_name.strip()):
                    raise ValidationError("Guardian Name can only contain letters, spaces, dots, apostrophes, and hyphens.")

    @api.constrains('dob')
    def _validate_dob(self):
        for rec in self:
            if rec.dob:
                today = date.today()
                if rec.dob >= today:
                    raise ValidationError("Date of Birth must be in the past.")
                age = today.year - rec.dob.year
                if age < 10:
                    raise ValidationError("Applicant must be at least 10 years old.")
                if age > 60:
                    raise ValidationError("Date of Birth seems incorrect (age over 60).")

    @api.constrains('previous_percentage')
    def _validate_previous_percentage(self):
        for rec in self:
            if rec.previous_percentage < 0 or rec.previous_percentage > 100:
                raise ValidationError("Previous Marks (%) must be between 0 and 100.")

    @api.constrains('academic_year')
    def _validate_academic_year(self):
        for rec in self:
            if rec.academic_year:
                if not re.match(r'^\d{4}-\d{4}$', rec.academic_year.strip()):
                    raise ValidationError("Academic Year must be in format YYYY-YYYY (e.g. 2025-2026).")
                parts = rec.academic_year.strip().split('-')
                if int(parts[1]) != int(parts[0]) + 1:
                    raise ValidationError("Academic Year end year must be exactly one year after start year (e.g. 2025-2026).")

    # ── WORKFLOW ACTIONS ──────────────────────────────────────────
    def action_submit(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError("Only draft applications can be submitted.")
            rec.state = 'submitted'

    def action_review(self):
        for rec in self:
            rec.state = 'under_review'

    def action_approve(self):
        for rec in self:
            if rec.state not in ('submitted', 'under_review'):
                raise UserError("Only submitted applications can be approved.")
            rec.reviewed_by = self.env.user
            rec.review_date = date.today()
            rec.state = 'approved'

            # AUTO-CREATE STUDENT
            student_id_code = self.env['ir.sequence'].next_by_code('student.student') or f"STD{rec.id:05d}"
            seq_val = self.env['ir.sequence'].next_by_code('student.custom.sequence') or 'New'
            sid_num = ''.join(filter(str.isdigit, student_id_code))
            pen_number = f"220840116{int(sid_num):03d}" if sid_num else f"220840116{rec.id:03d}"
            student = self.env['student.student'].create({
                'name': rec.name,
                'student_id': student_id_code,
                'sequence': seq_val,
                'email': rec.email,
                'phone': rec.phone,
                'dob': rec.dob,
                'gender': rec.gender,
                'guardian_name': rec.guardian_name or '',
                'guardian_phone': rec.guardian_phone or '',
                'address': rec.address or '',
                'class_id': rec.class_id.id if rec.class_id else False,
                'image_1920': rec.image_1920,
                'admission_date': date.today(),
                'pen_number': pen_number,
            })
            rec.student_id = student.id

            # SEND EMAIL
            template = self.env.ref(
                'student_management.email_template_admission_approved',
                raise_if_not_found=False
            )
            if template:
                template.send_mail(rec.id, force_send=True)

    def action_download_admission_letter(self):
        self.ensure_one()
        return self.env.ref('student_management.action_report_admission_letter').report_action(self)

    def action_reject(self):
        for rec in self:
            rec.reviewed_by = self.env.user
            rec.review_date = date.today()
            rec.state = 'rejected'

    def action_reset_draft(self):
        for rec in self:
            if rec.state == 'rejected':
                rec.state = 'draft'


    # ── GENERATE SAMPLE ADMISSIONS ────────────────────────────────
    @api.model
    def action_generate_sample_admissions(self):
        from datetime import date as dt

        # ── STATUS DISTRIBUTION (120 total) ───────────────────────
        # Index 0–19   → draft        (20)
        # Index 20–49  → submitted    (30)
        # Index 50–79  → approved     (30)
        # Index 80–99  → under_review (20)
        # Index 100–119 → rejected    (20)
        def get_state(idx):
            if idx < 20:
                return 'draft'
            elif idx < 50:
                return 'submitted'
            elif idx < 80:
                return 'approved'
            elif idx < 100:
                return 'under_review'
            else:
                return 'rejected'

        # ── GUARDIAN DATA POOL ────────────────────────────────────
        GUARDIAN_DATA = [
            ('Ramesh Patel',    '9700000001'), ('Suresh Shah',      '9700000002'),
            ('Mahesh Mehta',    '9700000003'), ('Dinesh Desai',     '9700000004'),
            ('Rajesh Joshi',    '9700000005'), ('Naresh Mistry',    '9700000006'),
            ('Hitesh Trivedi',  '9700000007'), ('Umesh Rana',       '9700000008'),
            ('Kamlesh Bhatt',   '9700000009'), ('Nilesh Prajapati', '9700000010'),
            ('Yogesh Shah',     '9700000011'), ('Mukesh Desai',     '9700000012'),
            ('Rakesh Joshi',    '9700000013'), ('Ganesh Mehta',     '9700000014'),
            ('Paresh Patel',    '9700000015'), ('Haresh Mistry',    '9700000016'),
            ('Bhavin Trivedi',  '9700000017'), ('Chirag Rana',      '9700000018'),
            ('Dhruv Bhatt',     '9700000019'), ('Jignesh Shah',     '9700000020'),
        ]

        ADDRESSES = [
            '12, Vastrapur Society, Vastrapur, Ahmedabad - 380015',
            '45, Satellite Road, Bodakdev, Ahmedabad - 380054',
            '7, Navrangpura, Near Law Garden, Ahmedabad - 380009',
            '23, Bopal, Opposite South Bopal, Ahmedabad - 380058',
            '89, Maninagar, Hind Mill Road, Ahmedabad - 380008',
            '3, Chandkheda, Near BRTS Stop, Ahmedabad - 382424',
            '56, Nikol, Vastral Road, Ahmedabad - 382350',
            '14, Gota, Near SG Highway, Ahmedabad - 382481',
            '31, Thaltej, Sindhu Bhavan Road, Ahmedabad - 380054',
            '67, Naranpura, Sola Road, Ahmedabad - 380063',
            '2, Paldi, Ambawadi, Ahmedabad - 380007',
            '88, Science City Road, Sola, Ahmedabad - 380060',
            '19, Ranip, Near Vadaj, Ahmedabad - 382480',
            '44, Vejalpur, Vasna Road, Ahmedabad - 380051',
            '77, Isanpur, Odhav Ring Road, Ahmedabad - 382443',
            '5, Sabarmati, Near Railway Colony, Ahmedabad - 380005',
            '33, New CG Road, Chandkheda, Ahmedabad - 382424',
            '11, Prahlad Nagar, SG Road, Ahmedabad - 380015',
            '62, Bapunagar, Saraspur, Ahmedabad - 380024',
            '28, Vastral, Amraiwadi, Ahmedabad - 382418',
        ]

        PREV_SCHOOLS = [
            ("St. Xavier's Higher Secondary School, Ahmedabad", 88.5),
            ('Kendriya Vidyalaya No.1, Ahmedabad',              79.2),
            ('Delhi Public School, Bopal, Ahmedabad',           92.0),
            ('Udgam School, Thaltej, Ahmedabad',                85.6),
            ('Anand Niketan School, Satellite, Ahmedabad',      91.4),
            ('Ryan International School, Bopal',                76.8),
            ('The Riverside School, Ahmedabad',                 83.3),
            ('GEMS Modern Academy, Ahmedabad',                  70.5),
            ('Shanti Asiatic School, Ahmedabad',                94.1),
            ('Zydus School, Science City Road',                 87.7),
            ('Nirma Vidyavihar, Chandlodia',                    81.0),
            ('Navrachana Vidyani School, Vadodara',             78.4),
            ('B.D. Somani International School',                89.9),
            ('C.N. Vidyalaya, Ambawadi',                        75.2),
            ('Saraswati Vidhya Mandir, Naranpura',              82.6),
            ('Ahmedabad International School',                  95.0),
            ('Mount Carmel School, Bapunagar',                  73.8),
            ('Shree Swaminarayan Gurukul, Ahmedabad',           86.3),
            ('Lions Hall School, Mithakhali',                   68.9),
            ('Bright Day School, Chandkheda',                   90.5),
        ]

        REJECTION_REASONS = [
            'Incomplete academic documents submitted. Originals not provided at the time of review.',
            'Previous academic percentage does not meet the minimum eligibility criteria (below 60%).',
            'Age criteria not satisfied. Applicant does not fall within the required age group.',
            'Seat capacity for the requested class has been filled. No vacancy available.',
            'Applicant failed to appear for the scheduled personal interview.',
            'Guardian contact information could not be verified during the background check.',
            'Duplicate application detected. Another application already exists for this student.',
            'Required entrance test score was not submitted within the deadline.',
            'Medical fitness certificate was not provided as required by institution norms.',
            'Transfer certificate from the previous institution was found to be invalid.',
        ]

        # ── SAMPLE DATA (120 records) ─────────────────────────────
        # Columns: name, email, phone, dob, gender, dept_name, class_name
        SAMPLE_DATA = [
            # ── 0–19: DRAFT (20) ──
            ('Joy Patel',         'joy.patel@example.com',         '9800000001', '2004-10-14', 'male',   'Information Technology', 'IT-1'),
            ('Riya Shah',         'riya.shah@example.com',          '9800000002', '2005-10-21', 'female', 'Information Technology', 'IT-1'),
            ('Arjun Mehta',       'arjun.mehta@example.com',        '9800000003', '2004-08-05', 'male',   'Information Technology', 'IT-1'),
            ('Neil Desai',        'neil.desai@example.com',         '9800000004', '2005-04-06', 'male',   'Information Technology', 'IT-1'),
            ('Priya Joshi',       'priya.joshi@example.com',        '9800000005', '2005-09-14', 'female', 'Information Technology', 'IT-1'),
            ("Jacklien D'Souza",  'jacklien.dsouza@example.com',    '9800000006', '2004-09-12', 'female', 'Information Technology', 'IT-2'),
            ('Het Mistry',        'het.mistry@example.com',         '9800000007', '2005-02-26', 'male',   'Information Technology', 'IT-2'),
            ('Sneha Mehta',       'sneha.mehta@example.com',        '9800000008', '2004-07-19', 'female', 'Information Technology', 'IT-2'),
            ('Mohit Shah',        'mohit.shah@example.com',         '9800000009', '2005-09-05', 'male',   'Information Technology', 'IT-2'),
            ('Anjali Desai',      'anjali.desai@example.com',       '9800000010', '2004-05-08', 'female', 'Information Technology', 'IT-2'),
            ('Sam Wilson',        'sam.wilson@example.com',         '9800000011', '2004-05-06', 'male',   'Information Technology', 'IT-3'),
            ('Kunal Patel',       'kunal.patel@example.com',        '9800000012', '2005-04-09', 'male',   'Information Technology', 'IT-3'),
            ('Pooja Mehta',       'pooja.mehta@example.com',        '9800000013', '2004-04-06', 'female', 'Information Technology', 'IT-3'),
            ('Rohan Shah',        'rohan.shah@example.com',         '9800000014', '2004-06-04', 'male',   'Information Technology', 'IT-3'),
            ('Nidhi Joshi',       'nidhi.joshi@example.com',        '9800000015', '2004-01-10', 'female', 'Information Technology', 'IT-3'),
            ('Harshil Mistry',    'harshil.mistry@example.com',     '9800000016', '2005-06-16', 'male',   'Information Technology', 'IT-4'),
            ('Jash Prajapati',    'jash.prajapati@example.com',     '9800000017', '2005-02-15', 'male',   'Information Technology', 'IT-4'),
            ('Rashi Patel',       'rashi.patel@example.com',        '9800000018', '2004-07-04', 'female', 'Information Technology', 'IT-4'),
            ('Smriti Rana',       'smriti.rana@example.com',        '9800000019', '2005-08-07', 'female', 'Information Technology', 'IT-4'),
            ('Tanvi Patel',       'tanvi.patel@example.com',        '9800000020', '2005-09-04', 'female', 'Information Technology', 'IT-4'),
            # ── 20–49: SUBMITTED (30) ──
            ('Ananya Patel',      'ananya.patel@example.com',       '9800000021', '2004-10-02', 'female', 'Computer Engineering',   'CE-1'),
            ('Myra Bhatt',        'myra.bhatt@example.com',         '9800000022', '2004-05-18', 'female', 'Computer Engineering',   'CE-1'),
            ('Aarav Patel',       'aarav.patel@example.com',        '9800000023', '2004-08-21', 'male',   'Computer Engineering',   'CE-1'),
            ('Saanvi Desai',      'saanvi.desai@example.com',       '9800000024', '2004-10-14', 'female', 'Computer Engineering',   'CE-1'),
            ('Krishna Desai',     'krishna.desai@example.com',      '9800000025', '2004-04-04', 'female', 'Computer Engineering',   'CE-1'),
            ('Meera Trivedi',     'meera.trivedi@example.com',      '9800000026', '2004-06-22', 'female', 'Computer Engineering',   'CE-2'),
            ('Krishna Joshi',     'krishna.joshi@example.com',      '9800000027', '2004-05-06', 'female', 'Computer Engineering',   'CE-2'),
            ('Shaurya Trivedi',   'shaurya.trivedi@example.com',    '9800000028', '2004-03-25', 'male',   'Computer Engineering',   'CE-2'),
            ('Ananya Mehta',      'ananya.mehta@example.com',       '9800000029', '2004-08-28', 'female', 'Computer Engineering',   'CE-2'),
            ('Arjun Mistry',      'arjun.mistry@example.com',       '9800000030', '2004-06-26', 'male',   'Computer Engineering',   'CE-2'),
            ('Krishna Trivedi',   'krishna.trivedi@example.com',    '9800000031', '2004-11-14', 'female', 'Computer Engineering',   'CE-3'),
            ('Aarav Desai',       'aarav.desai@example.com',        '9800000032', '2004-06-17', 'male',   'Computer Engineering',   'CE-3'),
            ('Myra Prajapati',    'myra.prajapati@example.com',     '9800000033', '2004-04-07', 'female', 'Computer Engineering',   'CE-3'),
            ('Reyansh Desai',     'reyansh.desai@example.com',      '9800000034', '2004-12-17', 'male',   'Computer Engineering',   'CE-3'),
            ('Aditya Joshi',      'aditya.joshi@example.com',       '9800000035', '2004-07-14', 'male',   'Computer Engineering',   'CE-3'),
            ('Shaurya Trivedi',   'shaurya.trivedi2@example.com',   '9800000036', '2004-01-11', 'male',   'Computer Engineering',   'CE-4'),
            ('Shaurya Desai',     'shaurya.desai@example.com',      '9800000037', '2004-03-25', 'male',   'Computer Engineering',   'CE-4'),
            ('Krishna Prajapati', 'krishna.prajapati@example.com',  '9800000038', '2004-12-14', 'female', 'Computer Engineering',   'CE-4'),
            ('Aditya Rana',       'aditya.rana@example.com',        '9800000039', '2004-11-06', 'male',   'Computer Engineering',   'CE-4'),
            ('Vivaan Patel',      'vivaan.patel@example.com',       '9800000040', '2004-09-17', 'male',   'Computer Engineering',   'CE-4'),
            ('Meera Bhatt',       'meera.bhatt@example.com',        '9800000041', '2004-03-23', 'female', 'Mechanical Engineering', 'ME-1'),
            ('Navya Prajapati',   'navya.prajapati@example.com',    '9800000042', '2004-12-23', 'female', 'Mechanical Engineering', 'ME-1'),
            ('Ananya Bhatt',      'ananya.bhatt@example.com',       '9800000043', '2004-11-24', 'female', 'Mechanical Engineering', 'ME-1'),
            ('Diya Mehta',        'diya.mehta@example.com',         '9800000044', '2004-01-27', 'female', 'Mechanical Engineering', 'ME-1'),
            ('Aadhya Joshi',      'aadhya.joshi@example.com',       '9800000045', '2004-08-08', 'female', 'Mechanical Engineering', 'ME-1'),
            ('Reyansh Desai',     'reyansh.desai2@example.com',     '9800000046', '2004-04-03', 'male',   'Mechanical Engineering', 'ME-2'),
            ('Krishna Bhatt',     'krishna.bhatt@example.com',      '9800000047', '2004-05-04', 'female', 'Mechanical Engineering', 'ME-2'),
            ('Vihaan Trivedi',    'vihaan.trivedi@example.com',     '9800000048', '2004-11-11', 'male',   'Mechanical Engineering', 'ME-2'),
            ('Aditya Mistry',     'aditya.mistry@example.com',      '9800000049', '2004-07-28', 'male',   'Mechanical Engineering', 'ME-2'),
            ('Arjun Shah',        'arjun.shah@example.com',         '9800000050', '2004-01-14', 'male',   'Mechanical Engineering', 'ME-2'),
            # ── 50–79: APPROVED (30) ──
            ('Shaurya Shah',      'shaurya.shah@example.com',       '9800000051', '2004-09-17', 'male',   'Mechanical Engineering', 'ME-3'),
            ('Vivaan Shah',       'vivaan.shah@example.com',        '9800000052', '2004-04-19', 'male',   'Mechanical Engineering', 'ME-3'),
            ('Riya Shah',         'riya.shah2@example.com',         '9800000053', '2004-03-01', 'female', 'Mechanical Engineering', 'ME-3'),
            ('Diya Desai',        'diya.desai@example.com',         '9800000054', '2004-12-24', 'female', 'Mechanical Engineering', 'ME-3'),
            ('Aditya Shah',       'aditya.shah@example.com',        '9800000055', '2004-09-20', 'male',   'Mechanical Engineering', 'ME-3'),
            ('Reyansh Rana',      'reyansh.rana@example.com',       '9800000056', '2004-12-13', 'male',   'Mechanical Engineering', 'ME-4'),
            ('Myra Desai',        'myra.desai@example.com',         '9800000057', '2004-09-17', 'female', 'Mechanical Engineering', 'ME-4'),
            ('Kiara Desai',       'kiara.desai@example.com',        '9800000058', '2004-10-08', 'female', 'Mechanical Engineering', 'ME-4'),
            ('Shaurya Shah',      'shaurya.shah2@example.com',      '9800000059', '2004-03-12', 'male',   'Mechanical Engineering', 'ME-4'),
            ('Atharva Shah',      'atharva.shah@example.com',       '9800000060', '2004-08-10', 'male',   'Mechanical Engineering', 'ME-4'),
            ('Kiara Mehta',       'kiara.mehta@example.com',        '9800000061', '2004-10-02', 'female', 'Civil Engineering',      'CI-1'),
            ('Navya Trivedi',     'navya.trivedi@example.com',      '9800000062', '2004-11-04', 'female', 'Civil Engineering',      'CI-1'),
            ('Shaurya Bhatt',     'shaurya.bhatt@example.com',      '9800000063', '2004-08-02', 'male',   'Civil Engineering',      'CI-1'),
            ('Ananya Trivedi',    'ananya.trivedi@example.com',     '9800000064', '2004-05-13', 'female', 'Civil Engineering',      'CI-1'),
            ('Saanvi Patel',      'saanvi.patel@example.com',       '9800000065', '2004-05-12', 'female', 'Civil Engineering',      'CI-1'),
            ('Arjun Mistry',      'arjun.mistry2@example.com',      '9800000066', '2004-06-15', 'male',   'Civil Engineering',      'CI-2'),
            ('Saanvi Prajapati',  'saanvi.prajapati@example.com',   '9800000067', '2004-09-09', 'female', 'Civil Engineering',      'CI-2'),
            ('Reyansh Trivedi',   'reyansh.trivedi@example.com',    '9800000068', '2004-07-21', 'male',   'Civil Engineering',      'CI-2'),
            ('Myra Desai',        'myra.desai2@example.com',        '9800000069', '2004-05-06', 'female', 'Civil Engineering',      'CI-2'),
            ('Myra Trivedi',      'myra.trivedi@example.com',       '9800000070', '2004-11-08', 'female', 'Civil Engineering',      'CI-2'),
            ('Aditya Patel',      'aditya.patel@example.com',       '9800000071', '2004-09-08', 'male',   'Civil Engineering',      'CI-3'),
            ('Ishaan Desai',      'ishaan.desai@example.com',       '9800000072', '2004-12-18', 'male',   'Civil Engineering',      'CI-3'),
            ('Riya Mistry',       'riya.mistry@example.com',        '9800000073', '2004-09-01', 'female', 'Civil Engineering',      'CI-3'),
            ('Navya Rana',        'navya.rana@example.com',         '9800000074', '2004-04-28', 'female', 'Civil Engineering',      'CI-3'),
            ('Shaurya Mehta',     'shaurya.mehta@example.com',      '9800000075', '2004-12-11', 'male',   'Civil Engineering',      'CI-3'),
            ('Arjun Prajapati',   'arjun.prajapati@example.com',    '9800000076', '2004-08-04', 'male',   'Civil Engineering',      'CI-4'),
            ('Reyansh Prajapati', 'reyansh.prajapati@example.com',  '9800000077', '2004-04-28', 'male',   'Civil Engineering',      'CI-4'),
            ('Vihaan Desai',      'vihaan.desai@example.com',       '9800000078', '2004-07-16', 'male',   'Civil Engineering',      'CI-4'),
            ('Krishna Mistry',    'krishna.mistry@example.com',     '9800000079', '2004-04-08', 'female', 'Civil Engineering',      'CI-4'),
            ('Myra Mehta',        'myra.mehta@example.com',         '9800000080', '2004-08-23', 'female', 'Civil Engineering',      'CI-4'),
            # ── 80–99: UNDER REVIEW (20) ──
            ('Ananya Mistry',     'ananya.mistry@example.com',      '9800000081', '2004-11-27', 'female', 'Electrical Engineering', 'EE-1'),
            ('Vivaan Shah',       'vivaan.shah2@example.com',       '9800000082', '2004-01-20', 'male',   'Electrical Engineering', 'EE-1'),
            ('Aditya Mistry',     'aditya.mistry2@example.com',     '9800000083', '2004-01-18', 'male',   'Electrical Engineering', 'EE-1'),
            ('Navya Joshi',       'navya.joshi@example.com',        '9800000084', '2004-12-03', 'female', 'Electrical Engineering', 'EE-1'),
            ('Vivaan Joshi',      'vivaan.joshi@example.com',       '9800000085', '2004-12-15', 'male',   'Electrical Engineering', 'EE-1'),
            ('Vivaan Rana',       'vivaan.rana@example.com',        '9800000086', '2004-09-08', 'male',   'Electrical Engineering', 'EE-2'),
            ('Reyansh Bhatt',     'reyansh.bhatt@example.com',      '9800000087', '2004-11-13', 'male',   'Electrical Engineering', 'EE-2'),
            ('Diya Joshi',        'diya.joshi@example.com',         '9800000088', '2004-11-18', 'female', 'Electrical Engineering', 'EE-2'),
            ('Kiara Shah',        'kiara.shah@example.com',         '9800000089', '2004-04-16', 'female', 'Electrical Engineering', 'EE-2'),
            ('Vivaan Trivedi',    'vivaan.trivedi@example.com',     '9800000090', '2004-11-13', 'male',   'Electrical Engineering', 'EE-2'),
            ('Navya Prajapati',   'navya.prajapati2@example.com',   '9800000091', '2004-08-25', 'female', 'Electrical Engineering', 'EE-3'),
            ('Shaurya Mistry',    'shaurya.mistry@example.com',     '9800000092', '2004-08-11', 'male',   'Electrical Engineering', 'EE-3'),
            ('Diya Joshi',        'diya.joshi2@example.com',        '9800000093', '2004-05-07', 'female', 'Electrical Engineering', 'EE-3'),
            ('Meera Trivedi',     'meera.trivedi2@example.com',     '9800000094', '2004-08-22', 'female', 'Electrical Engineering', 'EE-3'),
            ('Shaurya Patel',     'shaurya.patel@example.com',      '9800000095', '2004-06-09', 'male',   'Electrical Engineering', 'EE-3'),
            ('Krishna Mehta',     'krishna.mehta@example.com',      '9800000096', '2004-12-01', 'female', 'Electrical Engineering', 'EE-4'),
            ('Meera Rana',        'meera.rana@example.com',         '9800000097', '2004-05-07', 'female', 'Electrical Engineering', 'EE-4'),
            ('Atharva Patel',     'atharva.patel@example.com',      '9800000098', '2004-05-17', 'male',   'Electrical Engineering', 'EE-4'),
            ('Riya Desai',        'riya.desai@example.com',         '9800000099', '2004-11-08', 'female', 'Electrical Engineering', 'EE-4'),
            ('Atharva Bhatt',     'atharva.bhatt@example.com',      '9800000100', '2004-01-10', 'male',   'Electrical Engineering', 'EE-4'),
            # ── 100–119: REJECTED (20) ──
            ('Riya Rana',         'riya.rana@example.com',          '9800000101', '2004-10-06', 'female', 'Software Development',   'SD-1'),
            ('Vivaan Patel',      'vivaan.patel2@example.com',      '9800000102', '2004-11-09', 'male',   'Software Development',   'SD-1'),
            ('Krishna Mistry',    'krishna.mistry2@example.com',    '9800000103', '2004-10-05', 'female', 'Software Development',   'SD-1'),
            ('Ishaan Mehta',      'ishaan.mehta@example.com',       '9800000104', '2004-09-11', 'male',   'Software Development',   'SD-1'),
            ('Krishna Joshi',     'krishna.joshi2@example.com',     '9800000105', '2004-03-06', 'female', 'Software Development',   'SD-1'),
            ('Krishna Prajapati', 'krishna.prajapati2@example.com', '9800000106', '2004-07-21', 'female', 'Software Development',   'SD-2'),
            ('Vihaan Shah',       'vihaan.shah@example.com',        '9800000107', '2004-02-19', 'male',   'Software Development',   'SD-2'),
            ('Aarav Mistry',      'aarav.mistry@example.com',       '9800000108', '2004-12-05', 'male',   'Software Development',   'SD-2'),
            ('Myra Mistry',       'myra.mistry@example.com',        '9800000109', '2004-01-23', 'female', 'Software Development',   'SD-2'),
            ('Arjun Prajapati',   'arjun.prajapati2@example.com',   '9800000110', '2004-05-16', 'male',   'Software Development',   'SD-2'),
            ('Meera Joshi',       'meera.joshi@example.com',        '9800000111', '2004-05-01', 'female', 'Software Development',   'SD-3'),
            ('Aarav Mehta',       'aarav.mehta@example.com',        '9800000112', '2004-10-05', 'male',   'Software Development',   'SD-3'),
            ('Riya Patel',        'riya.patel@example.com',         '9800000113', '2004-11-08', 'female', 'Software Development',   'SD-3'),
            ('Ananya Trivedi',    'ananya.trivedi2@example.com',    '9800000114', '2004-01-14', 'female', 'Software Development',   'SD-3'),
            ('Krishna Bhatt',     'krishna.bhatt2@example.com',     '9800000115', '2004-07-15', 'female', 'Software Development',   'SD-3'),
            ('Navya Shah',        'navya.shah@example.com',         '9800000116', '2004-09-24', 'female', 'Software Development',   'SD-4'),
            ('Shaurya Desai',     'shaurya.desai2@example.com',     '9800000117', '2004-06-27', 'male',   'Software Development',   'SD-4'),
            ('Aarav Joshi',       'aarav.joshi@example.com',        '9800000118', '2004-07-22', 'male',   'Software Development',   'SD-4'),
            ('Reyansh Trivedi',   'reyansh.trivedi2@example.com',   '9800000119', '2004-02-07', 'male',   'Software Development',   'SD-4'),
            ('Reyansh Prajapati', 'reyansh.prajapati2@example.com', '9800000120', '2004-04-17', 'male',   'Software Development',   'SD-4'),
        ]

        created = 0
        updated = 0
        skipped = 0
        missing_depts = set()
        missing_classes = set()

        # Use admin user as reviewer for approved / under_review / rejected records
        admin_user = self.env.ref('base.user_admin')

        for idx, (name, email, phone, dob, gender, dept_name, class_name) in enumerate(SAMPLE_DATA):
            state = get_state(idx)

            # Cycle through pools
            g_name, g_phone      = GUARDIAN_DATA[idx % len(GUARDIAN_DATA)]
            address              = ADDRESSES[idx % len(ADDRESSES)]
            prev_school, prev_pct = PREV_SCHOOLS[idx % len(PREV_SCHOOLS)]

            dept = self.env['school.department'].search([('name', '=', dept_name)], limit=1)
            if not dept:
                missing_depts.add(dept_name)
                skipped += 1
                continue

            cls = self.env['student.class'].search([('name', '=', class_name)], limit=1)
            if not cls:
                missing_classes.add(class_name)

            # Review / rejection fields
            reviewed_by      = False
            review_date      = False
            rejection_reason = False

            if state in ('approved', 'rejected', 'under_review'):
                reviewed_by = admin_user.id
                # Spread review dates across March 2026
                review_day  = (idx % 26) + 1
                review_date = dt(2026, 3, review_day)

            if state == 'rejected':
                rejection_reason = REJECTION_REASONS[idx % len(REJECTION_REASONS)]

            vals = {
                'name':                name,
                'email':               email,
                'phone':               phone,
                'dob':                 dob,
                'gender':              gender,
                'department_id':       dept.id,
                'class_id':            cls.id if cls else False,
                'academic_year':       '2025-2026',
                'previous_school':     prev_school,
                'previous_percentage': prev_pct,
                'guardian_name':       g_name,
                'guardian_phone':      g_phone,
                'address':             address,
                'state':               state,
                'reviewed_by':         reviewed_by,
                'review_date':         review_date,
                'rejection_reason':    rejection_reason,
            }

            existing = self.search([('email', '=', email)], limit=1)
            if existing:
                if existing.state == 'draft':
                    existing.write(vals)
                    updated += 1
                else:
                    skipped += 1
                continue

            self.create(vals)
            created += 1

        # Build summary message
        msg_parts = []
        if created:
            msg_parts.append(f'{created} new records created')
        if updated:
            msg_parts.append(f'{updated} draft records updated')
        if skipped:
            msg_parts.append(f'{skipped} skipped (already exist)')
        if missing_depts:
            msg_parts.append(f'Missing departments: {", ".join(sorted(missing_depts))}')
        if missing_classes:
            msg_parts.append(f'Classes not found (left blank): {", ".join(sorted(missing_classes))}')

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Sample Admissions Generated',
                'message': '. '.join(msg_parts) or 'Nothing to do.',
                'type': 'success' if (created or updated) else 'warning',
                'sticky': True,
            }
        }