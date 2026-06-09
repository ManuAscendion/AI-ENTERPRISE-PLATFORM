#!/usr/bin/env bash
# Download the spaCy English NER model required by Microsoft Presidio for PII detection
echo "Downloading spaCy en_core_web_sm model..."
python -m spacy download en_core_web_sm
echo "✓ spaCy model ready"
