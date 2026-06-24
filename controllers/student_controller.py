from odoo import http
from odoo.http import request

class StudentQRController(http.Controller):
    @http.route(
        '/student/profile/<string:token>',
        type='http',
        auth='public',
        website=True
    )

    def student_profile(self, token, **kwargs):
        if not token:
            return request.not_found()

        student = request.env['student.student'].sudo().search(
            [('qr_token', '=', token)],
            limit=1
        )

        if not student:
            return request.not_found()

        report = request.env.ref(
            'student_management.action_student_profile'
        ).sudo()

        pdf_content, _ = report._render_qweb_pdf(
            report.report_name,
            res_ids=student.ids
        )

        response = request.make_response(pdf_content)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = (
            f'attachment; filename="Student_Profile_{student.id}.pdf"'
        )
        response.headers['Content-Length'] = len(pdf_content)

        return response
