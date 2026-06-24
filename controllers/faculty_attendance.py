from odoo import http, fields
from odoo.http import request
from datetime import datetime


class FacultyAttendanceController(http.Controller):

    # OPEN SCANNER PAGE
    @http.route('/faculty/scanner', type='http', auth='user', website=True)
    def faculty_scanner_page(self):
        return request.render('student_management.faculty_scan_attendance')

    # ── SCAN QR (replaces barcode scan — same logic, reads barcode field from QR content) ──
    @http.route('/faculty/scan_attendance', type='json', auth='user')
    def scan_attendance(self, **post):

        # QR code contains the barcode value — same field, same lookup
        barcode = post.get('barcode') or post.get('qr_code')

        if not barcode:
            return {
                "status": "error",
                "message": "QR Code Not Received"
            }

        faculty = request.env['school.faculty'].sudo().search([
            ('barcode', '=', barcode)
        ], limit=1)

        if not faculty:
            return {
                "status": "error",
                "message": "Faculty Not Found"
            }

        today = fields.Date.today()

        attendance = request.env['faculty.attendance'].sudo().search([
            ('faculty_id', '=', faculty.id),
            ('date', '=', today)
        ], limit=1)

        # CHECK IN
        if not attendance:
            attendance = request.env['faculty.attendance'].sudo().create({
                'faculty_id': faculty.id,
                'date':       today,
                'check_in':   fields.Datetime.now(),
                'state':      'check_in'
            })
            from datetime import timezone, timedelta
            ist = timezone(timedelta(hours=5, minutes=30))
            check_in_ist = attendance.check_in.replace(tzinfo=timezone.utc).astimezone(ist)
            return {
                "status": "check_in",
                "faculty": faculty.name,
                "time": check_in_ist.strftime("%H:%M:%S")
            }

        # CHECK OUT
        elif not attendance.check_out:
            attendance.write({
                'check_out': fields.Datetime.now(),
                'state':     'check_out'
            })
            from datetime import timezone, timedelta
            ist = timezone(timedelta(hours=5, minutes=30))
            check_out_ist = attendance.check_out.replace(tzinfo=timezone.utc).astimezone(ist)
            return {
                "status": "check_out",
                "faculty": faculty.name,
                "time": check_out_ist.strftime("%H:%M:%S")
            }

        # ALREADY COMPLETED
        else:
            return {
                "status": "done",
                "faculty": faculty.name,
                "message": "Attendance already completed today"
            }