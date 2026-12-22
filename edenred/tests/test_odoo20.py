from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestOdoo20(TransactionCase):

    def test_views_load(self):
        views = self.env["ir.ui.view"].browse(self.env["ir.model.data"].search([
            ("module", "=", "edenred"), ("model", "=", "ir.ui.view"),
        ]).mapped("res_id"))
        self.assertTrue(views)
        for view in views:
            root = view.inherit_id or view
            self.env[view.model].get_view(root.id, root.type)

    def test_access_rights(self):
        biller = new_test_user(self.env, "wizard_biller", groups="account.group_account_invoice")
        employee = new_test_user(self.env, "wizard_employee", groups="base.group_user")
        wizard = self.env["edenred.import.wizard"]
        for operation in ("read", "write", "create", "unlink"):
            self.assertTrue(wizard.with_user(biller).has_access(operation))
            self.assertFalse(wizard.with_user(employee).has_access(operation))
