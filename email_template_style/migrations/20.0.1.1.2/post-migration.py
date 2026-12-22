from odoo import SUPERUSER_ID, api

# Odoo 20 removed these from the templates: a text saved in 19.0 that still
# uses them cannot be rendered.
REPLACEMENTS = (
    ("t-esc=", "t-out="),
    (".get_param('auth_signup.signup.validity.hours',144)", ".get_int('auth_signup.signup.validity.hours', 144)"),
)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    # Original Odoo texts kept to go back to the "Odoo" style.
    for param in env["ir.config_parameter"].search([("key", "=like", "email_template_style.odoo_%")]):
        value = param.value or ""
        for old, new in REPLACEMENTS:
            value = value.replace(old, new)
        if value != param.value:
            param.value = value
    # Same as saving the settings: writes the texts of the active style again.
    style = env["ir.config_parameter"].get_str("email_template_style.active_style")
    if style in ("formal", "informal"):
        env["res.config.settings"]._apply_email_template_style(style)
