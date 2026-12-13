# Lumen frontend

Next.js 14 App Router frontend for the Face Search Investigation API.

## Setup

```powershell
cd frontend
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL` in `.env.local` to the FastAPI origin. The default is
`http://localhost:8000`. Start the API separately and make sure its CORS allow
list includes `http://localhost:3000`.

## Validation

```powershell
npm run typecheck
npm run build
```

## Security notes

- Access tokens are kept in JavaScript memory only. Reloading the page requires
  signing in again.
- The frontend expects the API to enforce authorization. It never treats a
  similarity score as confirmation of identity.
- Register and enroll only identities supported by a lawful source and consent
  basis. Delete identity removes the gallery identity and its associated data.
- The current API search response does not return result IDs. Case match tagging
  controls become available when the API includes `result_id` for a result.
