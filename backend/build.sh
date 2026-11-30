#!/usr/bin/env bash
# Render build script for bookmoth-api
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py seed_curated
