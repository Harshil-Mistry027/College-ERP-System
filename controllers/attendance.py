from odoo import http, fields
from odoo.http import request
from datetime import datetime, time, timedelta

class AttendanceController(http.Controller):

    @http.route('/scan/attendance/<string:token>', type='http', auth='user', website=True)
    def scan_attendance(self, token, **kw):

        timetable = request.env['school.timetable'].sudo().search(
            [('qr_token', '=', token), ('qr_active', '=', True)],
            limit=1
        )

        if not timetable:
            return "QR expired or not active"

        from datetime import datetime, time, timedelta

        now = datetime.now()

        start_hour = int(timetable.start_time)
        start_min = int(round((timetable.start_time % 1) * 60))

        end_hour = int(timetable.end_time)
        end_min = int(round((timetable.end_time % 1) * 60))

        start = datetime.combine(
            now.date(),
            time(start_hour, start_min)
        ) - timedelta(minutes=10)

        end = datetime.combine(
            now.date(),
            time(end_hour, end_min)
        ) + timedelta(minutes=10)

        print("NOW:", now)
        print("START:", start)
        print("END:", end)

        # if not (start <= now <= end):
        #     return "QR expired or not active"

        # STUDENT DETECTION
        student = request.env['student.student'].sudo().search(
            [('user_id', '=', request.env.user.id)],
            limit=1
        )

        if not student:
            return "Student not found"


        # CREATE ATTENDANCE (ONCE)
        attendance_table = request.env['student.attendance.table'].sudo().search([
            ('class_id', '=', timetable.class_id.id),
            ('date', '=', fields.Date.today())
        ], limit=1)

        if attendance_table:

            attendance_line = request.env['student.attendance.line'].sudo().search([
                ('attendance_table_id', '=', attendance_table.id),
                ('student_id', '=', student.id)
            ], limit=1)

            if attendance_line:
                attendance_line.write({
                    'morning': True
                })

        return "Attendance marked successfully"
