from odoo import models, fields


class FeeType(models.Model):
    _name = 'fee.type'
    _description = 'Fee Type'

    name = fields.Char(string="Fee Name", required=True)

    amount = fields.Float(
        string="Default Amount",
        required=True
    )

    class_ids = fields.Many2many(
        'student.class',
        string="Applicable Classes"
    )

    code = fields.Char(
        string="Fee Code",
        help="Example: ADM, TUI, LIB"
    )

    default_amount = fields.Float(
        string="Default Amount"
    )

    category = fields.Selection([
        ('academic', 'Academic'),
        ('exam', 'Examination'),
        ('facility', 'Facility'),
        ('other', 'Other')
    ], string="Category")

    active = fields.Boolean(default=True)