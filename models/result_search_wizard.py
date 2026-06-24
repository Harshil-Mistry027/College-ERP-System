from odoo import models, fields, api
from odoo.exceptions import ValidationError


class ResultSearchWizard(models.TransientModel):
    _name = 'result.search.wizard'
    _description = 'Result Search Wizard'

    exam_id = fields.Many2one('college.exam', required=True)

    student_id = fields.Many2one(
        'student.student',
        string="Student",
        default=lambda self: self.env.context.get('active_id')
    )

    result_line_ids = fields.One2many(
        'exam.result.line',
        'student_id',
        string="Result",
        compute="_compute_result"
    )

    @api.depends('exam_id')
    def _compute_result(self):

        for rec in self:

            if not rec.exam_id:
                rec.result_line_ids = False
                continue

            results = self.env['exam.result.line'].search([
                ('student_id', '=', rec.student_id.id),
                ('result_id.exam_id', '=', rec.exam_id.id)
            ])

            rec.result_line_ids = results

    def action_search_result(self):

        student = self.env['student.student'].search([
            ('user_id', '=', self.env.user.id)
        ], limit=1)

        if not student:
            raise ValidationError("Student not found")

        result = self.env['exam.result'].search([
            ('exam_id', '=', self.exam_id.id),
            ('result_line_ids.student_id', '=', student.id)
        ], limit=1)

        if not result:
            raise ValidationError("Result not found")

        return {
            'type': 'ir.actions.act_window',
            'name': 'My Result',
            'res_model': 'exam.result.line',
            'view_mode': 'list',
            'views': [(self.env.ref(
                'student_management.view_student_result_line_list').id, 'list')],
            'domain': [
                ('student_id', '=', student.id),
                ('result_id.exam_id', '=', self.exam_id.id)
            ],
            'target': 'current',
        }