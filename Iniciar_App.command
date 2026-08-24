#!/bin/bash
# Lanzador de Rentia -- doble clic para abrir
cd "$(dirname "$0")/refipres_app" || { echo "No se encontro la carpeta refipres_app junto a este archivo."; read -p "Presiona Enter para salir..."; exit 1; }

echo "======================================"
echo " Iniciando Rentia..."
echo "======================================"
echo ""

if ! command -v python3 >/dev/null 2>&1; then
    echo "No se encontro Python 3 instalado en esta computadora."
    echo ""
    echo "Para poder usar esta app necesitas instalar Python 3 (gratis, una sola vez):"
    echo "  1. Ve a https://www.python.org/downloads/"
    echo "  2. Descarga e instala la version mas reciente para Mac."
    echo "  3. Vuelve a hacer doble clic en este archivo."
    echo ""
    read -p "Presiona Enter para cerrar esta ventana..."
    exit 1
fi

if [ ! -d ".venv" ]; then
    echo "Primera vez: preparando la app (puede tardar 1-2 minutos)..."
    python3 -m venv .venv
fi

source .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

echo "Abriendo la app en tu navegador..."
echo "NO cierres esta ventana mientras uses la app."
echo "Para salir de la app: cierra esta ventana, o vuelve aqui y presiona Ctrl+C."
streamlit run app.py
