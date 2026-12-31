"""Offline DEV-004 security regression tests. Never connects to Supabase or sends mail."""
import ast
import os
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock

source = Path(__file__).resolve().parents[1] / "app" / "APP.py"
tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
compile(tree, str(source), "exec")
names = {"cuentas_habilitadas", "correo_beta_autorizado", "cantidades_validas",
         "combinar_carritos", "formato_comprobante", "bucket_privado_comprobantes",
         "leer_comprobante", "subir_imagen", "subir_comprobante",
         "limpiar_sesion_cliente", "separar_contextos_tienda", "usuario_verificado", "codigo_otp_valido"}
scope = {"os": os, "re": re, "LIMITE_COMPROBANTE": 5*1024*1024,
         "BUCKET_COMPROBANTES": "comprobantes"}
nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), "exec"), scope)


class SecurityTests(unittest.TestCase):
    def test_flag_off_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(scope["cuentas_habilitadas"]())
            self.assertFalse(scope["correo_beta_autorizado"]("a@example.invalid"))

    def test_beta_allowlist(self):
        with patch.dict(os.environ, {"SCENE_ONE_BETA_EMAILS": "A@example.invalid,b@example.invalid"}, clear=True):
            self.assertTrue(scope["correo_beta_autorizado"]("a@EXAMPLE.invalid"))
            self.assertFalse(scope["correo_beta_autorizado"]("a@example.invalid.evil"))
            self.assertFalse(scope["correo_beta_autorizado"](""))

    def test_otp_requires_eight_ascii_digits(self):
        fn = scope["codigo_otp_valido"]
        self.assertTrue(fn("01234567"))
        for token in ["123456", "123456789", "1234abcd", "１２３４５６７８", None]:
            self.assertFalse(fn(token))

    def test_cart_boundaries(self):
        fn = scope["cantidades_validas"]
        self.assertTrue(fn({}))
        self.assertTrue(fn({"1": 999}))
        for value in [{"1": True}, {"1": "1"}, {"1": 0}, {"1": 1000},
                      {"1": 1.5}, {"01": 1}, {1: 1}, {str(i): 1 for i in range(1, 52)}]:
            self.assertFalse(fn(value), repr(value))

    def test_cart_merge_not_sum(self):
        self.assertEqual(scope["combinar_carritos"]({"1": 3}, {"1": 2, "2": 1}), {"1": 3, "2": 1})

    def test_receipt_format_allowlist(self):
        fn = scope["formato_comprobante"]
        self.assertEqual(fn(bytes.fromhex("89504e470d0a1a0a")), ("png", "image/png"))
        self.assertEqual(fn(bytes.fromhex("ffd8ff")), ("jpg", "image/jpeg"))
        self.assertEqual(fn(b"RIFF0000WEBP"), ("webp", "image/webp"))
        for data in [b"", b"<svg/>", b"<html/>", b"x" * (5*1024*1024+1)]:
            with self.assertRaises(ValueError):
                fn(data)

    def test_public_upload_refuses_receipts(self):
        with self.assertRaises(ValueError):
            scope["subir_imagen"](None, "comprobantes")

    def test_private_bucket_requires_admin_and_private_setting(self):
        scope["st"] = SimpleNamespace(session_state={"admin": False, "contexto_tienda": "publica"})
        scope["db"] = Mock()
        with self.assertRaises(PermissionError):
            scope["bucket_privado_comprobantes"]()
        scope["db"].storage.get_bucket.assert_not_called()
        scope["st"].session_state.update(admin=True, contexto_tienda="admin")
        scope["db"].storage.get_bucket.return_value = SimpleNamespace(public=True)
        with self.assertRaises(RuntimeError):
            scope["bucket_privado_comprobantes"]()
        scope["db"].storage.from_.assert_not_called()
        scope["db"].storage.get_bucket.return_value = SimpleNamespace(public=False)
        self.assertIs(scope["bucket_privado_comprobantes"](), scope["db"].storage.from_.return_value)

    def test_reject_old_urls_and_path_traversal(self):
        for ref in ["https://example.invalid/receipt.png", "privado:../x.jpg", "privado:x.svg", None]:
            with self.assertRaises(ValueError):
                scope["leer_comprobante"](ref)

    def test_route_change_clears_admin_and_personal_state(self):
        state = {"contexto_tienda": "admin", "admin": True, "cliente_auth": object(),
                 "carrito": {1: {}}, "ultima_reserva": {}, "ultimo_comprobante": 12,
                 "res_nombre_0": "test"}
        scope["st"] = SimpleNamespace(session_state=State(state))
        scope["separar_contextos_tienda"]("publica")
        self.assertEqual(dict(scope["st"].session_state), {"contexto_tienda": "publica", "admin": False})

    def test_verified_user_requires_confirmed_email_and_beta(self):
        with patch.dict(os.environ, {"SCENE_ONE_BETA_EMAILS": "a@example.invalid"}, clear=True):
            user = SimpleNamespace(id="1", email="a@example.invalid", email_confirmed_at="confirmed", is_anonymous=False)
            auth = Mock()
            auth.get_session.return_value = object()
            auth.get_user.return_value = SimpleNamespace(user=user)
            scope["cliente_auth"] = lambda: SimpleNamespace(auth=auth)
            self.assertIs(scope["usuario_verificado"](), user)
            user.is_anonymous = True
            self.assertIsNone(scope["usuario_verificado"]())
            user.is_anonymous = False
            user.email_confirmed_at = None
            self.assertIsNone(scope["usuario_verificado"]())
            user.email_confirmed_at = "confirmed"
            user.email = "b@example.invalid"
            self.assertIsNone(scope["usuario_verificado"]())


class State(dict):
    __getattr__ = dict.__getitem__
    def __setattr__(self, name, value):
        self[name] = value


if __name__ == "__main__":
    unittest.main()
