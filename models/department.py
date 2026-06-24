from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import date
import re

class Department(models.Model):
    _name = 'school.department'
    _description = 'Department'
    _rec_name = 'name'

    name = fields.Char(string="Department Name", required=True)
    code = fields.Char(string="Department Code")

    hod_id = fields.Many2one(
        'school.faculty',
        string="Head of Department"
    )

    faculty_ids = fields.One2many(
        'school.faculty',
        'department_id',
        string="Faculty Members"
    )

    faculty_count = fields.Integer(
        string="Faculty Count",
        compute="_compute_faculty_count"
    )

    student_count = fields.Integer(compute="_compute_student_count")
    subject_count = fields.Integer(compute="_compute_subject_count")
    class_count = fields.Integer(compute="_compute_class_count")

    def _compute_student_count(self):
        for rec in self:
            rec.student_count = self.env['student.student'].search_count([
                ('class_id.department_id', '=', rec.id)
            ])

    def _compute_subject_count(self):
        for rec in self:
            rec.subject_count = self.env['student.subject'].search_count([
                ('department_id', '=', rec.id)
            ])

    def _compute_class_count(self):
        for rec in self:
            rec.class_count = self.env['student.class'].search_count([
                ('department_id', '=', rec.id)
            ])

    def _compute_faculty_count(self):
        for rec in self:
            rec.faculty_count = len(rec.faculty_ids)

    def action_view_faculty(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Faculty Members',
            'res_model': 'school.faculty',
            'view_mode': 'list,form',
            'domain': [('department_id', '=', self.id)],
            'target': 'current',
        }

    @api.constrains('name')
    def _check_department_name(self):
        for rec in self:
            if not rec.name or not rec.name.strip():
                raise ValidationError("Department Name is required.")
            if len(rec.name.strip()) < 2:
                raise ValidationError("Department Name must be at least 2 characters.")

    @api.constrains('code')
    def _check_department_code(self):
        for rec in self:
            if rec.code:
                if not re.match(r'^[A-Za-z0-9\-\_]+$', rec.code.strip()):
                    raise ValidationError("Department Code can only contain letters, digits, hyphens, and underscores.")
                if len(rec.code.strip()) > 10:
                    raise ValidationError("Department Code cannot exceed 10 characters.")

    @api.constrains('hod_id')
    def _check_single_hod(self):
        for rec in self:
            if rec.hod_id and rec.hod_id.department_id != rec:
                raise ValidationError("HOD must belong to this department.")

    def action_generate_subjects(self):
        Subject = self.env['student.subject']

        current_year = date.today().year
        next_year = current_year + 1
        academic_year = f"{current_year}-{next_year}"

        department_subjects = {

            "Information Technology": {
                1: ["Programming Fundamentals", "Mathematics I", "Physics", "Basic Electronics",
                    "Communication Skills"],
                2: ["Data Structures", "Mathematics II", "Digital Logic", "OOP", "Environmental Studies"],
                3: ["Database Management Systems", "Computer Organization", "Operating Systems", "Discrete Mathematics",
                    "Software Engineering"],
                4: ["Computer Networks", "Web Technology", "Java Programming", "Microprocessors",
                    "Probability & Statistics"],
                5: ["Machine Learning", "Cloud Computing", "Cyber Security", "AI Fundamentals", "Compiler Design"],
                6: ["Big Data Analytics", "IoT", "Mobile Computing", "Distributed Systems", "DevOps"],
                7: ["Blockchain", "Advanced AI", "Elective I", "Elective II", "Project Phase I"],
                8: ["Project Phase II", "Internship", "Advanced Cyber Security", "Cloud Architecture", "Seminar"]
            },

            "Computer Engineering": {
                1: ["Programming in C", "Mathematics I", "Physics", "Engineering Graphics", "Workshop"],
                2: ["Data Structures", "Digital Electronics", "Mathematics II", "OOP", "Environmental Studies"],
                3: ["DBMS", "Computer Architecture", "Operating Systems", "Discrete Mathematics",
                    "Software Engineering"],
                4: ["Computer Networks", "Microprocessors", "Theory of Computation", "Web Development", "Probability"],
                5: ["Artificial Intelligence", "Machine Learning", "Cloud Computing", "Cyber Security",
                    "Compiler Design"],
                6: ["Big Data", "IoT", "Mobile App Development", "Distributed Systems", "Elective I"],
                7: ["Blockchain", "Deep Learning", "Elective II", "Project Phase I", "Seminar"],
                8: ["Project Phase II", "Internship", "Advanced Networks", "Advanced OS", "Research Methodology"]
            },

            "Mechanical Engineering": {
                1: ["Engineering Mechanics", "Mathematics I", "Physics", "Workshop", "Engineering Drawing"],
                2: ["Thermodynamics", "Material Science", "Mathematics II", "Fluid Mechanics",
                    "Manufacturing Process I"],
                3: ["Machine Design I", "Heat Transfer", "Kinematics of Machines", "Manufacturing Process II",
                    "Engineering Mathematics III"],
                4: ["Dynamics of Machines", "Control Systems", "Industrial Engineering", "Metrology", "CAD/CAM"],
                5: ["Robotics", "Automobile Engineering", "Refrigeration & AC", "Power Plant Engineering",
                    "Finite Element Analysis"],
                6: ["Advanced Manufacturing", "Energy Engineering", "Mechatronics", "Elective I", "Project Phase I"],
                7: ["Advanced Robotics", "Industrial Automation", "Elective II", "Seminar", "Project Phase II"],
                8: ["Internship", "Advanced Design", "Research Methodology", "Elective III", "Final Viva"]
            },

            "Civil Engineering": {
                1: ["Engineering Mathematics I", "Physics", "Basic Civil Engg", "Engineering Drawing", "Workshop"],
                2: ["Structural Analysis I", "Geotechnical Engg I", "Hydrology", "Environmental Engg I", "Surveying I"],
                3: ["Structural Analysis II", "Geotechnical Engg II", "Transportation Engg", "Concrete Technology",
                    "Fluid Mechanics"],
                4: ["Design of Structures", "Environmental Engg II", "Irrigation Engineering", "Surveying II",
                    "Construction Planning"],
                5: ["Advanced Structural Design", "Foundation Engineering", "Traffic Engineering", "Elective I",
                    "Project Phase I"],
                6: ["Advanced Environmental Engg", "Advanced Geotechnical", "Elective II", "Seminar",
                    "Project Phase II"],
                7: ["Internship", "Research Methodology", "Elective III", "Advanced Construction", "Final Viva"],
                8: ["Project Final", "Advanced Hydrology", "Advanced Structures", "Elective IV", "Seminar II"]
            },

            "Electrical Engineering": {
                1: ["Engineering Mathematics I", "Physics", "Basic Electrical Engg", "Workshop", "Engineering Drawing"],
                2: ["Circuit Theory", "Electrical Machines I", "Electromagnetic Field", "Mathematics II",
                    "Digital Electronics"],
                3: ["Electrical Machines II", "Power Systems I", "Control Systems", "Power Electronics",
                    "Measurement & Instrumentation"],
                4: ["Power Systems II", "Switchgear Protection", "Renewable Energy", "High Voltage Engg",
                    "Microcontrollers"],
                5: ["Advanced Power Systems", "Industrial Drives", "Smart Grid", "Elective I", "Project Phase I"],
                6: ["Energy Management", "Advanced Control Systems", "Elective II", "Seminar", "Project Phase II"],
                7: ["Internship", "Advanced Power Electronics", "Elective III", "Research Methodology", "Final Viva"],
                8: ["Project Final", "Advanced Machines", "Elective IV", "Seminar II", "Advanced Protection"]
            },

            "Software Development": {
                1: ["Programming Fundamentals", "Web Basics", "Mathematics I", "Communication Skills",
                    "Computer Fundamentals"],
                2: ["Data Structures", "OOP", "Database Basics", "UI/UX Design", "Operating Systems"],
                3: ["Advanced Web Dev", "Mobile App Dev", "Software Engineering", "Cloud Basics", "API Development"],
                4: ["DevOps", "Agile Methodology", "Cyber Security", "Testing & QA", "Microservices"],
                5: ["Machine Learning", "Advanced Mobile Dev", "Advanced Web Dev", "Elective I", "Project Phase I"],
                6: ["Cloud Architecture", "AI Applications", "Elective II", "Seminar", "Project Phase II"],
                7: ["Internship", "Advanced DevOps", "Elective III", "Research Methodology", "Final Viva"],
                8: ["Project Final", "Advanced AI", "Elective IV", "Startup & Innovation", "Seminar II"]
            }
        }

        for department in self:
            subjects_by_sem = department_subjects.get(department.name, {})

            for semester, subjects in subjects_by_sem.items():
                for index, subject_name in enumerate(subjects, start=1):

                    # Decide subject type automatically
                    if index <= 3:
                        subject_type = 'theory'
                        credits = 4
                    elif index == 4:
                        subject_type = 'practical'
                        credits = 2
                    else:
                        subject_type = 'lab'
                        credits = 2

                    code = f"{department.code[:2].upper()}{semester}{str(index).zfill(2)}"

                    existing = Subject.search([
                        ('code', '=', code),
                        ('department_id', '=', department.id)
                    ], limit=1)

                    if not existing:
                        Subject.create({
                            'name': subject_name,
                            'code': code,
                            'department_id': department.id,
                            'semester': str(semester),
                            'credits': credits,
                            'subject_type': subject_type,
                            'academic_year': academic_year,
                            'status': 'active',
                        })

        return {
            'effect': {
                'fadeout': 'slow',
                'message': 'Real Semester Subjects Generated Successfully!',
                'type': 'rainbow_man'
            }
        }


    def action_auto_assign_subjects(self):

        Subject = self.env['student.subject']
        Class = self.env['student.class']
        Faculty = self.env['school.faculty']

        for department in self:

            subjects = Subject.search([
                ('department_id', '=', department.id)
            ])

            faculty_members = Faculty.search([
                ('department_id', '=', department.id),
                ('status', '=', 'active')
            ])

            for subject in subjects:

                # -----------------------------
                # Assign Classes
                # -----------------------------
                matching_classes = Class.search([
                    ('department_id', '=', department.id),
                    ('semester', '=', subject.semester)
                ])

                if matching_classes:
                    subject.class_ids = [(6, 0, matching_classes.ids)]

                # -----------------------------
                # Assign Faculty
                # -----------------------------
                if faculty_members:
                    # simple rotation logic
                    faculty_to_assign = faculty_members[:1]

                    subject.faculty_ids = [(6, 0, faculty_to_assign.ids)]

        return {
            'effect': {
                'fadeout': 'slow',
                'message': 'Classes & Faculty Assigned Successfully!',
                'type': 'rainbow_man'
            }
        }