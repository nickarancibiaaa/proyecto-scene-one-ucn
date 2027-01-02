"""Preflight for the opening catalogue; no connection or real commercial data."""
import ast
import html as html_lib
from urllib.parse import urlsplit
import os
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, MagicMock, patch

src = Path(__file__).resolve().parents[1] / "app" / "APP.py"
tree = ast.parse(src.read_text(encoding="utf-8"))
compile(tree, str(src), "exec")
names = {"reservas_publicas_habilitadas", "separar_contextos_apertura",
         "vista_catalogo_apertura", "formato_comprobante", "bucket_privado_comprobantes",
         "subir_imagen", "leer_comprobante", "pagina_publica", "limpiar_acceso_cuenta",
         "cuentas_habilitadas", "correo_beta_autorizado", "codigo_otp_valido", "solicitar_codigo_cuenta", "captcha_token_valido",
         "correo_valido", "usuario_verificado", "cliente_auth", "panel_acceso_cuenta",
         "url_editorial", "color_editorial", "contraste_editorial", "productos_editoriales", "a_int", "clave_talla",
         "marca_editorial_html", "encabezado_editorial", "portada_editorial", "estilos_editoriales", "txt_html", "sobre_scene_one_html", "vista_sobre_scene_one"}
scope = {"html_lib": html_lib, "os": os, "re": re, "urlsplit": urlsplit, "ORDEN_TALLAS": ["XS","S","M","L","XL"], "NOMBRE_TIENDA": "SCENE ONE", "LIMITE_COMPROBANTE": 5*1024*1024,
         "BUCKET_COMPROBANTES": "comprobantes", "INSTAGRAM": "https://instagram.com/sceneoneclub"}
default_cfg = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "DEFAULT_CFG" for t in n.targets))
scope["DEFAULT_CFG"] = {k.value: ast.literal_eval(v) for k, v in zip(default_cfg.keys, default_cfg.values)
                        if isinstance(k, ast.Constant) and k.value.startswith("about_")}
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef)
                              and n.name in names], type_ignores=[]), str(src), "exec"), scope)


class State(dict):
    __getattr__ = dict.__getitem__
    def __setattr__(self, k, v):
        self[k] = v


class OpeningTests(unittest.TestCase):
    def setUp(self):
        # Isolate changes to globals made by mocked view tests.
        previous = dict(scope)
        self.addCleanup(lambda: (scope.clear(), scope.update(previous)))

    def test_reservations_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(scope["reservas_publicas_habilitadas"]())
        with patch.dict(os.environ, {"SCENE_ONE_PUBLIC_RESERVATIONS_ENABLED": "false"}):
            self.assertFalse(scope["reservas_publicas_habilitadas"]())

    def test_public_route_does_not_render_checkout(self):
        scope["st"] = MagicMock(session_state=State())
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
        scope["st"] = MagicMock(session_state=State())
        scope["estilos_editoriales"] = Mock()
        scope["encabezado_editorial"] = Mock(return_value="Catálogo")
        scope["portada_editorial"] = Mock()
        scope["catalogo_editorial"] = Mock()
        scope["panel_acceso_cuenta"] = Mock()
        scope["txt_html"] = str
        cfg = {"nombre_tienda": "SCENE ONE", "instagram": scope["INSTAGRAM"]}
        scope["vista_catalogo_apertura"](cfg)
        scope["catalogo_editorial"].assert_called_once()
        scope["panel_acceso_cuenta"].assert_not_called()

    def test_menu_account_opens_form(self):
        scope["st"] = MagicMock(session_state=State())
        scope["estilos_editoriales"] = Mock()
        scope["encabezado_editorial"] = Mock(return_value="Mi cuenta")
        scope["catalogo_editorial"] = Mock()
        scope["panel_acceso_cuenta"] = Mock()
        scope["txt_html"] = str
        scope["vista_catalogo_apertura"]({})
        scope["panel_acceso_cuenta"].assert_called_once_with(expandido=True)
        scope["catalogo_editorial"].assert_not_called()

    def test_about_navigation_keeps_catalog_and_account_separate(self):
        scope["st"] = MagicMock(session_state=State())
        scope["estilos_editoriales"] = Mock()
        scope["encabezado_editorial"] = Mock(return_value="Sobre nosotros")
        scope["catalogo_editorial"] = Mock()
        scope["panel_acceso_cuenta"] = Mock()
        scope["vista_sobre_scene_one"] = Mock()
        scope["vista_catalogo_apertura"]({})
        scope["vista_sobre_scene_one"].assert_called_once_with({})
        scope["catalogo_editorial"].assert_not_called()
        scope["panel_acceso_cuenta"].assert_not_called()

    def test_about_default_content_without_placeholder_images(self):
        html = scope["sobre_scene_one_html"]({})
        self.assertIn("Antofagasta", html)
        self.assertIn("Nuestra historia", html)
        self.assertIn("social runs", html)
        self.assertNotIn("<img", html)

    def test_about_editable_text_and_safe_optional_images(self):
        # Test with the real escaping helper regardless of view-test mocks.
        original = scope["txt_html"]
        scope["txt_html"] = lambda t: html_lib.escape(t or "").replace("\\n", "<br>")
        try:
            html = scope["sobre_scene_one_html"]({"about_titulo":"Nuestra historia <script>",
                "about_intro":"Texto propio", "about_foto_historia":"https://example.invalid/historia.webp",
                "about_foto_comunidad":"javascript:alert(1)", "about_drops":""})
            self.assertIn("&lt;script&gt;", html)
            self.assertNotIn("<script>", html)
            self.assertIn("Texto propio", html)
            self.assertIn('src="https://example.invalid/historia.webp"', html)
            self.assertNotIn("javascript:", html)
            self.assertNotIn("Colecciones con identidad", html)
        finally:
            scope["txt_html"] = original

    def test_banner_contrast_overrides_general_text_color(self):
        scope["st"] = MagicMock(session_state=State())
        scope["estilos_editoriales"]({"color_texto":"#171717","color_fondo":"#ffffff"})
        css = scope["st"].markdown.call_args.args[0]
        self.assertIn(".scene-hero.scene-hero-photo *", css)
        self.assertIn("color:#ffffff!important", css)
        scope["portada_editorial"]({"banner_url":"https://example.invalid/banner.webp",
                                     "titulo":"DROP 03","subtitulo":"Nueva colección"}, True)
        markup = scope["st"].markdown.call_args.args[0]
        self.assertIn('class="scene-hero scene-hero-photo"', markup)
        self.assertIn("<h1>DROP 03</h1>", markup)
        self.assertIn("linear-gradient", markup)
        self.assertNotIn("!important", markup)
        scope["portada_editorial"]({"color_banner":"#ffffff"}, False)
        self.assertIn("scene-hero-light", scope["st"].markdown.call_args.args[0])
        scope["portada_editorial"]({"color_banner":"#111111"}, False)
        self.assertIn("scene-hero-dark", scope["st"].markdown.call_args.args[0])

    def test_brand_retains_uploaded_logo_and_name(self):
        marca = scope["marca_editorial_html"]
        result = marca({"nombre_tienda":"Scene One", "logo_url":"https://example.invalid/logo.png"})
        self.assertIn('class="scene-logo"', result)
        self.assertIn('src="https://example.invalid/logo.png"', result)
        self.assertIn('class="scene-wordmark">Scene One', result)
        self.assertNotIn("<img", marca({"logo_url":"javascript:alert(1)"}))
        self.assertIn("SCENE ONE", marca({}))

    def test_header_uses_navigation_with_default(self):
        st = MagicMock(session_state=State())
        st.columns.return_value = (MagicMock(),MagicMock())
        st.segmented_control.return_value = "Mi cuenta"
        scope["st"] = st
        self.assertEqual(scope["encabezado_editorial"]({}), "Mi cuenta")
        self.assertEqual(st.segmented_control.call_args.kwargs["default"], "Inicio")
        st.segmented_control.return_value = None
        self.assertEqual(scope["encabezado_editorial"]({}), "Inicio")

    def test_catalog_groups_sizes_filters_and_prices(self):
        fn = scope["productos_editoriales"]
        datos = [
            {"nombre":"Polera", "categoria":"Poleras", "talla":"M", "precio":15000,"stock":1,"activo":True},
            {"nombre":"Polera", "categoria":"Poleras", "talla":"S", "precio":14000,"stock":2,"activo":True},
            {"nombre":"Polera", "categoria":"Poleras", "talla":"L", "precio":1000,"stock":0,"activo":True},
            {"nombre":"Pantalón", "categoria":"Pantalones", "talla":"M", "precio":22000,"stock":1,"activo":True},
            {"nombre":"Oculta", "categoria":"Poleras", "talla":"S", "precio":1,"stock":1,"activo":False},
        ]
        filas = fn(datos, "Poleras", "POLERA")
        self.assertEqual(len(filas), 1)
        self.assertEqual(filas[0]["tallas"], ["S", "M"])
        self.assertEqual((filas[0]["min"], filas[0]["max"]), (14000,15000))
        self.assertEqual(fn(datos, orden="Mayor precio")[0]["nombre"], "Pantalón")

    def test_editorial_safe_urls_and_contrast(self):
        self.assertEqual(scope["url_editorial"]("https://example.invalid/photo.png"),"https://example.invalid/photo.png")
        for v in ("javascript:alert(1)", "https://user:pw@example.invalid/", "https://example.invalid/'", None):
            self.assertEqual(scope["url_editorial"](v), "")
        self.assertEqual(scope["contraste_editorial"]("#ffffff"), "#111111")
        self.assertEqual(scope["contraste_editorial"]("#171717"), "#ffffff")

    def test_otp_request_only_authorized_and_correct_mode(self):
        fn = scope["solicitar_codigo_cuenta"]
        client = Mock()
        scope["cliente_auth"] = lambda: client
        env = {"SCENE_ONE_ACCOUNTS_ENABLED": "true", "SCENE_ONE_BETA_EMAILS": "a@example.invalid",
               "SCENE_ONE_TURNSTILE_SITE_KEY": "example-public-key"}
        with patch.dict(os.environ, env, clear=True):
            self.assertFalse(fn("b@example.invalid", True, "challenge"))
            self.assertFalse(fn("a@example.invalid", True))
            self.assertFalse(fn("a@example.invalid", True, "bad token"))
            client.auth.sign_in_with_otp.assert_not_called()
            self.assertTrue(fn(" A@example.invalid ", False, "challenge"))
            client.auth.sign_in_with_otp.assert_called_with(
                {"email":"a@example.invalid","options":{"should_create_user":False,"captcha_token":"challenge"}})
            self.assertTrue(fn("a@example.invalid", True, "new-challenge"))
            client.auth.sign_in_with_otp.assert_called_with(
                {"email":"a@example.invalid","options":{"should_create_user":True,"captcha_token":"new-challenge"}})
        env.pop("SCENE_ONE_TURNSTILE_SITE_KEY")
        with patch.dict(os.environ, env, clear=True):
            self.assertFalse(fn("a@example.invalid", True, "challenge"))
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(fn("a@example.invalid", True, "challenge"))
        self.assertEqual(client.auth.sign_in_with_otp.call_count, 2)

    def test_captcha_token_structural_validation(self):
        fn = scope["captcha_token_valido"]
        self.assertTrue(fn("challenge"))
        for token in (None, "", "a b", "a"+chr(10)+"b", "x"*2049, 123):
            self.assertFalse(fn(token))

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
