# -*- coding: utf-8 -*-
"""
Puerta de acceso por contraseña compartida.

Para qué existe
---------------
Rentia se construyó para correr en la máquina del despacho, donde el disco
duro es la frontera de seguridad. En cuanto se publica en internet esa
frontera desaparece: cualquiera con el enlace vería todos los clientes y sus
datos fiscales. Este módulo es el mínimo indispensable para poder mostrarla a
un grupo de revisores sin que quede abierta al mundo.

Lo que NO es
------------
No es un sistema de autenticación. Es una contraseña compartida, sin usuarios,
sin roles y sin bitácora de quién entró. Sirve para una demo con datos
inventados. **No basta para operar con información fiscal real en internet**;
para eso haría falta autenticación por usuario y cifrado en reposo, que hoy no
existen en este proyecto.

Cómo se activa
--------------
Si no hay contraseña configurada, la puerta no se pone. Eso es deliberado: en
local —que es como trabaja el despacho— la app sigue abriendo directo, sin
estorbar. La contraseña se configura fuera del código:

    # .streamlit/secrets.toml   (NUNCA se versiona)
    password = "la-que-sea"

En Streamlit Community Cloud se captura en Settings → Secrets, no en el
repositorio.
"""

from __future__ import annotations

import hmac

import streamlit as st

_CLAVE_SESION = "_acceso_concedido"


def password_configurada() -> bool:
    """True si hay una contraseña definida en los secretos."""
    try:
        return bool(st.secrets.get("password"))
    except Exception:
        # En local, si no existe secrets.toml, `st.secrets` lanza excepción.
        # No tener secretos es el caso normal ahí, no un error.
        return False


def password_correcta(capturada: str, esperada: str) -> bool:
    """Compara en tiempo constante.

    `compare_digest` evita que el tiempo de respuesta revele cuántos
    caracteres iniciales coinciden. Con una contraseña compartida de demo el
    riesgo es bajo, pero comparar con `==` en código de acceso es una mala
    costumbre que no vale la pena adquirir.
    """
    if capturada is None or esperada is None:
        return False
    return hmac.compare_digest(str(capturada), str(esperada))


def verificar_acceso() -> bool:
    """Muestra la pantalla de acceso y devuelve si se puede continuar.

    Llamar inmediatamente después de `st.set_page_config`, antes de tocar la
    base de datos o dibujar nada.
    """
    if not password_configurada():
        return True

    if st.session_state.get(_CLAVE_SESION):
        return True

    st.markdown(
        """
        <style>
        [data-testid="stSidebar"], header, footer { display: none !important; }
        .puerta {
            max-width: 26rem;
            margin: 5rem auto 1.2rem auto;
            text-align: center;
        }
        .puerta-marca {
            font-family: 'Sora', sans-serif;
            font-size: 2rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: #0E6B57;
            margin-bottom: 0.2rem;
        }
        .puerta-sub { color: #5A7268; font-size: 0.9rem; line-height: 1.5; }
        </style>
        <div class="puerta">
            <div class="puerta-marca">Rentia.</div>
            <div class="puerta-sub">
                Ingresos de fuente extranjera y REFIPRES · LISR<br>
                Demostración privada. Pide la contraseña a quien te compartió el enlace.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, centro, _ = st.columns([1, 1.4, 1])
    with centro:
        capturada = st.text_input(
            "Contraseña", type="password", key="_acceso_input",
            label_visibility="collapsed", placeholder="Contraseña",
        )
        if st.button("Entrar", width="stretch", type="primary"):
            if password_correcta(capturada, st.secrets.get("password")):
                st.session_state[_CLAVE_SESION] = True
                st.rerun()
            else:
                st.error("Contraseña incorrecta.")

    return False


def aviso_demo() -> None:
    """Cintillo permanente cuando la app corre en modo demostración.

    Va arriba de todo y no se puede cerrar: quien revisa tiene que saber, en
    todo momento, que los números que ve son inventados y que lo que capture
    no se conserva."""
    st.markdown(
        """
        <div style="
            background:#FFF4E5; border:1px solid #F5D9AC; border-radius:10px;
            padding:0.6rem 1rem; margin-bottom:0.8rem;
            font-size:0.85rem; color:#7A4A05; line-height:1.5;">
            <strong>Demostración.</strong> Todos los datos de esta instancia son
            inventados; no corresponden a ningún contribuyente real. Lo que captures
            aquí se pierde cuando la aplicación se reinicia — es un ambiente para
            probar y opinar, no para trabajar.
        </div>
        """,
        unsafe_allow_html=True,
    )


def modo_demo() -> bool:
    try:
        return bool(st.secrets.get("demo", False))
    except Exception:
        return False
