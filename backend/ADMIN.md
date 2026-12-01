Admin: user creation and password management
==========================================

Examples for admin-only endpoints. The admin API key must be set in your backend environment variable `ADMIN_API_KEY` and supplied via the `X-Admin-Key` header.

Create a user (admin-only)

curl -X POST http://localhost:8001/api/admin/users \
  -H "Content-Type: application/json" \
  -H "X-Admin-Key: your_admin_api_key" \
  -d '{"username":"jdoe","email":"jdoe@example.com","full_name":"John Doe","date_of_birth":"1990-01-01","password":"TempPass123"}'

The created user will have `must_change_password=true` and will be forced to change their password on first login.

Admin: set user password

curl -X POST http://localhost:8001/api/admin/users/jdoe/password \
  -H "Content-Type: application/json" \
  -H "X-Admin-Key: your_admin_api_key" \
  -d '{"new_password":"NewTempPass123","must_change_password": true}'

This sets the user's password and optionally forces them to change it at next login.

Notes
- If you use the default SQLite DB, run the migration helper to add the `must_change_password` column if it does not exist:

  python scripts/ensure_must_change_column.py

- Restart the backend after changing environment variables.
