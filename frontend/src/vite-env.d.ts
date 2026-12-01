/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_BMC_AUTH_URL?: string;
  readonly VITE_BMC_INCIDENT_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
