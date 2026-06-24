from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError
from datetime import date, timedelta
import re


class LibraryBook(models.Model):
    _name = 'library.book'
    _description = 'Library Book'
    _rec_name = 'title'
    _order = 'title'

    title = fields.Char(string="Book Title", required=True)
    author = fields.Char(string="Author", required=True)
    isbn = fields.Char(string="ISBN")
    publisher = fields.Char(string="Publisher")
    edition = fields.Char(string="Edition")
    subject_id = fields.Many2one('student.subject', string="Subject")
    department_id = fields.Many2one('school.department', string="Department")
    category = fields.Selection([
        ('textbook', 'Textbook'),
        ('reference', 'Reference'),
        ('novel', 'Novel'),
        ('magazine', 'Magazine'),
        ('journal', 'Journal'),
        ('other', 'Other'),
    ], string="Category", default='textbook')

    total_copies = fields.Integer(string="Total Copies", default=1)
    available_copies = fields.Integer(
        string="Available Copies", compute="_compute_available", store=True
    )
    issued_copies = fields.Integer(
        string="Issued Copies", compute="_compute_available", store=True
    )
    issue_ids = fields.One2many('library.issue', 'book_id', string="Issue Records")
    rack_no = fields.Char(string="Rack / Shelf No")
    status = fields.Selection([
        ('available', 'Available'),
        ('unavailable', 'Unavailable'),
    ], string="Status", compute="_compute_status", store=True)

    image = fields.Image(string="Cover Image")

    _sql_constraints = [
        ('unique_isbn', 'unique(isbn)', 'ISBN must be unique!')
    ]

    @api.depends('issue_ids', 'issue_ids.state', 'total_copies')
    def _compute_available(self):
        for rec in self:
            issued = len(rec.issue_ids.filtered(lambda i: i.state == 'issued'))
            rec.issued_copies = issued
            rec.available_copies = max(0, rec.total_copies - issued)

    @api.depends('available_copies')
    def _compute_status(self):
        for rec in self:
            rec.status = 'available' if rec.available_copies > 0 else 'unavailable'

    @api.constrains('title')
    def _check_title(self):
        for rec in self:
            if not rec.title or not rec.title.strip():
                raise ValidationError("Book Title is required.")
            if len(rec.title.strip()) < 2:
                raise ValidationError("Book Title must be at least 2 characters.")

    @api.constrains('author')
    def _check_author(self):
        for rec in self:
            if not rec.author or not rec.author.strip():
                raise ValidationError("Author name is required.")
            if not re.match(r"^[A-Za-z\s\.\'\-\,]+$", rec.author.strip()):
                raise ValidationError("Author name can only contain letters, spaces, dots, commas, apostrophes, and hyphens.")

    @api.constrains('isbn')
    def _check_isbn(self):
        for rec in self:
            if rec.isbn:
                clean = re.sub(r'[\-\s]', '', rec.isbn.strip())
                if not clean.isdigit() or len(clean) not in (10, 13):
                    raise ValidationError("ISBN must be 10 or 13 digits (hyphens/spaces allowed). Example: 978-3-16-148410-0")

    @api.constrains('total_copies')
    def _check_total_copies(self):
        for rec in self:
            if rec.total_copies < 1:
                raise ValidationError("Total Copies must be at least 1.")
            if rec.total_copies > 1000:
                raise ValidationError("Total Copies seems too high (max 1000).")

    @api.model
    def action_generate_sample_books(self):
        """
        Generate sample library books for all 6 departments.
        Each book is linked to an active subject and department.
        Skips books whose ISBN already exists.
        """

        # (title, author, isbn, publisher, edition, category, rack_no, dept_name, subject_code, copies)
        SAMPLE_BOOKS = [
            # ── INFORMATION TECHNOLOGY ──────────────────────────────────────
            ('Introduction to Programming', 'Bjarne Stroustrup', 'IT-ISBN-001', 'Pearson', '3rd', 'textbook', 'IT-A1', 'Information Technology', 'IT101', 5),
            ('Discrete Mathematics & Its Applications', 'Kenneth Rosen', 'IT-ISBN-002', 'McGraw Hill', '7th', 'textbook', 'IT-A2', 'Information Technology', 'IT102', 4),
            ('University Physics', 'Young & Freedman', 'IT-ISBN-003', 'Pearson', '14th', 'textbook', 'IT-A3', 'Information Technology', 'IT103', 3),
            ('Digital Electronics Principles', 'Floyd', 'IT-ISBN-004', 'Pearson', '10th', 'textbook', 'IT-A4', 'Information Technology', 'IT104', 4),
            ('Data Structures Using C', 'Aaron Tenenbaum', 'IT-ISBN-005', 'PHI', '2nd', 'textbook', 'IT-B1', 'Information Technology', 'IT201', 5),
            ('Database System Concepts', 'Silberschatz', 'IT-ISBN-006', 'McGraw Hill', '7th', 'textbook', 'IT-B2', 'Information Technology', 'IT301', 4),
            ('Computer Networks', 'Andrew Tanenbaum', 'IT-ISBN-007', 'Pearson', '5th', 'textbook', 'IT-B3', 'Information Technology', 'IT401', 3),
            ('The Web Application Hackers Handbook', 'Stuttard', 'IT-ISBN-008', 'Wiley', '2nd', 'reference', 'IT-C1', 'Information Technology', 'IT402', 2),
            ('Core Java Volume I', 'Cay Horstmann', 'IT-ISBN-009', 'Prentice Hall', '11th', 'textbook', 'IT-C2', 'Information Technology', 'IT403', 5),
            ('Pattern Recognition & Machine Learning', 'Bishop', 'IT-ISBN-010', 'Springer', '1st', 'textbook', 'IT-C3', 'Information Technology', 'IT501', 3),
            ('Cloud Computing: Concepts & Technology', 'Erl', 'IT-ISBN-011', 'Prentice Hall', '1st', 'textbook', 'IT-D1', 'Information Technology', 'IT502', 4),
            ('Cybersecurity Essentials', 'Easttom', 'IT-ISBN-012', 'McGraw Hill', '2nd', 'reference', 'IT-D2', 'Information Technology', 'IT503', 3),
            ('Artificial Intelligence: A Modern Approach', 'Russell & Norvig', 'IT-ISBN-013', 'Pearson', '4th', 'textbook', 'IT-D3', 'Information Technology', 'IT504', 4),
            ('Big Data: Principles & Best Practices', 'Marz', 'IT-ISBN-014', 'Manning', '1st', 'textbook', 'IT-E1', 'Information Technology', 'IT601', 3),
            ('Internet of Things: A Hands-On Approach', 'Bahga', 'IT-ISBN-015', 'VPT', '1st', 'textbook', 'IT-E2', 'Information Technology', 'IT602', 4),
            ('Blockchain Basics', 'Daniel Drescher', 'IT-ISBN-016', 'Apress', '1st', 'reference', 'IT-E3', 'Information Technology', 'IT701', 3),
            ('Deep Learning', 'Goodfellow', 'IT-ISBN-017', 'MIT Press', '1st', 'textbook', 'IT-F1', 'Information Technology', 'IT702', 2),
            ('Software Engineering', 'Ian Sommerville', 'IT-ISBN-018', 'Pearson', '10th', 'textbook', 'IT-F2', 'Information Technology', 'IT305', 0),
            ('Operating System Concepts', 'Silberschatz', 'IT-ISBN-019', 'Wiley', '10th', 'textbook', 'IT-F3', 'Information Technology', 'IT303', 0),
            ('Compiler Design', 'Aho Lam Sethi Ullman', 'IT-ISBN-020', 'Pearson', '2nd', 'textbook', 'IT-G1', 'Information Technology', 'IT505', 0),

            # ── COMPUTER ENGINEERING ────────────────────────────────────────
            ('The C Programming Language', 'Kernighan & Ritchie', 'CE-ISBN-001', 'Prentice Hall', '2nd', 'textbook', 'CE-A1', 'Computer Engineering', 'CE101', 5),
            ('Higher Engineering Mathematics', 'B.S. Grewal', 'CE-ISBN-002', 'Khanna Publishers', '44th', 'textbook', 'CE-A2', 'Computer Engineering', 'CE102', 4),
            ('Engineering Physics', 'Gaur & Gupta', 'CE-ISBN-003', 'Dhanpat Rai', '9th', 'textbook', 'CE-A3', 'Computer Engineering', 'CE103', 3),
            ('Data Structures & Algorithms in Python', 'Goodrich', 'CE-ISBN-004', 'Wiley', '1st', 'textbook', 'CE-B1', 'Computer Engineering', 'CE201', 5),
            ('Digital Design', 'Morris Mano', 'CE-ISBN-005', 'Pearson', '5th', 'textbook', 'CE-B2', 'Computer Engineering', 'CE202', 4),
            ('Database Management Systems', 'Ramakrishnan', 'CE-ISBN-006', 'McGraw Hill', '3rd', 'textbook', 'CE-C1', 'Computer Engineering', 'CE301', 4),
            ('Computer Organization & Architecture', 'Stallings', 'CE-ISBN-007', 'Pearson', '10th', 'textbook', 'CE-C2', 'Computer Engineering', 'CE302', 3),
            ('Operating Systems: Three Easy Pieces', 'Arpaci-Dusseau', 'CE-ISBN-008', 'Arpaci-Dusseau Books', '1st', 'textbook', 'CE-C3', 'Computer Engineering', 'CE303', 4),
            ('Data Communications & Networking', 'Forouzan', 'CE-ISBN-009', 'McGraw Hill', '5th', 'textbook', 'CE-D1', 'Computer Engineering', 'CE401', 5),
            ('Microprocessor Architecture', 'Yu-Cheng Liu', 'CE-ISBN-010', 'Wiley', '2nd', 'textbook', 'CE-D2', 'Computer Engineering', 'CE402', 3),
            ('Artificial Intelligence', 'Nils Nilsson', 'CE-ISBN-011', 'Morgan Kaufmann', '1st', 'textbook', 'CE-E1', 'Computer Engineering', 'CE501', 4),
            ('Machine Learning: A Probabilistic Perspective', 'Murphy', 'CE-ISBN-012', 'MIT Press', '1st', 'textbook', 'CE-E2', 'Computer Engineering', 'CE502', 3),
            ('Cloud Computing: From Theory to Practice', 'Marinescu', 'CE-ISBN-013', 'Morgan Kaufmann', '2nd', 'textbook', 'CE-E3', 'Computer Engineering', 'CE503', 3),
            ('Introduction to Compilers', 'Cooper', 'CE-ISBN-014', 'Morgan Kaufmann', '2nd', 'textbook', 'CE-F1', 'Computer Engineering', 'CE505', 2),
            ('Big Data Processing with Hadoop', 'Venner', 'CE-ISBN-015', 'Packt', '1st', 'reference', 'CE-F2', 'Computer Engineering', 'CE601', 3),
            ('Mobile Application Development', 'Wei-Meng Lee', 'CE-ISBN-016', 'Wiley', '1st', 'textbook', 'CE-G1', 'Computer Engineering', 'CE603', 4),
            ('Blockchain Revolution', 'Tapscott', 'CE-ISBN-017', 'Portfolio', '1st', 'reference', 'CE-G2', 'Computer Engineering', 'CE701', 2),
            ('Deep Learning with Python', 'Chollet', 'CE-ISBN-018', 'Manning', '2nd', 'textbook', 'CE-G3', 'Computer Engineering', 'CE702', 0),
            ('Software Engineering: A Practitioners Approach', 'Pressman', 'CE-ISBN-019', 'McGraw Hill', '8th', 'textbook', 'CE-H1', 'Computer Engineering', 'CE305', 0),
            ('Discrete Mathematics', 'Tremblay & Manohar', 'CE-ISBN-020', 'McGraw Hill', '1st', 'textbook', 'CE-H2', 'Computer Engineering', 'CE304', 0),

            # ── MECHANICAL ENGINEERING ──────────────────────────────────────
            ('Engineering Mechanics: Statics & Dynamics', 'Meriam & Kraige', 'ME-ISBN-001', 'Wiley', '8th', 'textbook', 'ME-A1', 'Mechanical Engineering', 'ME101', 5),
            ('Advanced Engineering Mathematics', 'Erwin Kreyszig', 'ME-ISBN-002', 'Wiley', '10th', 'textbook', 'ME-A2', 'Mechanical Engineering', 'ME102', 4),
            ('Engineering Thermodynamics', 'P.K. Nag', 'ME-ISBN-003', 'McGraw Hill', '5th', 'textbook', 'ME-B1', 'Mechanical Engineering', 'ME201', 5),
            ('Material Science & Engineering', 'Callister', 'ME-ISBN-004', 'Wiley', '10th', 'textbook', 'ME-B2', 'Mechanical Engineering', 'ME202', 4),
            ('Fluid Mechanics & Hydraulic Machines', 'Modi & Seth', 'ME-ISBN-005', 'Standard Book House', '19th', 'textbook', 'ME-B3', 'Mechanical Engineering', 'ME204', 4),
            ('Machine Design', 'Shigley', 'ME-ISBN-006', 'McGraw Hill', '10th', 'textbook', 'ME-C1', 'Mechanical Engineering', 'ME301', 3),
            ('Heat Transfer', 'Cengel', 'ME-ISBN-007', 'McGraw Hill', '5th', 'textbook', 'ME-C2', 'Mechanical Engineering', 'ME302', 4),
            ('Theory of Machines', 'Rattan', 'ME-ISBN-008', 'McGraw Hill', '3rd', 'textbook', 'ME-C3', 'Mechanical Engineering', 'ME303', 5),
            ('Dynamics of Machinery', 'Wilson & Sadler', 'ME-ISBN-009', 'Pearson', '3rd', 'textbook', 'ME-D1', 'Mechanical Engineering', 'ME401', 3),
            ('Control Systems Engineering', 'Nise', 'ME-ISBN-010', 'Wiley', '7th', 'textbook', 'ME-D2', 'Mechanical Engineering', 'ME402', 3),
            ('Industrial Engineering', 'O.P. Khanna', 'ME-ISBN-011', 'Dhanpat Rai', '1st', 'textbook', 'ME-D3', 'Mechanical Engineering', 'ME403', 4),
            ('CAD/CAM: Computer-Aided Design & Manufacturing', 'Groover', 'ME-ISBN-012', 'Pearson', '4th', 'textbook', 'ME-E1', 'Mechanical Engineering', 'ME405', 3),
            ('Introduction to Robotics', 'Craig', 'ME-ISBN-013', 'Pearson', '3rd', 'textbook', 'ME-E2', 'Mechanical Engineering', 'ME501', 4),
            ('Automobile Engineering', 'Kirpal Singh', 'ME-ISBN-014', 'Standard Publishers', '13th', 'textbook', 'ME-E3', 'Mechanical Engineering', 'ME502', 3),
            ('Refrigeration & Air Conditioning', 'Arora & Domkundwar', 'ME-ISBN-015', 'Dhanpat Rai', '6th', 'textbook', 'ME-F1', 'Mechanical Engineering', 'ME503', 4),
            ('Power Plant Engineering', 'P.K. Nag', 'ME-ISBN-016', 'McGraw Hill', '4th', 'textbook', 'ME-F2', 'Mechanical Engineering', 'ME504', 3),
            ('Finite Element Analysis', 'Chandrupatla', 'ME-ISBN-017', 'Pearson', '4th', 'textbook', 'ME-F3', 'Mechanical Engineering', 'ME505', 3),
            ('Advanced Manufacturing Processes', 'Ghosh & Mallik', 'ME-ISBN-018', 'East-West Press', '2nd', 'textbook', 'ME-G1', 'Mechanical Engineering', 'ME601', 0),
            ('Renewable Energy Engineering', 'Jenkins', 'ME-ISBN-019', 'Cambridge', '2nd', 'reference', 'ME-G2', 'Mechanical Engineering', 'ME602', 0),
            ('Mechatronics', 'W. Bolton', 'ME-ISBN-020', 'Pearson', '5th', 'textbook', 'ME-G3', 'Mechanical Engineering', 'ME603', 0),

            # ── CIVIL ENGINEERING ────────────────────────────────────────────
            ('Engineering Mathematics', 'John Bird', 'CI-ISBN-001', 'Routledge', '8th', 'textbook', 'CI-A1', 'Civil Engineering', 'CI101', 5),
            ('Basic Civil Engineering', 'S.S. Bhavikatti', 'CI-ISBN-002', 'New Age', '1st', 'textbook', 'CI-A2', 'Civil Engineering', 'CI103', 4),
            ('Structural Analysis', 'Bhavikatti', 'CI-ISBN-003', 'Vikas', '5th', 'textbook', 'CI-B1', 'Civil Engineering', 'CI201', 5),
            ('Geotechnical Engineering', 'Venkatramaiah', 'CI-ISBN-004', 'New Age', '3rd', 'textbook', 'CI-B2', 'Civil Engineering', 'CI202', 4),
            ('Engineering Hydrology', 'K. Subramanya', 'CI-ISBN-005', 'McGraw Hill', '4th', 'textbook', 'CI-B3', 'Civil Engineering', 'CI203', 3),
            ('Environmental Engineering', 'Peavy, Rowe & Tchobanoglous', 'CI-ISBN-006', 'McGraw Hill', '1st', 'textbook', 'CI-C1', 'Civil Engineering', 'CI204', 4),
            ('Surveying Vol I', 'B.C. Punmia', 'CI-ISBN-007', 'Laxmi Publications', '16th', 'textbook', 'CI-C2', 'Civil Engineering', 'CI205', 5),
            ('Advanced Structural Analysis', 'Bhavikatti', 'CI-ISBN-008', 'Vikas', '2nd', 'textbook', 'CI-D1', 'Civil Engineering', 'CI301', 3),
            ('Transportation Engineering', 'S.K. Khanna', 'CI-ISBN-009', 'Nem Chand', '17th', 'textbook', 'CI-D2', 'Civil Engineering', 'CI303', 4),
            ('Concrete Technology', 'Neville & Brooks', 'CI-ISBN-010', 'Pearson', '2nd', 'textbook', 'CI-D3', 'Civil Engineering', 'CI304', 4),
            ('Design of Reinforced Concrete Structures', 'Pillai & Menon', 'CI-ISBN-011', 'McGraw Hill', '3rd', 'textbook', 'CI-E1', 'Civil Engineering', 'CI401', 3),
            ('Irrigation Engineering', 'R.K. Sharma', 'CI-ISBN-012', 'Oxford IBH', '1st', 'textbook', 'CI-E2', 'Civil Engineering', 'CI403', 3),
            ('Construction Planning & Management', 'Chitkara', 'CI-ISBN-013', 'McGraw Hill', '1st', 'textbook', 'CI-E3', 'Civil Engineering', 'CI405', 4),
            ('Advanced Structural Design', 'Arlekar', 'CI-ISBN-014', 'PHI', '1st', 'reference', 'CI-F1', 'Civil Engineering', 'CI501', 2),
            ('Foundation Engineering', 'Varghese', 'CI-ISBN-015', 'PHI', '2nd', 'textbook', 'CI-F2', 'Civil Engineering', 'CI502', 3),
            ('Traffic Engineering & Transport Planning', 'Kadiyali', 'CI-ISBN-016', 'Khanna', '8th', 'textbook', 'CI-F3', 'Civil Engineering', 'CI503', 3),
            ('Advanced Environmental Engineering', 'Metcalf & Eddy', 'CI-ISBN-017', 'McGraw Hill', '5th', 'reference', 'CI-G1', 'Civil Engineering', 'CI601', 0),
            ('Advanced Geotechnical Engineering', 'Das & Sivakugan', 'CI-ISBN-018', 'Cengage', '1st', 'textbook', 'CI-G2', 'Civil Engineering', 'CI602', 0),
            ('Advanced Hydrology', 'Subramanya', 'CI-ISBN-019', 'McGraw Hill', '5th', 'textbook', 'CI-G3', 'Civil Engineering', 'CI802', 0),
            ('Research Methodology in Civil Engg', 'Kothari', 'CI-ISBN-020', 'New Age', '4th', 'reference', 'CI-H1', 'Civil Engineering', 'CI702', 3),

            # ── ELECTRICAL ENGINEERING ───────────────────────────────────────
            ('Engineering Mathematics Vol I', 'N.P. Bali', 'EE-ISBN-001', 'Laxmi Publications', '9th', 'textbook', 'EE-A1', 'Electrical Engineering', 'EE101', 5),
            ('Basic Electrical Engineering', 'Kothari & Nagrath', 'EE-ISBN-002', 'McGraw Hill', '3rd', 'textbook', 'EE-A2', 'Electrical Engineering', 'EE103', 5),
            ('Circuit Theory', 'A. Chakrabarti', 'EE-ISBN-003', 'Dhanpat Rai', '7th', 'textbook', 'EE-B1', 'Electrical Engineering', 'EE201', 4),
            ('Electrical Machines', 'I.J. Nagrath', 'EE-ISBN-004', 'McGraw Hill', '6th', 'textbook', 'EE-B2', 'Electrical Engineering', 'EE202', 5),
            ('Electromagnetic Fields', 'Sadiku', 'EE-ISBN-005', 'McGraw Hill', '6th', 'textbook', 'EE-B3', 'Electrical Engineering', 'EE203', 3),
            ('Digital Electronics', 'Floyd', 'EE-ISBN-006', 'Pearson', '11th', 'textbook', 'EE-C1', 'Electrical Engineering', 'EE205', 4),
            ('Power Systems Analysis', 'Stevenson', 'EE-ISBN-007', 'McGraw Hill', '4th', 'textbook', 'EE-C2', 'Electrical Engineering', 'EE302', 4),
            ('Control Systems', 'Nagarath & Gopal', 'EE-ISBN-008', 'New Age', '5th', 'textbook', 'EE-C3', 'Electrical Engineering', 'EE303', 4),
            ('Power Electronics', 'Rashid', 'EE-ISBN-009', 'Cengage', '4th', 'textbook', 'EE-D1', 'Electrical Engineering', 'EE304', 3),
            ('Electrical Measurements', 'Golding & Widdis', 'EE-ISBN-010', 'Pitman', '5th', 'reference', 'EE-D2', 'Electrical Engineering', 'EE305', 3),
            ('Modern Power System Analysis', 'Kothari & Nagrath', 'EE-ISBN-011', 'McGraw Hill', '4th', 'textbook', 'EE-D3', 'Electrical Engineering', 'EE401', 4),
            ('Switchgear & Protection', 'Sunil S. Rao', 'EE-ISBN-012', 'Khanna', '9th', 'textbook', 'EE-E1', 'Electrical Engineering', 'EE402', 4),
            ('Non-Conventional Energy Sources', 'Rai', 'EE-ISBN-013', 'Khanna', '5th', 'textbook', 'EE-E2', 'Electrical Engineering', 'EE403', 3),
            ('High Voltage Engineering', 'Kamaraju', 'EE-ISBN-014', 'McGraw Hill', '4th', 'textbook', 'EE-E3', 'Electrical Engineering', 'EE404', 3),
            ('Microcontrollers & Embedded Systems', 'Mazidi', 'EE-ISBN-015', 'Pearson', '2nd', 'textbook', 'EE-F1', 'Electrical Engineering', 'EE405', 4),
            ('Smart Grid Technology', 'Borlase', 'EE-ISBN-016', 'CRC Press', '2nd', 'reference', 'EE-F2', 'Electrical Engineering', 'EE503', 2),
            ('Industrial Drives & Control', 'Pillai', 'EE-ISBN-017', 'New Age', '3rd', 'textbook', 'EE-F3', 'Electrical Engineering', 'EE502', 3),
            ('Energy Management Handbook', 'Turner', 'EE-ISBN-018', 'CRC Press', '5th', 'reference', 'EE-G1', 'Electrical Engineering', 'EE601', 0),
            ('Advanced Power Electronics', 'Singh', 'EE-ISBN-019', 'PHI', '1st', 'textbook', 'EE-G2', 'Electrical Engineering', 'EE702', 0),
            ('Advanced Control Systems', 'Ghosh', 'EE-ISBN-020', 'Pearson', '1st', 'textbook', 'EE-G3', 'Electrical Engineering', 'EE602', 0),

            # ── SOFTWARE DEVELOPMENT ─────────────────────────────────────────
            ('Clean Code', 'Robert C. Martin', 'SD-ISBN-001', 'Prentice Hall', '1st', 'textbook', 'SD-A1', 'Software Development', 'SD101', 5),
            ('HTML & CSS: Design & Build Websites', 'Jon Duckett', 'SD-ISBN-002', 'Wiley', '1st', 'textbook', 'SD-A2', 'Software Development', 'SD102', 4),
            ('Data Structures & Algorithms Made Easy', 'Narasimha Karumanchi', 'SD-ISBN-003', 'CareerMonk', '5th', 'textbook', 'SD-B1', 'Software Development', 'SD201', 5),
            ('Head First Object Oriented Analysis & Design', 'McLaughlin', 'SD-ISBN-004', 'OReilly', '1st', 'textbook', 'SD-B2', 'Software Development', 'SD202', 4),
            ('Learning SQL', 'Alan Beaulieu', 'SD-ISBN-005', 'OReilly', '3rd', 'textbook', 'SD-B3', 'Software Development', 'SD203', 4),
            ('Dont Make Me Think', 'Steve Krug', 'SD-ISBN-006', 'New Riders', '3rd', 'reference', 'SD-C1', 'Software Development', 'SD204', 3),
            ('JavaScript: The Good Parts', 'Douglas Crockford', 'SD-ISBN-007', 'OReilly', '1st', 'textbook', 'SD-C2', 'Software Development', 'SD301', 5),
            ('Android Programming: Big Nerd Ranch Guide', 'Phillips', 'SD-ISBN-008', 'Big Nerd Ranch', '4th', 'textbook', 'SD-C3', 'Software Development', 'SD302', 4),
            ('The Pragmatic Programmer', 'Hunt & Thomas', 'SD-ISBN-009', 'Addison-Wesley', '2nd', 'textbook', 'SD-D1', 'Software Development', 'SD303', 4),
            ('The Phoenix Project', 'Kim Gene', 'SD-ISBN-010', 'IT Revolution', '3rd', 'reference', 'SD-D2', 'Software Development', 'SD401', 3),
            ('Agile Estimating & Planning', 'Cohn', 'SD-ISBN-011', 'Prentice Hall', '1st', 'textbook', 'SD-D3', 'Software Development', 'SD402', 3),
            ('The Web Application Security Handbook', 'Hope', 'SD-ISBN-012', 'Wiley', '1st', 'reference', 'SD-E1', 'Software Development', 'SD403', 3),
            ('Software Testing Foundations', 'Spillner', 'SD-ISBN-013', 'Rocky Nook', '4th', 'textbook', 'SD-E2', 'Software Development', 'SD404', 4),
            ('Building Microservices', 'Newman', 'SD-ISBN-014', 'OReilly', '2nd', 'textbook', 'SD-E3', 'Software Development', 'SD405', 4),
            ('Hands-On Machine Learning', 'Geron', 'SD-ISBN-015', 'OReilly', '3rd', 'textbook', 'SD-F1', 'Software Development', 'SD501', 3),
            ('Cloud Native Patterns', 'Davis', 'SD-ISBN-016', 'Manning', '1st', 'textbook', 'SD-F2', 'Software Development', 'SD601', 3),
            ('Kubernetes in Action', 'Luksa', 'SD-ISBN-017', 'Manning', '2nd', 'reference', 'SD-F3', 'Software Development', 'SD401', 2),
            ('The Lean Startup', 'Eric Ries', 'SD-ISBN-018', 'Crown Business', '1st', 'reference', 'SD-G1', 'Software Development', 'SD804', 0),
            ('Advanced AI for Developers', 'Rashid', 'SD-ISBN-019', 'Packt', '1st', 'textbook', 'SD-G2', 'Software Development', 'SD802', 0),
            ('Research Methods in Software Engineering', 'Wohlin', 'SD-ISBN-020', 'Springer', '2nd', 'reference', 'SD-G3', 'Software Development', 'SD704', 0),
        ]

        created = 0
        skipped = 0

        # Students per department (from Student_Info excel)
        DEPT_STUDENTS = {
            'Information Technology': [
                'Joy Patel', 'Riya Shah', 'Arjun Mehta', 'Neil Desai', 'Priya Joshi',
                "Jacklien D'Souza", 'Het Mistry', 'Sneha Mehta', 'Mohit Shah', 'Anjali Desai',
                'Sam Wilson', 'Kunal Patel', 'Pooja Mehta', 'Rohan Shah', 'Nidhi Joshi',
                'Harshil Mistry', 'Jash Prajapati', 'Rashi Patel', 'Smriti Rana', 'Tanvi Patel',
            ],
            'Computer Engineering': [
                'Ananya Patel', 'Myra Bhatt', 'Aarav Patel', 'Saanvi Desai', 'Krishna Desai',
                'Meera Trivedi', 'Krishna Joshi', 'Shaurya Trivedi', 'Ananya Mehta', 'Arjun Mistry',
                'Krishna Trivedi', 'Aarav Desai', 'Myra Prajapati', 'Reyansh Desai', 'Aditya Joshi',
                'Shaurya Trivedi', 'Shaurya Desai', 'Krishna Prajapati', 'Aditya Rana', 'Vivaan Patel',
            ],
            'Mechanical Engineering': [
                'Meera Bhatt', 'Navya Prajapati', 'Ananya Bhatt', 'Diya Mehta', 'Aadhya Joshi',
                'Reyansh Desai', 'Krishna Bhatt', 'Vihaan Trivedi', 'Aditya Mistry', 'Arjun Shah',
                'Shaurya Shah', 'Vivaan Shah', 'Riya Shah', 'Diya Desai', 'Aditya Shah',
                'Reyansh Rana', 'Myra Desai', 'Kiara Desai', 'Shaurya Shah', 'Atharva Shah',
            ],
            'Civil Engineering': [
                'Kiara Mehta', 'Navya Trivedi', 'Shaurya Bhatt', 'Ananya Trivedi', 'Saanvi Patel',
                'Arjun Mistry', 'Saanvi Prajapati', 'Reyansh Trivedi', 'Myra Desai', 'Myra Trivedi',
                'Aditya Patel', 'Ishaan Desai', 'Riya Mistry', 'Navya Rana', 'Shaurya Mehta',
                'Arjun Prajapati', 'Reyansh Prajapati', 'Vihaan Desai', 'Krishna Mistry', 'Myra Mehta',
            ],
            'Electrical Engineering': [
                'Ananya Mistry', 'Vivaan Shah', 'Aditya Mistry', 'Navya Joshi', 'Vivaan Joshi',
                'Vivaan Rana', 'Reyansh Bhatt', 'Diya Joshi', 'Kiara Shah', 'Vivaan Trivedi',
                'Navya Prajapati', 'Shaurya Mistry', 'Diya Joshi', 'Meera Trivedi', 'Shaurya Patel',
                'Krishna Mehta', 'Meera Rana', 'Atharva Patel', 'Riya Desai', 'Atharva Bhatt',
            ],
            'Software Development': [
                'Riya Rana', 'Vivaan Patel', 'Krishna Mistry', 'Ishaan Mehta', 'Krishna Joshi',
                'Krishna Prajapati', 'Vihaan Shah', 'Aarav Mistry', 'Myra Mistry', 'Arjun Prajapati',
                'Meera Joshi', 'Aarav Mehta', 'Riya Patel', 'Ananya Trivedi', 'Krishna Bhatt',
                'Navya Shah', 'Shaurya Desai', 'Aarav Joshi', 'Reyansh Trivedi', 'Reyansh Prajapati',
            ],
        }

        # Issue patterns per book index (0-based within dept):
        # Each entry: list of (student_index, issue_date_offset, state)
        # issue_date_offset = days ago from today
        # state: 'issued', 'returned', 'overdue'
        ISSUE_PATTERNS = {
            0:  [(0, 30, 'returned'), (1, 10, 'issued')],
            1:  [(2, 45, 'returned'), (3, 20, 'returned'), (4, 5, 'issued')],
            2:  [(5, 60, 'returned'), (6, 8, 'issued')],
            3:  [(7, 25, 'returned'), (8, 12, 'issued'), (9, 3, 'issued')],
            4:  [(10, 50, 'returned'), (11, 15, 'issued')],
            5:  [(12, 35, 'returned'), (13, 7, 'issued')],
            6:  [(14, 40, 'returned'), (15, 18, 'returned'), (16, 6, 'issued')],
            7:  [(17, 55, 'returned'), (18, 9, 'issued')],
            8:  [(0, 28, 'returned'), (2, 4, 'issued')],
            9:  [(3, 22, 'returned'), (5, 11, 'issued')],
            10: [(6, 33, 'returned'), (7, 20, 'overdue')],
            11: [(8, 17, 'returned'), (9, 25, 'overdue')],
            12: [(10, 42, 'returned'), (11, 16, 'issued')],
            13: [(12, 38, 'returned'), (13, 13, 'issued')],
            14: [(14, 48, 'returned'), (15, 21, 'overdue')],
            15: [(16, 27, 'returned'), (17, 14, 'issued')],
            16: [(18, 52, 'returned'), (19, 2, 'issued')],
            17: [(1, 31, 'returned'), (4, 19, 'overdue')],
            # books 17,18,19 = total_copies=0, no issues needed
        }

        today = date.today()
        Issue = self.env['library.issue']
        issues_created = 0

        for book_idx, (title, author, isbn, publisher, edition, category,
                        rack_no, dept_name, subject_code, copies) in enumerate(SAMPLE_BOOKS):

            dept_book_idx = book_idx % 20  # 0-19 index within each dept

            # Skip if ISBN already exists
            if self.search([('isbn', '=', isbn)], limit=1):
                skipped += 1
                continue

            dept = self.env['school.department'].search(
                [('name', '=', dept_name)], limit=1
            )
            if not dept:
                skipped += 1
                continue

            subject = self.env['student.subject'].search(
                [('code', '=', subject_code)], limit=1
            )

            book = self.create({
                'title': title,
                'author': author,
                'isbn': isbn,
                'publisher': publisher,
                'edition': edition,
                'category': category,
                'rack_no': rack_no,
                'department_id': dept.id,
                'subject_id': subject.id if subject else False,
                'total_copies': copies,
            })
            created += 1

            # Create issue records only for books with copies > 0
            if copies > 0 and dept_book_idx in ISSUE_PATTERNS:
                dept_student_names = DEPT_STUDENTS.get(dept_name, [])
                for (student_idx, days_ago, state) in ISSUE_PATTERNS[dept_book_idx]:
                    if student_idx >= len(dept_student_names):
                        continue
                    student_name = dept_student_names[student_idx]
                    student = self.env['student.student'].search(
                        [('name', '=', student_name)], limit=1
                    )
                    if not student:
                        continue

                    issue_date = today - timedelta(days=days_ago)
                    due_date = issue_date + timedelta(days=14)

                    issue_vals = {
                        'book_id': book.id,
                        'student_id': student.id,
                        'issue_date': issue_date,
                        'state': state,
                    }
                    if state == 'returned':
                        # Return date = due_date or a few days before
                        return_days = max(0, days_ago - 16)
                        issue_vals['return_date'] = today - timedelta(days=return_days)
                    elif state == 'overdue':
                        # Issue date was long enough ago that due_date has passed
                        pass

                    # Only create if student hasn't already borrowed this book (issued state)
                    existing = Issue.search([
                        ('student_id', '=', student.id),
                        ('book_id', '=', book.id),
                        ('state', '=', 'issued'),
                    ], limit=1)
                    if not existing or state != 'issued':
                        Issue.create(issue_vals)
                        issues_created += 1

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Sample Books Generated',
                'message': (
                    f'{created} books created with {issues_created} issue records, '
                    f'{skipped} skipped (already exist or dept not found).'
                ),
                'type': 'success',
                'sticky': False,
            }
        }


class LibraryIssue(models.Model):
    _name = 'library.issue'
    _description = 'Book Issue Record'
    _rec_name = 'display_name'
    _order = 'issue_date desc'

    display_name = fields.Char(
        string="Reference", compute="_compute_display_name", store=True
    )

    book_id = fields.Many2one(
        'library.book', string="Book", required=True, ondelete='cascade'
    )
    student_id = fields.Many2one(
        'student.student', string="Student", required=True
    )
    class_id = fields.Many2one(
        'student.class', string="Class", related='student_id.class_id', store=True
    )
    department_id = fields.Many2one(
        'school.department', related='student_id.department_id', store=True
    )

    issue_date = fields.Date(
        string="Issue Date", default=fields.Date.today, required=True
    )
    due_date = fields.Date(
        string="Due Date", compute="_compute_due_date", store=True
    )
    return_date = fields.Date(string="Return Date")
    issued_by = fields.Many2one(
        'res.users', string="Issued By", default=lambda self: self.env.user
    )

    state = fields.Selection([
        ('issued', 'Issued'),
        ('returned', 'Returned'),
        ('overdue', 'Overdue'),
    ], string="Status", default='issued', tracking=True)

    fine_amount = fields.Float(string="Fine Amount", compute="_compute_fine", store=True)
    fine_per_day = fields.Float(string="Fine Per Day", default=2.0)
    fine_paid = fields.Boolean(string="Fine Paid", default=False)
    remarks = fields.Text(string="Remarks")

    @api.depends('book_id', 'student_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.book_id.title or ''} → {rec.student_id.name or ''}"

    @api.depends('issue_date')
    def _compute_due_date(self):
        for rec in self:
            if rec.issue_date:
                rec.due_date = rec.issue_date + timedelta(days=14)

    @api.depends('due_date', 'return_date', 'state')
    def _compute_fine(self):
        today = date.today()
        for rec in self:
            if rec.state == 'returned' and rec.return_date and rec.due_date:
                overdue_days = (rec.return_date - rec.due_date).days
            elif rec.state in ('issued', 'overdue') and rec.due_date:
                overdue_days = (today - rec.due_date).days
            else:
                overdue_days = 0
            rec.fine_amount = max(0, overdue_days * rec.fine_per_day)

    @api.constrains('student_id', 'book_id')
    def _check_duplicate_issue(self):
        for rec in self:
            existing = self.search([
                ('student_id', '=', rec.student_id.id),
                ('book_id', '=', rec.book_id.id),
                ('state', '=', 'issued'),
                ('id', '!=', rec.id),
            ])
            if existing:
                raise ValidationError(
                    f"{rec.student_id.name} has already borrowed '{rec.book_id.title}' and not returned it yet."
                )

    @api.constrains('issue_date')
    def _check_issue_date(self):
        for rec in self:
            if rec.issue_date and rec.issue_date > date.today():
                raise ValidationError("Issue Date cannot be in the future.")

    @api.constrains('return_date')
    def _check_return_date(self):
        for rec in self:
            if rec.return_date and rec.issue_date and rec.return_date < rec.issue_date:
                raise ValidationError("Return Date cannot be before Issue Date.")

    @api.constrains('fine_per_day')
    def _check_fine_per_day(self):
        for rec in self:
            if rec.fine_per_day < 0:
                raise ValidationError("Fine Per Day cannot be negative.")

    def action_return(self):
        for rec in self:
            if rec.state != 'issued' and rec.state != 'overdue':
                raise UserError("Only issued books can be returned.")
            rec.state = 'returned'
            rec.return_date = date.today()

    def action_mark_overdue(self):
        today = date.today()
        overdue = self.search([
            ('state', '=', 'issued'),
            ('due_date', '<', today),
        ])
        overdue.write({'state': 'overdue'})
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Overdue Updated',
                'message': f'{len(overdue)} book(s) marked as overdue.',
                'type': 'warning',
            }
        }