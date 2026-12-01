# SIAA App Quick Reference

## What the app does

SIAA is a support assistant with a React/Vite frontend and FastAPI backend. It searches historical support data in ChromaDB and uses the configured language model to respond. Users can also submit a BMC incident after reviewing and confirming its details.

## Main areas

- **Chat:** Ask a support question and review the assistant's answer. If offered, users can authenticate with BMC, complete the incident form, review it, and confirm submission.
- **Incident form:** The issue summary and detailed description are required. If a contact number is entered, it must contain exactly 10 digits.
- **Admin view:** Application Insights reads monthly values from [SPSD_USER_DASHBOARD.xlsx](./backend/data/SPSD_USER_DASHBOARD.xlsx). Its columns are `Month`, `Total Users`, `Active Users`, `Query Hits`, and `Feedback Captured`.
- **Agent workflow observability:** Shows workflow counts and recent events. It is hidden by default and can be enabled using the setting below.

## Start locally on Windows

Open two Command Prompt windows from the project root:

```cmd
scripts\start-backend.cmd
```

```cmd
scripts\start-frontend.cmd
```

The backend's configured database, ChromaDB, and model services must also be available. See [README.md](./README.md) for setup details.

## Useful `.env` settings

```env
AGENT_OBSERVABILITY_ENABLED=false
BMC_MOCK_MODE=false
```

Set `AGENT_OBSERVABILITY_ENABLED=true` to show the observability section. Restart the backend and refresh the app after changing it.

For local BMC testing only, set `BMC_MOCK_MODE=true` and configure `BMC_MOCK_USERNAME_1`, `BMC_MOCK_PASSWORD_1`, `BMC_MOCK_USERNAME_2`, and `BMC_MOCK_PASSWORD_2`. Mock login accepts only those pairs and mock incident submissions do not contact BMC. Do not enable mock mode in production or commit `.env`.

## Data locations

- Monthly Application Insights: `backend\data\SPSD_USER_DASHBOARD.xlsx`
- Environment configuration: project-root `.env`
- Full install, configuration, and troubleshooting instructions: [README.md](./README.md)
