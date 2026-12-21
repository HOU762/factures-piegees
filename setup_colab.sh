#!/usr/bin/env bash
# Installation en une commande sur Colab (N1) : bash setup_colab.sh
set -e
apt-get -qq update
apt-get -qq install -y tesseract-ocr tesseract-ocr-fra zstd pciutils lshw > /dev/null
pip -q install -r requirements.txt
curl -fsSL https://ollama.com/install.sh | sh
nohup ollama serve > /tmp/ollama.log 2>&1 &
sleep 5
ollama --version
ollama pull qwen2.5vl:3b
ollama pull gemma3:4b
python -m generator.generate_invoices --n 100
python -m pytest -q tests/
echo "Installation terminée."
