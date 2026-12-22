import runpy

from odoo.tests import TransactionCase, tagged
from odoo.tools import file_path

from ..hooks import snapshot_odoo_defaults
from ..models.template_content import FORMAL_CONTENT, INFORMAL_CONTENT, TEMPLATE_XMLIDS, odoo_body_param


@tagged("post_install", "-at_install")
class TestOdoo20(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Customer", "email": "customer@example.com"})
        product = cls.env["product.product"].create({"name": "Service", "type": "service", "list_price": 100.0})
        cls.templates = {}
        for slug, xmlid in TEMPLATE_XMLIDS.items():
            if template := cls.env.ref(xmlid, raise_if_not_found=False):
                cls.templates[slug] = template
        order_line = [(0, 0, {"product_id": product.id})]
        cls.records = {
            "account.move": cls.env["account.move"].create({"move_type": "out_invoice", "partner_id": cls.partner.id}),
            "account.payment": cls.env["account.payment"].create({"partner_id": cls.partner.id, "amount": 10.0}),
            "sale.order": cls.env["sale.order"].create({"partner_id": cls.partner.id, "order_line": order_line}),
            "res.users": cls.env.user,
        }
        if "website_id" in cls.env["sale.order"]._fields:
            # The order confirmation has a part for online orders only.
            cls.records["sale.order"].website_id = cls.env["website"].search([], limit=1)
        if "purchase.order" in cls.env:
            cls.records["purchase.order"] = cls.env["purchase.order"].create({
                "partner_id": cls.partner.id, "order_line": order_line,
            })
        if "helpdesk.ticket" in cls.env:
            cls.records["helpdesk.ticket"] = cls.env["helpdesk.ticket"].create({
                "name": "Ticket", "partner_id": cls.partner.id,
            })

    def _apply(self, style):
        self.env["res.config.settings"].create({"email_template_style": style}).execute()

    def test_settings_view_loads(self):
        self.env["res.config.settings"].get_view(self.env.ref("base.res_config_settings_view_form").id, "form")

    def test_every_style_renders(self):
        """The texts only use fields that exist in this Odoo version."""
        self.assertIn("factura", self.templates)
        for style, content in (("formal", FORMAL_CONTENT), ("informal", INFORMAL_CONTENT)):
            self._apply(style)
            for slug, template in self.templates.items():
                with self.subTest(style=style, slug=slug):
                    self.assertEqual(template.subject, content[slug]["subject"])
                    record = self.records[template.model]
                    for field in ("subject", "body_html"):
                        self.assertTrue(template._render_field(field, record.ids)[record.id])

    def test_odoo_style_restores_the_original(self):
        originals = {slug: (t.subject, t.body_html) for slug, t in self.templates.items()}
        self._apply("formal")
        self.assertNotEqual(self.templates["factura"].body_html, originals["factura"][1])
        # A later start of the server must not take the style as the original.
        snapshot_odoo_defaults(self.env)
        self._apply("odoo")
        for slug, template in self.templates.items():
            self.assertEqual((template.subject, template.body_html), originals[slug], slug)

    def test_missing_snapshot_is_taken(self):
        params = self.env["ir.config_parameter"].sudo()
        params.search([("key", "=", "email_template_style.odoo_subject.factura")]).unlink()
        params.set_str(odoo_body_param("factura"), "old")
        snapshot_odoo_defaults(self.env)
        self.assertEqual(params.get_str(odoo_body_param("factura")), str(self.templates["factura"].body_html))

    def test_migration_from_19(self):
        """Texts saved in 19.0 are adapted, and the active style is written again."""
        params = self.env["ir.config_parameter"].sudo()
        old = (
            "<b t-esc=\"object.name\"/><i t-out=\"int(int(object.env['ir.config_parameter'].sudo()"
            ".get_param('auth_signup.signup.validity.hours',144))/24)\"/>"
        )
        params.set_str(odoo_body_param("factura"), old)
        params.set_str("email_template_style.active_style", "formal")
        self.templates["factura"].subject = "old"
        path = file_path("email_template_style/migrations/20.0.1.1.2/post-migration.py")
        runpy.run_path(path)["migrate"](self.env.cr, "19.0.1.1.2")
        self.assertEqual(self.templates["factura"].subject, FORMAL_CONTENT["factura"]["subject"])
        saved = params.get_str(odoo_body_param("factura"))
        self.assertNotIn("t-esc", saved)
        self.assertNotIn("get_param", saved)
        self.templates["factura"].body_html = saved
        record = self.records["account.move"]
        self.assertTrue(self.templates["factura"]._render_field("body_html", record.ids)[record.id])
