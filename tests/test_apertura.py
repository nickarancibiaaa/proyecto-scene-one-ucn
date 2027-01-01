"""Preflight for the opening catalogue; no connection or real commercial data."""
import ast
import os
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

src = Path(__file__).resolve().parents[1] / "app" / "APP.py"
tree = ast.parse(src.read_text(encoding="utf-8"))
compile(tree, str(src), "exec")
names = {"reservas_publicas_habilitadas", "separar_contextos_apertura",
         "vista_catalogo_apertura", "formato_comprobante", "bucket_privado_comprobantes",
         "subir_imagen", "leer_comprobante", "pagina_publica", "limpiar_acceso_cuenta",
         "cuentas_habilitadas", "correo_beta_autorizado", "codigo_otp_valido", "solicitar_codigo_cuenta",
         "correo_valido", "usuario_verificado", "cliente_auth", "panel_acceso_cuenta"}
scope = {"os": os, "re": re, "LIMITE_COMPROBANTE": 5*1024*1024,
         "BUCKET_COMPROBANTES": "comprobantes", "INSTAGRAM": "https://instagram.com/sceneoneclub"}
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef)
                              and n.name in names], type_ignores=[]), str(src), "exec"), scope)


class State(dict):
    __getattr__ = dict.__getitem__
    def __setattr__(self, k, v):
        self[k] = v


class OpeningTests(unittest.TestCase):
    def test_reservations_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(scope["reservas_publicas_habilitadas"]())
        with patch.dict(os.environ, {"SCENE_ONE_PUBLIC_RESERVATIONS_ENABLED": "false"}):
            self.assertFalse(scope["reservas_publicas_habilitadas"]())

    def test_public_route_does_not_render_checkout(self):
        scope["st"] = Mock(session_state=State())
        scope["cfg"] = {}
        scope["vista_tienda"] = Mock()
        original = scope["vista_catalogo_apertura"]
        try:
            scope["vista_catalogo_apertura"] = Mock()
            with patch.dict(os.environ, {}, clear=True):
                scope["pagina_publica"]()
            scope["vista_catalogo_apertura"].assert_called_once_with({})
            scope["vista_tienda"].assert_not_called()
        finally:
            scope["vista_catalogo_apertura"] = original

    def test_public_catalog_has_no_reservation_actions(self):
        scope["st"] = Mock(session_state=State())
        scope["hero"] = Mock()
        scope["catalogo"] = Mock()
        scope["panel_acceso_cuenta"] = Mock()
        scope["vista_catalogo_apertura"]({"titulo": "DROP DISPONIBLE", "instagram": scope["INSTAGRAM"]})
        scope["catalogo"].assert_called_once_with({"titulo": "DROP DISPONIBLE", "instagram": scope["INSTAGRAM"]},
                                                 permitir_reservar=False)
        self.assertEqual(scope["hero"].call_args.args[0]["titulo"], "SCENE ONE")
        scope["st"].link_button.assert_called_once()
        scope["panel_acceso_cuenta"].assert_called_once()

    def test_otp_request_only_authorized_and_correct_mode(self):
        fn = scope["solicitar_codigo_cuenta"]
        original = scope["cliente_auth"]
        client = Mock()
        scope["cliente_auth"] = lambda: client
        try:
            with patch.dict(os.environ, {"SCENE_ONE_ACCOUNTS_ENABLED": "true",
                                         "SCENE_ONE_BETA_EMAILS": "a@example.invalid"}, clear=True):
                self.assertFalse(fn("b@example.invalid", True))
                client.auth.sign_in_with_otp.assert_not_called()
                self.assertTrue(fn(" A@example.invalid ", False))
                client.auth.sign_in_with_otp.assert_called_with(
                    {"email": "a@example.invalid", "options": {"should_create_user": False}})
                self.assertTrue(fn("a@example.invalid", True))
                client.auth.sign_in_with_otp.assert_called_with(
                    {"email": "a@example.invalid", "options": {"should_create_user": True}})
            with patch.dict(os.environ, {}, clear=True):
                self.assertFalse(fn("a@example.invalid", True))
            self.assertEqual(client.auth.sign_in_with_otp.call_count, 2)
        finally:
            scope["cliente_auth"] = original

    def test_otp_eight_digits(self):
        self.assertTrue(scope["codigo_otp_valido"]("01234567"))
        for v in ("123456", "123456789", "1234abcd", None):
            self.assertFalse(scope["codigo_otp_valido"](v))

    def test_account_cleanup(self):
        scope["st"] = SimpleNamespace(session_state=State(
            cliente_auth=object(), cuenta_correo="example", cuenta_usuario_verificado="x", admin=False))
        scope["limpiar_acceso_cuenta"]()
        self.assertEqual(scope["st"].session_state, {"admin": False})

    def test_route_change_clears_admin_and_receipt(self):
        scope["st"] = SimpleNamespace(session_state=State(contexto_tienda="admin", admin=True,
                                            carrito={}, ultimo_comprobante=1, res_mail_0="test"))
        scope["separar_contextos_apertura"]("publica")
        self.assertEqual(scope["st"].session_state, {"contexto_tienda": "publica", "admin": False})

    def test_receipt_public_upload_blocked(self):
        with self.assertRaises(ValueError):
            scope["subir_imagen"](None, "comprobantes")

    def test_private_bucket_checked(self):
        scope["db"] = Mock()
        scope["st"] = SimpleNamespace(session_state={"contexto_tienda": "publica", "admin": False})
        with self.assertRaises(PermissionError):
            scope["bucket_privado_comprobantes"]()
        scope["db"].storage.get_bucket.assert_not_called()
        scope["st"].session_state.update(contexto_tienda="admin", admin=True)
        scope["db"].storage.get_bucket.return_value = SimpleNamespace(public=True)
        with self.assertRaises(RuntimeError):
            scope["bucket_privado_comprobantes"]()
        scope["db"].storage.get_bucket.return_value = SimpleNamespace(public=False)
        self.assertIs(scope["bucket_privado_comprobantes"](), scope["db"].storage.from_.return_value)

    def test_receipt_types(self):
        self.assertEqual(scope["formato_comprobante"](bytes.fromhex("89504e470d0a1a0a")), ("png", "image/png"))
        self.assertEqual(scope["formato_comprobante"](bytes.fromhex("ffd8ff")), ("jpg", "image/jpeg"))
        for v in (b"<svg/>", b"", b"x"*(5*1024*1024+1)):
            with self.assertRaises(ValueError):
                scope["formato_comprobante"](v)

    def test_legacy_receipt_urls_rejected(self):
        for v in ("https://example.invalid/receipt.png", "privado:../x.png", None):
            with self.assertRaises(ValueError):
                scope["leer_comprobante"](v)


if __name__ == "__main__":
    unittest.main()
