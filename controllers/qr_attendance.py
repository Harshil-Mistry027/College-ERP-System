from odoo import http, fields
from odoo.http import request
from datetime import datetime


class QRAttendanceController(http.Controller):

    @http.route('/attendance/scan_qr', type='json', auth='public', csrf=False)
    def scan_qr(self, qr_token, timetable_id=None):

        # FIND STUDENT USING NFC UID
        student = request.env['student.student'].sudo().search([
            ('nfc_uid', '=', qr_token)
        ], limit=1)

        if not student:
            return {'status': 'error', 'message': 'Invalid Student QR'}

        # CHECK IF STUDENT BELONGS TO THE TIMETABLE'S CLASS
        if timetable_id:
            check_timetable = request.env['school.timetable'].sudo().browse(int(timetable_id))
            if check_timetable and student.class_id.id != check_timetable.class_id.id:
                return {
                    'status': 'error',
                    'message': f'❌ {student.name} belongs to {student.class_id.name}, not {check_timetable.class_id.name}. Attendance cannot be marked.'
                }

        now = datetime.now()
        today = now.date()

        # GET TIMETABLE
        timetable = False

        if timetable_id:
            timetable = request.env['school.timetable'].sudo().browse(int(timetable_id))

        if not timetable:
            timetable = request.env['school.timetable'].sudo().search([
                ('class_id', '=', student.class_id.id)
            ], limit=1)

        if not timetable:
            return {'status': 'error', 'message': 'No lecture running'}

        try:
            cr = request.env.cr

            # FIND OR CREATE ATTENDANCE TABLE — match by class + subject + date
            attendance_table = request.env['student.attendance.table'].sudo().search([
                ('class_id', '=', timetable.class_id.id),
                ('subject_id', '=', timetable.subject_id.id),
                ('date', '=', today)
            ], limit=1)

            if not attendance_table:
                # Get semester from subject first, fallback to class
                semester_val = None
                if timetable.subject_id and timetable.subject_id.semester:
                    semester_val = timetable.subject_id.semester
                elif timetable.class_id and timetable.class_id.semester:
                    semester_val = timetable.class_id.semester

                cr.execute("""
                                INSERT INTO student_attendance_table
                                    (class_id, faculty_id, subject_id, date, state, semester,
                                     create_uid, write_uid, create_date, write_date)
                                VALUES (%s, %s, %s, %s, 'draft', %s,
                                        %s, %s, NOW(), NOW())
                                RETURNING id
                            """, (
                    timetable.class_id.id,
                    timetable.faculty_id.id,
                    timetable.subject_id.id,
                    today,
                    semester_val,
                    request.env.uid,
                    request.env.uid,
                ))
                new_id = cr.fetchone()[0]
                attendance_table = request.env['student.attendance.table'].sudo().browse(new_id)

            # CHECK IF STUDENT ALREADY MARKED
            attendance_line = request.env['student.attendance.line'].sudo().search([
                ('attendance_table_id', '=', attendance_table.id),
                ('student_id', '=', student.id)
            ], limit=1)

            if attendance_line:
                if attendance_line.status != 'present':
                    attendance_line.sudo().write({'status': 'present'})
                return {
                    'status': 'success',
                    'message': f'{student.name} already marked present',
                    'attendance_id': attendance_table.id
                }

            request.env['student.attendance.line'].sudo().create({
                'attendance_table_id': attendance_table.id,
                'student_id': student.id,
                'status': 'present',
            })

            # Trigger recompute of semester on the attendance table
            attendance_table._compute_semester()

            return {
                'status': 'success',
                'message': f'✅ {student.name} marked Present',
                'attendance_id': attendance_table.id
            }

        except Exception as e:
            return {'status': 'error', 'message': f'Error: {str(e)}'}