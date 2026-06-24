from odoo import fields, models

class SendStudentEmail(models.TransientModel):
    _name = 'send.student.email'
    _description = 'send.student.email.description'

    email_from = fields.Char(string="Email From")
    email_to = fields.Char(string="Email To")
    email_subject = fields.Text(string="Email Subject")
    email_body = fields.Text(string="Email Body")

    def action_send_email(self):
        vals = {
            'email_from': self.email_from,
            'email_to': self.email_to,
            'subject': self.email_subject,
            'body_html': self.email_body
        }

        mail_obj = self.env['mail.mail'].create(vals)
        mail_obj.send()

        return {
            'effect': {
                'fadeout': 'slow',
                'message': 'Email has been sent successfully!',
                'img_url': '/web/static/img/smile.svg',
                'type': 'rainbow_man'
            }
        }