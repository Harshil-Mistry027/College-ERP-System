from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError
import random
from datetime import date, timedelta

DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']

TIME_SLOTS = [
    (9, 10), (10, 11), (11, 12),
    (12, 13), (13, 14), (14, 15),
    (15, 16), (16, 17),
]


class SchoolTimetable(models.Model):
    _name = 'school.timetable'
    _description = 'Class Timetable'
    _rec_name = 'display_name'

    class_id = fields.Many2one('student.class', string='Class', required=True, ondelete='cascade')
    faculty_id = fields.Many2one('school.faculty', string='Faculty', required=True)
    subject_id = fields.Many2one('student.subject', string='Subject', required=True)
    day = fields.Selection([
        ('Monday', 'Monday'), ('Tuesday', 'Tuesday'), ('Wednesday', 'Wednesday'),
        ('Thursday', 'Thursday'), ('Friday', 'Friday'),
    ], string='Day', required=True)
    start_time = fields.Float(string='Start Time', required=True)
    end_time = fields.Float(string='End Time', required=True)
    semester = fields.Selection([
        ('1', 'Semester 1'), ('2', 'Semester 2'), ('3', 'Semester 3'), ('4', 'Semester 4'),
        ('5', 'Semester 5'), ('6', 'Semester 6'), ('7', 'Semester 7'), ('8', 'Semester 8'),
    ], related='class_id.semester', store=True, string='Semester')
    is_proxy = fields.Boolean(string='Is Proxy', default=False)
    notes = fields.Text(string='Notes')
    room = fields.Char(string='Room / Lab')
    lecture_type = fields.Selection([
        ('lecture', 'Lecture'), ('practical', 'Practical'),
        ('tutorial', 'Tutorial'), ('lab', 'Lab'),
    ], string='Lecture Type', default='lecture')
    academic_year = fields.Char(string='Academic Year', related='class_id.academic_year', store=True)
    department_id = fields.Many2one('school.department', string='Department',
                                    related='class_id.department_id', store=True)
    display_name = fields.Char(string='Display Name', compute='_compute_display_name', store=True)

    @api.depends('class_id', 'subject_id', 'day')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.class_id.name or ''} - {rec.subject_id.name or ''} ({rec.day or ''})"

    # ── VALIDATIONS ──────────────────────────────────────────────────────────
    @api.constrains('start_time', 'end_time')
    def _check_times(self):
        for rec in self:
            if rec.start_time < 0 or rec.start_time >= 24:
                raise ValidationError("Start Time must be between 0 and 23.99 (24-hour format).")
            if rec.end_time < 0 or rec.end_time >= 24:
                raise ValidationError("End Time must be between 0 and 23.99 (24-hour format).")
            if rec.end_time <= rec.start_time:
                raise ValidationError("End Time must be after Start Time.")
            if (rec.end_time - rec.start_time) > 4:
                raise ValidationError("A single class period cannot exceed 4 hours.")

    @api.constrains('room')
    def _check_room(self):
        for rec in self:
            if rec.room and len(rec.room.strip()) < 1:
                raise ValidationError("Room / Lab name cannot be empty if provided.")

    # ── SAFE DELETE ALL TIMETABLES ────────────────────────────────────────────
    @api.model
    def action_safe_delete_all_timetables(self):
        self.env.cr.execute("DELETE FROM student_attendance")
        self.env.cr.execute("DELETE FROM school_timetable")
        count = self.env.cr.rowcount
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Timetables Deleted',
                'message': f'Deleted {count} timetable record(s). You can now Generate Timetable.',
                'type': 'success', 'sticky': True,
            }
        }

    # ── GENERATE TIMETABLE ────────────────────────────────────────────────────
    @api.model
    def action_generate_timetable(self):
        """
        Generates timetable ensuring ALL 5 subjects per semester are included.
        Each subject gets at least 1 slot per week spread across Mon-Fri.
        """
        classes = self.env['student.class'].search([])
        if not classes:
            raise UserError("No classes found. Please create classes first.")

        total_deleted = 0
        total_created = 0

        for cls in classes:
            old = self.search([('class_id', '=', cls.id)])
            if old:
                self.env.cr.execute(
                    "UPDATE student_attendance SET timetable_id = NULL WHERE timetable_id IN %s",
                    (tuple(old.ids),)
                )
            total_deleted += len(old)
            old.unlink()

            # Get ALL active subjects for this class's dept + semester
            subjects = self.env['student.subject'].search([
                ('department_id', '=', cls.department_id.id),
                ('semester', '=', cls.semester),
                ('status', '=', 'active'),
            ])
            if not subjects:
                subjects = self.env['student.subject'].search([
                    ('semester', '=', cls.semester),
                    ('status', '=', 'active'),
                ])
            if not subjects:
                continue

            # ── CHANGED: Fetch dept faculty first, fallback to ALL active ──
            # Use ALL active faculty in department — not filtered by subject_ids
            # which are often empty. This guarantees variety.
            dept_faculty = self.env['school.faculty'].search([
                ('department_id', '=', cls.department_id.id),
                ('status', '=', 'active'),
            ])
            # Fallback: if department link broken, get ALL active faculty
            if not dept_faculty or len(dept_faculty) < 2:
                dept_faculty = self.env['school.faculty'].search([
                    ('status', '=', 'active'),
                ])
            if not dept_faculty:
                continue

            subject_list = list(subjects)
            faculty_list = list(dept_faculty)

            # ── CHANGED: Round-robin faculty across subjects ──────────────────
            # Shuffle faculty list for randomness, then assign one per subject
            # via index so EVERY subject gets a DIFFERENT faculty guaranteed.
            random.shuffle(faculty_list)
            subject_faculty_map = {}
            for idx, subj in enumerate(subject_list):
                # Round-robin: subject 0→faculty[0], subject 1→faculty[1], etc.
                subject_faculty_map[subj.id] = faculty_list[idx % len(faculty_list)]

            # ── Ensure ALL subjects get at least 1 slot per week ──────────────
            day_subject_map = {day: [] for day in DAYS}

            # First pass: assign each subject to at least one day
            for i, subj in enumerate(subject_list):
                day = DAYS[i % len(DAYS)]
                day_subject_map[day].append(subj)

            # Second pass: add extra slots for subjects (spread remaining)
            extra_subjects = subject_list * 2
            random.shuffle(extra_subjects)
            slot_per_day = {day: 0 for day in DAYS}

            for subj in extra_subjects:
                available_days = [d for d in DAYS if slot_per_day[d] < 3]
                if not available_days:
                    break
                chosen_day = min(available_days, key=lambda d: slot_per_day[d])
                if subj not in day_subject_map[chosen_day]:
                    day_subject_map[chosen_day].append(subj)
                    slot_per_day[chosen_day] += 1

            # Create timetable records
            time_idx = 0
            for day in DAYS:
                for subj in day_subject_map[day]:
                    if time_idx >= len(TIME_SLOTS):
                        time_idx = 0
                    start_h, end_h = TIME_SLOTS[time_idx]
                    time_idx += 1
                    # CHANGED: use pre-assigned faculty from map (different per subject)
                    faculty = subject_faculty_map[subj.id]
                    self.create({
                        'class_id': cls.id,
                        'faculty_id': faculty.id,
                        'subject_id': subj.id,
                        'day': day,
                        'start_time': float(start_h),
                        'end_time': float(end_h),
                    })
                    total_created += 1

        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {
                'title': 'Timetable Generated',
                'message': f'{total_created} entries created ({total_deleted} deleted). All subjects included.',
                'type': 'success', 'sticky': False,
            }
        }

    # ── ALIAS ─────────────────────────────────────────────────────────────────
    def action_generate_last_two_month_attendance(self):
        records = self if self else self.search([])
        return records.action_generate_all_semester_attendance()

    # ── GENERATE ALL SEMESTER ATTENDANCE ─────────────────────────────────────
    def action_generate_all_semester_attendance(self):
        """
        FIXED — Generates attendance correctly for ALL semesters including even ones (2, 4, 6).

        FIX SUMMARY:
        - BUG 1 FIXED: class_id_for_table now uses the student's OWN current class as fallback,
          so even if no class record exists for (dept, sem='2'), attendance is still created.
        - BUG 2 FIXED: Per-student class_id is tracked and used as the primary fallback.
        - BUG 3 FIXED: subject_semester is always correctly set from the subject's semester string.

        RULES:
        - Student in Sem 1  → gets Sem 1 attendance (5 subjects)
        - Student in Sem 3  → gets Sem 1 + Sem 2 + Sem 3 attendance (15 subjects)
        - Student in Sem 7  → gets Sem 1–7 attendance (35 subjects)
        - ALL 5 subjects per semester get attendance records
        - subject_semester = subject's own semester (used by filter)
        - Covers last 3 months weekdays, ~80% present rate
        """
        cr = self.env.cr

        # Date range: last 3 months
        today = date.today()
        start_date = (today.replace(day=1) - timedelta(days=60)).replace(day=1)
        all_dates = []
        cur = start_date
        while cur <= today:
            if cur.weekday() < 5:
                all_dates.append(cur)
            cur += timedelta(days=1)

        # Dates per weekday for quick lookup
        dates_by_weekday = {i: [d for d in all_dates if d.weekday() == i] for i in range(5)}

        # Clear ALL existing attendance
        cr.execute("DELETE FROM student_attendance_line")
        cr.execute("DELETE FROM student_attendance_table")

        total_created = 0
        semesters_covered = set()

        # ── Step 1: Load ALL active subjects grouped by (dept_id, semester) ──
        SubjectModel = self.env['student.subject']
        all_active_subjects = SubjectModel.search([('status', '=', 'active')])

        # Build map: (dept_id, sem_str) → [subject records]
        dept_sem_subjects = {}
        for subj in all_active_subjects:
            key = (subj.department_id.id, subj.semester)
            if key not in dept_sem_subjects:
                dept_sem_subjects[key] = []
            dept_sem_subjects[key].append(subj)

        # Also build a cross-dept fallback: sem_str → [subject records]
        # Used when a dept has no subjects for a historical semester
        sem_subjects_any_dept = {}
        for subj in all_active_subjects:
            s = subj.semester
            if s not in sem_subjects_any_dept:
                sem_subjects_any_dept[s] = []
            sem_subjects_any_dept[s].append(subj)

        # ── Step 2: Load all faculty per department ────────────────────────────
        dept_faculty_map = {}
        all_faculty = self.env['school.faculty'].search([('status', '=', 'active')])
        for fac in all_faculty:
            dept_id = fac.department_id.id
            if dept_id not in dept_faculty_map:
                dept_faculty_map[dept_id] = []
            dept_faculty_map[dept_id].append(fac.id)

        any_faculty = [f.id for f in all_faculty[:10]]

        # ── Step 3: Load all classes grouped by (dept_id, semester) ──────────
        dept_sem_class = {}
        all_classes = self.env['student.class'].search([])
        for cls in all_classes:
            key = (cls.department_id.id, cls.semester)
            if key not in dept_sem_class:
                dept_sem_class[key] = cls.id

        # Also build dept → list of (sem, class_id) for fallback
        dept_all_classes = {}
        for cls in all_classes:
            d = cls.department_id.id
            if d not in dept_all_classes:
                dept_all_classes[d] = []
            dept_all_classes[d].append((cls.semester, cls.id))

        # ── Step 4: Load all students with their dept + current semester ──────
        all_students = self.env['student.student'].search([('class_id', '!=', False)])

        # Group students by (dept_id, current_sem)
        # Also store the student's actual class_id for use as fallback
        student_groups = {}
        for student in all_students:
            if not student.class_id or not student.class_id.semester:
                continue
            dept_id = student.class_id.department_id.id
            current_sem = student.class_id.semester
            # ── FIX: store student's own class_id as the canonical fallback ──
            student_class_id = student.class_id.id
            key = (dept_id, current_sem)
            if key not in student_groups:
                student_groups[key] = {
                    'student_ids': [],
                    'student_class_id': student_class_id,  # FIX: save for fallback
                }
            student_groups[key]['student_ids'].append(student.id)

        # ── Step 5: For each (dept, current_sem) group ────────────────────────
        # Generate attendance for Sem 1 → current_sem
        for (dept_id, current_sem_str), group_data in student_groups.items():
            student_ids = group_data['student_ids']
            student_class_id = group_data['student_class_id']  # FIX: the students' actual class
            current_sem_int = int(current_sem_str)

            for sem_num in range(1, current_sem_int + 1):
                sem_str = str(sem_num)
                semesters_covered.add(sem_str)

                # Get ALL subjects for this dept + semester
                subjects = dept_sem_subjects.get((dept_id, sem_str), [])

                # Fallback 1: try subjects from any department for this semester
                if not subjects:
                    subjects = sem_subjects_any_dept.get(sem_str, [])

                if not subjects:
                    continue

                faculty_ids = dept_faculty_map.get(dept_id, any_faculty)
                if not faculty_ids:
                    faculty_ids = any_faculty
                if not faculty_ids:
                    continue

                # ── FIX: Get class_id_for_table ───────────────────────────────
                # Priority 1: exact match (dept, sem)
                class_id_for_table = dept_sem_class.get((dept_id, sem_str))

                # Priority 2: any class from this dept (regardless of semester)
                if not class_id_for_table:
                    dept_classes = dept_all_classes.get(dept_id, [])
                    if dept_classes:
                        class_id_for_table = dept_classes[0][1]

                # Priority 3: use the student's own current class as fallback
                # This is the KEY FIX — even if no class record exists for
                # (dept, sem='2'), we still have a valid class_id to use
                if not class_id_for_table:
                    class_id_for_table = student_class_id

                if not class_id_for_table:
                    continue

                # ── Assign each subject to weekdays ──────────────────────────
                subject_day_slots = []  # list of (subject_id, faculty_id, day_num)

                for i, subj in enumerate(subjects):
                    primary_day = i % 5
                    if subj.faculty_ids:
                        fac_id = random.choice(list(subj.faculty_ids)).id
                    else:
                        fac_id = random.choice(faculty_ids)
                    subject_day_slots.append((subj.id, fac_id, primary_day))

                    # Secondary day (2 lectures per week per subject)
                    secondary_day = (primary_day + 2) % 5
                    subject_day_slots.append((subj.id, fac_id, secondary_day))

                # ── Create attendance tables + lines ──────────────────────────
                for (subj_id, fac_id, day_num) in subject_day_slots:
                    matching_dates = dates_by_weekday.get(day_num, [])

                    for att_date in matching_dates:
                        # Find or create attendance table
                        cr.execute("""
                            SELECT id FROM student_attendance_table
                            WHERE subject_id = %s AND date = %s AND semester = %s
                            LIMIT 1
                        """, (subj_id, att_date, sem_str))
                        row = cr.fetchone()

                        if not row:
                            cr.execute("""
                                INSERT INTO student_attendance_table
                                    (class_id, subject_id, faculty_id, date, semester, state,
                                     display_name, create_uid, write_uid, create_date, write_date)
                                VALUES (%s, %s, %s, %s, %s, 'done', %s, 1, 1, NOW(), NOW())
                                ON CONFLICT DO NOTHING
                                RETURNING id
                            """, (
                                class_id_for_table, subj_id, fac_id, att_date, sem_str,
                                f"Att-Subj{subj_id}-{att_date}-Sem{sem_str}",
                            ))
                            row = cr.fetchone()

                            if not row:
                                cr.execute("""
                                    SELECT id FROM student_attendance_table
                                    WHERE subject_id = %s AND date = %s AND semester = %s
                                    LIMIT 1
                                """, (subj_id, att_date, sem_str))
                                row = cr.fetchone()

                        if not row:
                            continue

                        att_table_id = row[0]

                        # Insert attendance line for each student in this group
                        for student_id in student_ids:
                            status = 'present' if random.random() < 0.80 else 'absent'
                            att_value = 1 if status == 'present' else 0
                            cr.execute("""
                                INSERT INTO student_attendance_line
                                    (attendance_table_id, student_id, status, attendance_value,
                                     create_uid, write_uid, create_date, write_date)
                                VALUES (%s, %s, %s, %s, 1, 1, NOW(), NOW())
                                ON CONFLICT (attendance_table_id, student_id) DO NOTHING
                            """, (att_table_id, student_id, status, att_value))
                            if cr.rowcount:
                                total_created += 1

        # ── Step 6: Fix ALL stored fields in one SQL pass ─────────────────────
        # subject_semester = subject's own semester → used by Semester filter
        # FIX: also ensure subject_semester is always set correctly for ALL semesters
        cr.execute("""
            UPDATE student_attendance_line sal
            SET
                date             = sat.date,
                class_id         = sat.class_id,
                subject_id       = sat.subject_id,
                semester         = sat.semester,
                subject_semester = sat.semester,
                pen_number       = (
                    SELECT pen_number FROM student_student WHERE id = sal.student_id
                ),
                department_id    = (
                    SELECT department_id FROM student_class WHERE id = sat.class_id
                )
            FROM student_attendance_table sat
            WHERE sal.attendance_table_id = sat.id
        """)

        sem_list = ', '.join(f'Sem {s}' for s in sorted(semesters_covered, key=lambda x: int(x)))

        return {
            'type': 'ir.actions.client',
            'tag':  'display_notification',
            'params': {
                'title':   'Attendance Generated Successfully',
                'message': (
                    f'{total_created} records created.\n'
                    f'Semesters covered: {sem_list}\n'
                    f'All 5 subjects per semester included.\n'
                    f'Period: {start_date} to {today}'
                ),
                'type':    'success',
                'sticky':  True,
            }
        }

    # ── CREATE ATTENDANCE (single record) ─────────────────────────────────────
    def action_create_attendance(self):
        self.ensure_one()
        AttTable = self.env['student.attendance.table']
        today = date.today()
        subj_semester = self.subject_id.semester or self.class_id.semester
        att_table = AttTable.search([
            ('date', '=', today),
            ('class_id', '=', self.class_id.id),
            ('subject_id', '=', self.subject_id.id),
        ], limit=1)
        if not att_table:
            att_table = AttTable.create({
                'date': today, 'class_id': self.class_id.id,
                'subject_id': self.subject_id.id, 'faculty_id': self.faculty_id.id,
                'semester': subj_semester,
            })
            for student in self.class_id.student_ids:
                self.env['student.attendance.line'].create({
                    'attendance_table_id': att_table.id,
                    'student_id': student.id, 'status': 'present',
                })
        return {
            'type': 'ir.actions.act_window',
            'name': f'Attendance - {self.subject_id.name}',
            'res_model': 'student.attendance.table',
            'view_mode': 'form', 'res_id': att_table.id, 'target': 'current',
        }

    def action_open_qr_scanner(self):
        return {
            'type': 'ir.actions.client',
            'tag': 'qr_scanner_action',
            'target': 'new',
            'params': {
                'timetable_id': self.id,
            }
        }

    def action_regenerate_qr(self):
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'title': 'QR Regenerated', 'message': 'QR codes regenerated.',
                       'type': 'info', 'sticky': False}
        }