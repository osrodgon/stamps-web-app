#!/bin/bash

# Exit on error
set -e

# Ensure we are in the script's directory (Project Root)
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT" || { echo "❌ Failed to change directory to project root: $PROJECT_ROOT"; exit 1; }

echo "🚀 Starting project reset..."

# 1. DELETE SUPERUSER
echo "🗑️  Deleting superuser..."
python backend/manage.py stamps_delete_superuser admin

# 2. BACKUP DATABASE ADMIN DATA
echo "📦 Backing up admin data..."
python backend/manage.py dumpdata admin auth sessions contenttypes \
    rest_framework_api_key --natural-foreign --natural-primary --indent 4 > admin_backup.json

# 3. DROP EVERY TABLE AND APPLY THE MIGRATIONS
echo "🗑️  Rebuilding the database from the migrations..."
# The migrations are committed now: they are the schema, so nothing is
# regenerated here. `--regenerate-migrations` is the last-resort escape hatch.
python backend/manage.py stamps_db_reset --noinput --yes

# 4. CREATE DJANGO SUPERUSER
echo "👤 Creating django superuser (interactive)..."
python backend/manage.py createsuperuser --username admin --email admin@example.com

# 5. CREATE STAMPS ADMIN USER
echo "👤 Creating stamps admin user (interactive)..."
python backend/manage.py stamps_create_admin_user

# 6. RESTORE DATABASE ADMIN DATA
echo "⏪ Restoring admin data..."
python backend/manage.py loaddata admin_backup.json
rm admin_backup.json

# 7. RESTORE DATABASE API DATA ONLY (with csv file)
echo "📥 Importing CSV data..."
python backend/manage.py stamps_import_csv

echo "✅ Project reset complete!"
