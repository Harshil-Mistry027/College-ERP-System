from odoo import models, fields, api


class StudentFeeLine(models.Model):
    _name = 'student.fee.line'
    _description = 'Student Fee Line'

    fee_id = fields.Many2one(
        'student.fee',
        string="Fee Receipt",
        ondelete='cascade'
    )

    fee_type_id = fields.Many2one(
        'fee.type',
        string="Fee Type",
        required=True
    )

    amount = fields.Float(
        string="Amount"
    )

    subtotal = fields.Float(
        string="Subtotal",
        compute="_compute_subtotal",
        store=True
    )

    @api.depends('amount')
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = rec.amount

    @api.onchange('fee_type_id')
    def _onchange_fee_type(self):
        for rec in self:
            if rec.fee_type_id:
                rec.amount = rec.fee_type_id.amount